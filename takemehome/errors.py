"""Bounded first server failure extraction; never participates in approval decisions."""
import json,re
from pathlib import Path
LIMIT=65536
def brief(data):
 data=Path(data);issues=[];event=None;source=None
 for name in ['barrier_failures.jsonl','client_barrier_failure.json','barrier_error.txt']:
  p=data/name
  if not p.exists():continue
  try:
   with p.open('rb') as f:raw=f.readline(LIMIT+1) if name.endswith('.jsonl') or name.endswith('.txt') else f.read(LIMIT+1)
   if len(raw)>LIMIT:issues.append(name+':record_limit');continue
   if name.endswith('.txt'):obj={'error':raw.decode(errors='replace').strip()}
   else:
    obj=json.loads(raw)
    if name=='client_barrier_failure.json':obj=obj['envelope']
   if not isinstance(obj,dict) or not isinstance(obj.get('error'),str):issues.append(name+':missing_error');continue
   event=obj;source=name;break
  except (OSError,ValueError,KeyError,TypeError) as e:issues.append(name+':'+type(e).__name__)
 if event is None:return dict(server_error_available=False,extraction_issues=issues)
 error=event['error'];m=re.search(r'\b([a-z][a-z0-9_]+):(-?\d+),(-?\d+)(?:,(-?\d+))?',error)
 code=m.group(1) if m else None;chunk=None;block=None
 if m:
  coords=[int(m.group(2)),int(m.group(3))]
  if m.group(4) is not None:block=coords+[int(m.group(4))]
  else:chunk=coords
 if code is None:
  t=re.search(r'(?:Exception|Error):\s*([a-z][a-z0-9_]+)',error);code=t.group(1) if t else 'unparsed_server_error'
 out=dict(server_error_available=True,code=code,chunk=chunk,block=block,reason=error[:700],source=source,extraction_issues=issues)
 for k in ['request_session','request_nonce','request_id','server_tick','world_identity']:
  v=event.get(k)
  if type(v) in (str,int):out[k]=v[:160] if isinstance(v,str) else v

 # Whitelist only bounded scalar identities, reasons, components and four cell samples.
 rejected=[];sample_budget=4
 for d in event.get('approval_rejections',[])[:4]:
  if not isinstance(d,dict):continue
  q={}
  for k in ['coordinate','phase','tick','world_object','chunk_object','known_source_object','proof_object','proof_world','proof_key','proof_kind','summary_error']:
   v=d.get(k)
   if type(v) in (str,int):q[k]=v[:180] if isinstance(v,str) else v
  for k in ['rejection_reasons','changed_components']:
   q[k]=[str(v)[:100] for v in d.get(k,[])[:10]]
  q['category']='state_change' if q['rejection_reasons']==['state_digest_mismatch'] else ('provenance_or_object_link' if q['rejection_reasons'] else 'unknown')
  cell=d.get('cell_changes',{});q['cell_changes']={k:cell[k] for k in ['available','changed_cells','block_id_meta_cells','light_cells','samples_truncated','reason'] if k in cell and type(cell[k]) in (bool,int,str)}
  samples=[]
  for item in cell.get('first_cells',[])[:sample_budget]:
   if not isinstance(item,dict):continue
   xyz=item.get('xyz');row={}
   if isinstance(xyz,list) and len(xyz)==3 and all(type(v)==int for v in xyz):row['xyz']=xyz
   for side in ['before','after']:
    row[side]={k:v for k,v in item.get(side,{}).items() if k in ['numeric_id','registry_id','metadata','sky_light','block_light'] and type(v) in (str,int)}
   samples.append(row);sample_budget-=1
  q['cell_changes']['first_cells']=samples;rejected.append(q)
 out['approval_rejections']=rejected
 out['first_rejection_reason']=next(iter(rejected[0].get('rejection_reasons',[])),None) if rejected else None
 return out
