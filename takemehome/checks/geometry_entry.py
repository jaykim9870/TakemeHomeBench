from pathlib import Path
import json,sys,math,os
import numpy as np
B=Path(os.environ['SITE_BENCH']);U=Path(os.environ['SITE_OUT']);id=sys.argv[1];P=Path(os.environ['SITE_DATA'])/id;Q=U/id;Q.mkdir(exist_ok=True);p=json.loads((B/'cases'/f'{id}.json').read_text());cfg=json.loads((B/'capture_configs'/f'{id}.json').read_text());tol=json.loads((B/'acceptance.json').read_text());o=[json.loads(x) for x in (P/'observations.jsonl').read_text().splitlines()];en=np.array([[x['player_engine'][k] for k in ['x','y','z','pitch','yaw','motionX','motionZ']] for x in o]);delta=en[-1,:5]-en[24,:5];delta[4]=(delta[4]+180)%360-180;z=np.load(P/'trajectory_rays_voxels.npz');cap=json.loads((P/'capture_result.json').read_text());assert np.array_equal(z['actions'][1:],p['prefix_actions']+p['post_actions']) and len(o)==p['final_local']+1 and cap['lossless_decode_all_frames'] and cap['commands_after_frame0']==[]
uv=en[:,[0,2]]-en[24,[0,2]];actualdist=float(np.linalg.norm(np.diff(en[24:,:3],axis=0),axis=1).sum());stops=[]
for s in p['stops']:
 ix=np.arange(24+s['start'],25+s['end']);stops.append(dict(**s,max_displacement=float(np.max(np.linalg.norm(en[ix,:3]-en[ix-1,:3],axis=1))),max_speed=float(np.max(np.linalg.norm(en[ix,5:],axis=1)))))
# Actual stationary pinhole projection, fixed camera. All visible block corners of all five towers.
points=[]
for folder in sorted(Path(os.environ['TOWER_ASSETS']).iterdir()):
 if not (folder/'blocks.json').exists():continue
 for block in json.loads((folder/'blocks.json').read_text()):
  if block['block']=='air':continue
  v=np.array(cfg['base'])+[block['x'],block['y'],block['z']]
  points.extend(v+[x,y,z] for x in [0,1] for y in [0,1] for z in [0,1])
points=np.unique(np.array(points),axis=0)
def project(e):
 pitch,yaw=np.deg2rad(e[3:5]);forward=np.array([-math.sin(yaw)*math.cos(pitch),-math.sin(pitch),math.cos(yaw)*math.cos(pitch)]);right=np.array([-math.cos(yaw),0,-math.sin(yaw)]);up=np.cross(right,forward);v=points-(e[:3]+[0,1.62,0]);depth=v@forward;f=360/(2*math.tan(math.radians(70)/2));return np.c_[320+f*(v@right)/depth,180-f*(v@up)/depth],depth
ref,dep=project(en[24]);ret,_=project(en[-1]);visible=(dep>0)&(ref[:,0]>=0)&(ref[:,0]<640)&(ref[:,1]>=0)&(ref[:,1]<360);pixel=float(np.linalg.norm(ret[visible]-ref[visible],axis=1).max());reasons=[]
if np.linalg.norm(delta[:3])>tol['endpoint_xyz_norm_max_blocks']:reasons.append('return_position')
if abs(delta[1])>tol['endpoint_y_abs_max_blocks']:reasons.append('return_height')
if max(abs(delta[3:]))>tol['pitch_yaw_abs_max_degrees']:reasons.append('return_angle')
if np.linalg.norm(en[-1,5:])>tol['final_horizontal_speed_max']:reasons.append('final_speed')
if pixel>tol['landmark_max_projected_shift_pixels_640x360']:reasons.append('projection')
if any(s['max_displacement']>1e-5 or s['max_speed']>1e-5 for s in stops):reasons.append('stop_not_stationary')
extra={}
body_bad=[x['index'] for x in o if x.get('body_collision_cells') or x.get('body_liquid_cells')]
if body_bad:reasons.append('body_collision_or_liquid')
if max(abs(en[24:,1]-en[24,1]))>tol['endpoint_y_abs_max_blocks']:reasons.append('route_height_change')
# Same fixed material friction and stability checked at each observed foot location.
material_names=sorted(set(str(x['absolute_floor_name']).lower() for x in o[24:]))
allowed={'grass':{'grass block'},'sandstone':{'sandstone'},'snow':{'snow','snow block'}}[cfg['surface']]
if not set(material_names)<=allowed:reasons.append('walk_surface_changed')
if o[24]['tower_hits']<9:reasons.append('reference_tower_visibility')
rat=[]
for i in range(25,len(en)):
 for k,col in [(0,5),(2,6)]:
  dd=en[i,k]-en[i-1,k]
  if abs(dd)>1e-4:rat.append(en[i,col]/dd)
gamma=float(np.median(rat)) if rat else None
if gamma is None or abs(gamma-.546000063419342)>1e-5:reasons.append('surface_friction_incompatible')

if p['family']=='wander':
 frames=p['vertices_frames'];verts=uv[frames[:-1]];target=np.array(p['target_contour']);area=abs(np.sum(verts[:,0]*np.roll(verts[:,1],-1)-verts[:,1]*np.roll(verts[:,0],-1)))/2;cs,ce=frames[0],frames[-1];per=float(np.linalg.norm(np.diff(uv[cs:ce+1],axis=0),axis=1).sum());gap=float(np.linalg.norm(uv[ce]-uv[cs]));diam=float(np.linalg.norm(target[:,None]-target[None,:],axis=-1).max());ve=float(np.linalg.norm(verts-target,axis=1).max());ar=area/p['target_area']-1;pr=per/p['target_perimeter']-1
 for flag,bad in [('area',abs(ar)>.02),('perimeter',abs(pr)>.02),('contour_gap',gap>.07),('vertex_deviation',ve>tol['vertex_max_error_abs_blocks'])]:
  if bad:reasons.append(flag)
 extra=dict(target_area=p['target_area'],waypoint_polygon_area_estimate=float(area),area_relative_error=float(ar),target_perimeter=p['target_perimeter'],actual_contour_length=per,perimeter_relative_error=pr,contour_gap=gap,max_vertex_error=ve,area_gap_sensitivity_bound=per*gap/2,actual_vertices=verts.tolist(),not_exact_closed_swept_area=gap>1e-5)
else:
 distance=float(np.linalg.norm(uv[p['binding']['contour_start_frame']]));extra=dict(target_distance=p['target_distance'],actual_departure_distance=distance,distance_error=distance-p['target_distance'])
 if abs(distance-p['target_distance'])>.1:reasons.append('departure_distance')
# Connector lengths scored separately, not absorbed into contour error.
connector=[]
for s in p['segments']:
 if 'connector' not in s['name']:continue
 a=next(x for x in p['phases'] if x['name']==s['name']+'_move')['start']+23;e=next(x for x in p['phases'] if x['name']==s['name']+'_stationary_1s')['end']+24 if any(x['name']==s['name']+'_stationary_1s' for x in p['phases']) else next(x for x in p['phases'] if x['name']==s['name']+'_deceleration')['end']+24
 dist=float(np.linalg.norm(np.diff(en[a:e+1,:3],axis=0),axis=1).sum());connector.append(dict(name=s['name'],target=s['target'],actual=dist,error=dist-s['target']))
 if abs(dist-s['target'])>.1:reasons.append('connector_distance')
visible=z['ray_hits'][24:].any(1)
for i in range(1,len(visible)-1):
 if not visible[i] and visible[i-1] and visible[i+1]:visible[i]=True
spans=[]
for i in np.flatnonzero(visible):
 if spans and spans[-1][1]==i-1:spans[-1][1]=int(i)
 else:spans.append([int(i),int(i)])
if not p['compiler_eligible']:reasons.append('predeclared_compiler_failure_diagnostic_only')
r=dict(id=id,family=p['family'],template=p['template'],direction=p['direction'],passed=not reasons,body_collision_frames=body_bad,collision_scope='fixed absolute-grid per-frame AABB occupancy; no engine collision boolean exposed',max_route_y_delta=float(max(abs(en[24:,1]-en[24,1]))),walk_surface_names=material_names,reference_tower_hits=o[24]['tower_hits'],measured_velocity_retention=gamma,reasons=sorted(set(reasons)),frames=len(o),seconds=p['post_steps']/10,position_error=delta[:3].tolist(),position_norm=float(np.linalg.norm(delta[:3])),pitch_yaw_error=delta[3:].tolist(),final_speed=float(np.linalg.norm(en[-1,5:])),projection_max_px640=pixel,projection_scope='fixed stationary pinhole projection of visible block corners; not rendered pixel equality',actual_total_distance=actualdist,stop_count=len(stops),stops=stops,connectors=connector,exposure_post_steps=spans,actions_match=True,lossless=True,jump_commands=int((z['actions'][:,2]==1).sum()),capture_seconds=cap['elapsed_seconds'],video_bytes=(P/'actual.mkv').stat().st_size,**extra)

(Q/"audit.json").write_text(json.dumps(r,indent=2))
if not r["passed"]: raise SystemExit("episode_geometry_failed: "+",".join(r["reasons"]))
