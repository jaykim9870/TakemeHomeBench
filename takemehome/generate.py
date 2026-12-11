"""Serial compact capture integration. No simulator is bundled or auto-installed.

The external adapter is a trusted, hash-pinned deployment of the validated engine
and must implement docs/engine.md. Bare MineDojo cannot satisfy this contract.
"""
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time
from .artifacts import read, save, sha, load
from .config import Config
from .compact import finalize
from .errors import brief

def preflight(adapter):
    cfg = read(adapter)
    if not cfg.get('assets') or not cfg.get('command') or not cfg.get('preflight_command'):
        raise ValueError('pinned engine assets and environment-free preflight are required')
    for name, digest in cfg['assets'].items():
        if sha(name) != digest:
            raise ValueError('engine/input asset hash mismatch')
    if not isinstance(cfg['command'], list) or not isinstance(cfg['preflight_command'], list):
        raise ValueError('commands must be argv lists, not shell strings')
    return cfg

def run(configs, data, state, adapter, site, case=None):
    configs, data, state = Path(configs).resolve(), Path(data).resolve(), Path(state).resolve()
    data.mkdir(parents=True,exist_ok=True);state.mkdir(parents=True,exist_ok=True)
    config = Config(configs);engine = preflight(adapter)
    rows=[r for r in config.catalog['episodes'] if r['site']==site and (case is None or r['case']==case)]
    if not rows:raise ValueError('unknown site/case')
    with (state/(site+'.lock')).open('a') as own:
        fcntl.flock(own,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for row in rows:
            c=config.episode(site,row['case']);dest=data/site/row['case'];record=state/site/(row['case']+'.json')
            if (dest/'result.json').exists():
                ep,_,_=load(dest)
                if ep['scene']!=c['scene']:raise ValueError('existing artifact has another scene')
                continue
            if record.exists():raise RuntimeError('previous attempt exists; no automatic retry')
            with (state/'capture.lock').open('a') as lock:
                save(state/(site+'.json'),dict(stage='waiting_common_lock',case=c['case']))
                fcntl.flock(lock,fcntl.LOCK_EX)
                if (state/'capture.owner.json').exists():raise RuntimeError('previous capture termination unresolved; no automatic restart')
                if shutil.disk_usage(data).free < 64*2**30:raise RuntimeError('64GiB start gate')
                preflight(adapter)
                work=state/'temporary'/site/c['case'];work.mkdir(parents=True)
                save(work/'episode_input.json',c)
                env=dict(os.environ,THB_INPUT=str(work/'episode_input.json'),THB_CONFIGS=str(configs),THB_WORK=str(work),THB_TIMEOUT_SECONDS='600')
                # This command must NOT create an environment. Check real resource processing,
                # production assets, schema, entrypoint, and write access before acquiring a run.
                subprocess.run(engine['preflight_command'],env=env,check=True,timeout=120)
                start=time.time();save(record,dict(stage='running',case=c['case'],started_at=start));save(state/(site+'.json'),read(record))
                save(state/'capture.owner.json',dict(site=site,case=c['case'],started_at=start))
                child=None;rc=None;reason=None;quiescent=False
                try:
                    with (work/'capture.log').open('w') as log:
                        child=subprocess.Popen(engine['command'],env=env,stdout=log,stderr=log,start_new_session=True)
                        try:rc=child.wait(timeout=600)
                        except subprocess.TimeoutExpired:
                            reason='execution_deadline';os.killpg(child.pid,signal.SIGTERM)
                            try:rc=child.wait(timeout=5)
                            except subprocess.TimeoutExpired:
                                os.killpg(child.pid,signal.SIGKILL);rc=child.wait(timeout=5)
                    # Adapter must stop its containers/descendants before it exits.
                    quiescent=(work/'quiescent.json').is_file() and read(work/'quiescent.json').get('terminated') is True
                    if not quiescent:raise RuntimeError('termination unconfirmed; temporary files retained')
                    if rc!=0:raise RuntimeError(reason or 'capture_exit_'+str(rc))
                    receipt=read(work/'receipt.json');receipt.update(capture_started_at=start,capture_finished_at=time.time())
                    finalize(work,dest,c,data,receipt)
                    save(record,dict(stage='completed',exit_code=rc,started_at=start,finished_at=time.time()))
                except BaseException as e:
                    server=brief(work)
                    failure=dict(completed=False,passed=False,checks_passed=False,exit_code=rc,first_failure=server.get('first_rejection_reason') or server.get('reason') or str(e)[:700],server_error=server,capture_started_at=start,capture_finished_at=time.time(),frames=c['frames'])
                    save(dest/'result.json',failure);save(record,dict(stage='stopped_first_failure',**failure))
                    raise
                finally:
                    if child is not None and child.poll() is None:
                        os.killpg(child.pid,signal.SIGTERM)
                        child.wait(timeout=5)
                    if quiescent:
                        shutil.rmtree(work)
                        (state/'capture.owner.json').unlink()
                    save(state/(site+'.json'),read(record))
        save(state/(site+'.json'),dict(stage='complete',time=time.time()))
