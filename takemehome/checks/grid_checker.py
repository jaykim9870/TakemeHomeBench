"""Strict full-grid envelope validation. Never derives registry IDs from display names."""
import re

def validate(e, contract, nonce, floor, session, min_tick=0):
 if not isinstance(e,dict):raise ValueError('missing_grid')
 if e.get('schema')!='server-grid-probe-v2' or e.get('error'):raise ValueError('invalid_envelope')
 if e.get('request_nonce')!=nonce:raise ValueError('stale_nonce')
 if type(e.get('request_id')) is not int or e['request_id']<=floor:raise ValueError('stale_request_id')
 if not isinstance(e.get('request_session'),str) or not e['request_session'] or e['request_session']=='unavailable':raise ValueError('missing_session')
 if session is not None and e['request_session']!=session:raise ValueError('wrong_session')
 if type(e.get('server_tick')) is not int or e['server_tick']<min_tick or e.get('server_tick_end')!=e['server_tick']:raise ValueError('invalid_sample_tick')
 lo,hi=contract['origin'],contract['maximum']
 if e.get('origin')!=lo or e.get('maximum')!=hi or e.get('absolute') is not True:raise ValueError('invalid_bounds')
 cells=e.get('cells');n=contract['grid_count']
 if e.get('declared_count')!=n or not isinstance(cells,list) or len(cells)!=n:raise ValueError('missing_count')
 idx={}
 for c in cells:
  if not isinstance(c,dict):raise ValueError('invalid_cell')
  xyz=c.get('xyz')
  if not isinstance(xyz,list) or len(xyz)!=3 or any(type(v) is not int for v in xyz):raise ValueError('invalid_coordinate')
  key=tuple(xyz)
  if any(x<l or x>h for x,l,h in zip(xyz,lo,hi)):raise ValueError('outside_grid')
  if key in idx:raise ValueError('duplicate_cell')
  if not isinstance(c.get('registry_id'),str) or not re.fullmatch(r'[a-z0-9_.-]+:[a-z0-9_./-]+',c['registry_id']):raise ValueError('missing_registry_id')
  if type(c.get('numeric_id')) is not int or c['numeric_id']<0:raise ValueError('missing_numeric_id')
  if type(c.get('metadata')) is not int or not 0<=c['metadata']<=15:raise ValueError('missing_metadata')
  idx[key]=c
 # Exact cardinality plus unique in-bounds coordinates guarantees full rectangular coverage.
 return idx

def mismatches(idx,targets):
 out=[];seen=set()
 for q in targets:
  key=tuple(q['xyz'])
  if key in seen:raise ValueError('duplicate_target')
  seen.add(key)
  if key not in idx:raise ValueError('missing_target')
  rid=q.get('registry_id') or 'minecraft:'+q['block'];c=idx[key]
  if (c['registry_id'],c['metadata'])!=(rid,q['meta']):out.append(dict(target=q,actual=c))
 return out
