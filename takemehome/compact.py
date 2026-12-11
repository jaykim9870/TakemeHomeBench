"""Finalize already checked temporary capture output into exactly six files.

The producer must finish engine/geometry/lossless checks BEFORE this function.
This transfers their result; it does not claim raw observations are evaluation inputs.
"""
import hashlib
import json
from pathlib import Path
import shutil
import uuid
import numpy as np
from .artifacts import read, save, sha, shared_settings, load

REQUIRED_CHECKS = ('initial_source', 'preparation', 'tower_40', 'corridor_226',
                   'visibility', 'geometry', 'actions', 'lossless', 'tree_scope',
                   'chunk_provenance', 'final_frame')

def finalize(raw, dest, configuration, data_root, receipt):
    raw, dest = Path(raw), Path(dest)
    n = configuration['frames']
    if receipt.get('passed') is not True or receipt.get('frames') != n:
        raise ValueError('capture not passed / frame mismatch')
    if any(receipt.get('checks', {}).get(k) is not True for k in REQUIRED_CHECKS):
        raise ValueError('missing required capture check')
    audit = read(raw/'audit.json'); cap = read(raw/'capture_result.json')
    if not (audit.get('passed') is True and audit.get('actions_match') is True and audit.get('lossless') is True and audit.get('frames') == n and cap.get('lossless_decode_all_frames') is True and not cap.get('prefix_only') and cap.get('commands_after_frame0') == []):
        raise ValueError('incomplete original check result')
    rows = [json.loads(line) for line in (raw/'observations.jsonl').read_text().splitlines()]
    if len(rows) != n or [r['index'] for r in rows] != list(range(n)):
        raise ValueError('observation/frame alignment')
    with np.load(raw/'trajectory_rays_voxels.npz', allow_pickle=False) as z:
        actions, poses = z['actions'].copy(), z['poses'].copy()
    plan = configuration['plan']
    if actions.shape != (n,8) or poses.shape != (n,5) or not np.array_equal(actions[1:], plan['prefix_actions'] + plan['post_actions']):
        raise ValueError('fixed action plan mismatch')
    if not np.array_equal(actions, [r['action'] for r in rows]) or not np.array_equal(poses, [r['pose'] for r in rows]):
        raise ValueError('raw observation correspondence')
    if dest.exists():
        raise FileExistsError('refusing to overwrite episode')
    staging = dest.with_name(dest.name + '.pending-' + uuid.uuid4().hex)
    staging.mkdir(parents=True)
    try:
        for source, name in [('actual.mkv','actual.mkv'), ('frame_024.png','reference.png'), (f'frame_{n-1:03d}.png','last.png')]:
            shutil.copyfile(raw/source, staging/name)
            if sha(raw/source) != sha(staging/name):
                raise ValueError('media copy mismatch')
        received = np.array([r['received_monotonic'] for r in rows], dtype=np.float64)
        np.savez_compressed(staging/'trajectory.npz',actions=actions,poses=poses,received_monotonic=received,time=np.arange(n)/10,post_step=np.array([r['post_step'] for r in rows]))
        episode = {k:configuration[k] for k in ('site','case','scene','tower','route','frames')}
        episode.update(format='tower_compact_v1',review_key=uuid.uuid4().hex,fps=10,reference_frame=24,last_frame=n-1,image_size=configuration['settings']['image_size'],camera=configuration['settings']['camera'],common_settings=shared_settings(data_root,configuration['settings']),pose_columns=['x','y','z','pitch','yaw'],action_columns='original MineDojo 8-element action, unchanged',frame_phase=[r['phase'] for r in rows],video_sha256=sha(staging/'actual.mkv'))
        save(staging/'episode.json',episode)
        save(staging/'result.json',dict(completed=True,passed=True,checks_passed=True,first_failure=None,frames=n,checks={k:True for k in REQUIRED_CHECKS},capture_started_at=receipt['capture_started_at'],capture_finished_at=receipt['capture_finished_at'],elapsed_seconds=receipt['capture_finished_at']-receipt['capture_started_at'],exit_code=0,reference_tower_hits=audit.get('reference_tower_hits'),disk_grass_usage=receipt.get('disk_grass_usage')))
        load(staging)
        staging.rename(dest)
    except BaseException:
        shutil.rmtree(staging)
        raise
