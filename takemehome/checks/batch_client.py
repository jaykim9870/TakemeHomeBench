"""Candidate transport only. A timeout is unknown, never success and never a new operation."""
import json,time,uuid,hashlib
from pathlib import Path

class BatchClient:
 def __init__(self, session, manifest_path):
  self.s=session;raw=Path(manifest_path).read_bytes();self.sha=hashlib.sha256(raw).hexdigest();self.manifest=json.loads(raw);self.halted=False
 def batch(self, phase_name, targets, offset):
  if self.halted: raise RuntimeError('batch_client_halted_no_automatic_retry')
  phases=self.manifest['phases'];phase=next(i for i,p in enumerate(phases) if p['name']==phase_name)
  frozen=phases[phase]['targets'][offset:offset+len(targets)]
  assert 1<=len(targets)<=32 and len(frozen)==len(targets)
  for actual,target in zip(frozen,targets):
   assert actual['original_target']==target, 'fixed_target_or_order_changed'
  token='LBF1|'+uuid.uuid4().hex+'|'+self.sha+'|'+str(phase)+'|'+str(offset)+'|'+str(len(targets))
  s=self.s;assert s.session,'full_snapshot_session_required';floor=s.floor;tick=s.tick_floor
  row=dict(token=token,manifest=self.sha,phase=phase,start=offset,count=len(targets),issued_step=s.seq+1,passed=False)
  s.token(token);start=time.perf_counter()
  try:
   for _ in range(32):
    s.step(s.base.action_space.no_op());e=s.base._prev_info.get('prep_batch_verified')
    if isinstance(e,dict) and e.get('request_nonce')==token:
     row['envelope']=e
     result=validate(e,token,self.sha,s.session,floor,tick,phase,offset,frozen)
     s.floor=e['request_id'];s.tick_floor=e['server_tick_end'];s.base._candidate_grid_floor=s.floor;s.base._candidate_grid_tick=s.tick_floor
     if not result['passed']:raise RuntimeError(('batch_failed',result))
     row['passed']=True;return result
   raise TimeoutError('batch_response_unknown_no_auto_retry')
  except BaseException as exc:
   self.halted=True;row['error']=repr(exc);raise
  finally:
   s.token('idle');row['seconds']=time.perf_counter()-start
   with (s.out/'server_batches.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')

def validate(e,token,sha,session,floor,tick,phase,start,targets):
 if e.get('schema')!='bounded-prep-batch-v1' or e.get('request_nonce')!=token or e.get('request_session')!=session:raise ValueError('stale_or_foreign_response')
 if type(e.get('request_id')) is not int or e['request_id']<=floor:raise ValueError('stale_request_id')
 if type(e.get('server_tick')) is not int or type(e.get('server_tick_end')) is not int or e['server_tick']<tick or e['server_tick_end']<e['server_tick']:raise ValueError('invalid_tick')
 if e.get('error') or e.get('manifest_sha256')!=sha:raise ValueError('server_or_manifest_error')
 r=e.get('result');expected=sha+'|'+str(phase)+'|'+str(start)+'|'+str(len(targets))
 if type(r) is not dict or r.get('content')!=expected or r.get('phase')!=phase or r.get('start')!=start or r.get('count')!=len(targets):raise ValueError('batch_content_mismatch')
 if r.get('status')!='complete' or r.get('passed') is not True or r.get('unprocessed_count')!=0:raise ValueError(('partial_failed_or_indeterminate',r))
 rows=r.get('cells',[])
 if len(rows)!=len(targets):raise ValueError('missing_or_duplicate_cell')
 for n,(q,row) in enumerate(zip(targets,rows),start):
  if row.get('index')!=n or row.get('target')!=q or row.get('passed') is not True or type(row.get('applications')) is not int or not 0<=row['applications']<=3:raise ValueError('invalid_cell_result')
  after=row.get('after');before=row.get('before')
  for state in [before,after]:
   if type(state) is not dict or state.get('xyz')!=q['xyz'] or type(state.get('numeric_id')) is not int or type(state.get('meta')) is not int or not 0<=state['meta']<=15 or type(state.get('server_tick')) is not int or not isinstance(state.get('registry_id'),str):raise ValueError('missing_raw_cell_evidence')
  persistent=q.get('reason')=='persistent_known_leaf' and q['registry_id'] in ('minecraft:leaves','minecraft:leaves2') and q['meta']&4
  if after['registry_id']!=q['registry_id'] or not(after['meta']==q['meta'] or (persistent and after['meta']^q['meta']==8)):raise ValueError('raw_after_state_mismatch')
  if type(row.get('commands')) is not list:raise ValueError('missing_command_evidence')
 return r

