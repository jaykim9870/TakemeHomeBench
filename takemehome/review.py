from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import urlparse,parse_qs,quote
import json,hashlib,sqlite3,threading,time,secrets,os,argparse,mimetypes
R=Path.cwd();C=Path(__file__).parent/'web'
class App:
 def __init__(self,registry,db):
  self.registry=Path(registry);self.db=Path(db);self.db.parent.mkdir(parents=True,exist_ok=True);self.lock=threading.RLock();self.until=0;self.rows=[];self.token=secrets.token_hex(24);self.test=os.environ.get('REVIEW_TEST_TOKEN','')
  with self.conn() as c:c.execute('CREATE TABLE IF NOT EXISTS reviews(namespace TEXT,key TEXT,verified INTEGER,updated REAL,episode TEXT,scene TEXT, PRIMARY KEY(namespace,key))')
  with self.conn() as c:
   c.execute('CREATE TABLE IF NOT EXISTS representatives(namespace TEXT,group_key TEXT,episode TEXT,artifact TEXT,reason TEXT,updated REAL,PRIMARY KEY(namespace,group_key))')
   c.execute('CREATE TABLE IF NOT EXISTS group_reviews(namespace TEXT,group_key TEXT,artifact TEXT,verified INTEGER,updated REAL,PRIMARY KEY(namespace,group_key,artifact))')
 def conn(self):
  c=sqlite3.connect(self.db,timeout=10);c.execute('PRAGMA journal_mode=WAL');c.execute('PRAGMA synchronous=FULL');return c
 def read(self,p):return json.loads(Path(p).read_text())
 def refresh(self):
  with self.lock:
   if time.time()<self.until:return self.rows
   from .artifacts import FILES
   conf=self.read(self.registry);root=Path(conf['data_root']).resolve();catalog=self.read(conf['catalog']);rows=[]
   for p in catalog['episodes']:
    site,case=p['site'],p['case'];scene=catalog['sites'][site]['scene'];d=root/site/case
    row=dict(id=site+'/'+case,site=site,biome=p['biome'],tower=p['tower'],route=p['route'],frames=p['frames'],scene=scene,scene_label=scene,complete=False,failed=False)
    if (d/'result.json').is_file():
     try:
      cr=self.read(d/'result.json');row['failed']=cr.get('completed') is False
      ce=self.read(d/'episode.json') if (d/'episode.json').is_file() else {}
      if cr.get('completed') is True and cr.get('passed') is True and cr.get('checks_passed') is True and cr.get('frames')==p['frames'] and ce.get('scene')==scene and ce.get('frames')==p['frames'] and all((d/f).is_file() for f in FILES):
       row.update(complete=True,key=ce['review_key'],data=str(d),audit=str(d/'result.json'),compact=True)
     except (OSError,ValueError,KeyError):row['artifact_error']=True
    rows.append(row)
   self.rows=rows;self.until=time.time()+5;return rows
 def find(self,key):
  return next((r for r in self.refresh() if r.get('key')==key),None)
 def excluded(self,r,entries=None):
  p=C/'review_policy.json'
  if entries is None:entries=self.read(p).get('excluded_scenes',[]) if p.exists() else []
  return any(x['site']==r['site'] and x['scene']==r['scene'] for x in entries)
 def listing(self,ns):
  rows=self.refresh()
  policy=C/'review_policy.json';excluded=self.read(policy).get('excluded_scenes',[]) if policy.exists() else []
  with self.conn() as c:flags={k:bool(v) for k,v in c.execute('SELECT key,verified FROM reviews WHERE namespace=?',(ns,))}
  clean=[{k:v for k,v in r.items() if k not in ['data','audit']}|{'verified':flags.get(r.get('key'),False),'regeneration_pending':self.excluded(r,excluded)} for r in rows]
  return dict(rows=clean,token=self.token,time=time.time(),complete=sum(r['complete'] for r in rows),failed=sum(r['failed'] for r in rows),verified=sum(r['verified'] for r in clean),total=len(rows))
 def groups(self,ns):
  with self.lock:
   listing=self.listing(ns);groups={}
   for r in listing['rows']:
    if r.get('regeneration_pending'):continue
    g=hashlib.sha256(json.dumps([r['site'],r['route'],r['scene']]).encode()).hexdigest()
    groups.setdefault(g,[]).append(r)
   out=[]
   with self.conn() as c:
    for g,items in groups.items():
     pin=c.execute('SELECT episode,artifact,reason FROM representatives WHERE namespace=? AND group_key=?',(ns,g)).fetchone()
     available=[r for r in items if r['complete']]
     if not pin and available:
      chosen=sorted(available,key=lambda r:(not r['verified'],r['id']))[0]
      reason='existing_episode_verified' if chosen['verified'] else 'first_available_complete'
      c.execute('INSERT INTO representatives VALUES(?,?,?,?,?,?)',(ns,g,chosen['id'],chosen['key'],reason,time.time()))
      pin=(chosen['id'],chosen['key'],reason)
     r=next((r for r in items if pin and r['id']==pin[0]),items[0]).copy()
     valid=bool(pin and r.get('key')==pin[1] and r['complete'])
     r.update(id='group/'+g,group_key=g,episode_id=pin[0] if pin else None,representative_reason=pin[2] if pin else None,complete=valid,stale_representative=bool(pin and not valid),group_mode=True)
     explicit=c.execute('SELECT verified FROM group_reviews WHERE namespace=? AND group_key=? AND artifact=?',(ns,g,pin[1])).fetchone() if pin else None
     r['episode_verified']=bool(r['verified'] and valid)
     r['verified']=bool(explicit[0]) if explicit and valid else r['episode_verified']
     r['verified_source']='group' if explicit else ('individual_episode' if r['verified'] else 'none')
     if not valid:r.pop('key',None)
     r['representatives']=[dict(id=x['id'],tower=x['tower'],key=x['key'],verified=x['verified']) for x in available]
     out.append(r)
   return dict(rows=out,token=self.token,time=time.time(),complete=sum(r['complete'] for r in out),failed=sum(r['failed'] for r in out),verified=sum(r['verified'] for r in out),total=len(out),episode_complete=listing['complete'],episode_total=listing['total'],planned_groups=listing['total']//5,excluded_groups=len({(r['site'],r['route'],r['scene']) for r in listing['rows'] if r.get('regeneration_pending')}))
 def setgroup(self,g,key,value,ns,choose=False):
  with self.lock:
   self.until=0;rows=self.refresh();r=next((r for r in rows if r.get('key')==key),None)
   if r and self.excluded(r):raise ValueError('재생성 예정 장면은 대표 검수에서 보류 중입니다.')
   if not r or hashlib.sha256(json.dumps([r['site'],r['route'],r['scene']]).encode()).hexdigest()!=g:raise ValueError('장면 또는 산출물 버전이 바뀌었습니다.')
   with self.conn() as c:
    pin=c.execute('SELECT artifact FROM representatives WHERE namespace=? AND group_key=?',(ns,g)).fetchone()
    if choose:
     c.execute('INSERT INTO representatives VALUES(?,?,?,?,?,?) ON CONFLICT(namespace,group_key) DO UPDATE SET episode=excluded.episode,artifact=excluded.artifact,reason=excluded.reason,updated=excluded.updated',(ns,g,r['id'],key,'explicit_selection',time.time()))
    else:
     if not pin or pin[0]!=key:raise ValueError('대표가 변경되었습니다. 목록을 갱신해주세요.')
     c.execute('INSERT INTO group_reviews VALUES(?,?,?,?,?) ON CONFLICT(namespace,group_key,artifact) DO UPDATE SET verified=excluded.verified,updated=excluded.updated',(ns,g,key,int(value),time.time()))
 def assets(self,r):
  from . import media
  d=Path(r['data']);assets,frames=media.assets(d,r['key']);assets['bev']=media.render(d,r['key'],'bev');return assets,frames
 def setflag(self,key,value,ns):
  with self.lock:
   self.until=0;r=self.find(key)
   if not r:raise ValueError('산출물 버전이 바뀌었습니다. 새 버전을 확인해주세요.')
   with self.conn() as c:c.execute('INSERT INTO reviews VALUES(?,?,?,?,?,?) ON CONFLICT(namespace,key) DO UPDATE SET verified=excluded.verified,updated=excluded.updated',(ns,key,int(value),time.time(),r['id'],r['scene']))
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(C),**kw)
 def log_message(self,fmt,*args):
  if args and str(args[1] if len(args)>1 else '') not in ['200','206','304']:super().log_message(fmt,*args)
 def ns(self):return 'test' if self.server.app.test and self.headers.get('X-Review-Test')==self.server.app.test else 'human'
 def respond(self,data,status=200):
  b=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self):
  app=self.server.app;u=urlparse(self.path);q=parse_qs(u.query)
  try:
   if u.path=='/api/review/list':return self.respond(app.groups(self.ns()) if q.get('mode')==['groups'] else app.listing(self.ns()))
   if u.path=='/api/review/detail':
    r=app.find(q.get('key',[''])[0])
    if not r:return self.respond({'error':'version not found'},404)
    assets,frames=app.assets(r);urls={k:'/api/review/media?key='+r['key']+'&asset='+quote(k) for k in assets if not k.startswith('frame-')};return self.respond(dict(assets=urls,frames=frames,audit=app.read(r['audit']),source=r['id'],scene=r['scene_label']))
   if u.path=='/api/review/media':
    r=app.find(q.get('key',[''])[0]);f=app.assets(r)[0].get(q.get('asset',[''])[0]) if r else None
    if not f and r and r.get('compact') and q.get('asset',[''])[0].startswith('frame-'):
     from . import media as review_media
     f=review_media.render(Path(r['data']),r['key'],q['asset'][0])
    if not f:return self.send_error(404)
    return self.file(f)
   if u.path.startswith('/review/') or u.path=='/review':
    name=u.path.removeprefix('/review/');name='index.html' if name in ['','/review'] else name
    if name not in ['index.html','app.js','style.css']:return self.send_error(404)
    return self.file(C/name)
   return self.send_error(404)
  except (OSError,ValueError,KeyError) as e:return self.respond({'error':str(e)},500)
 def file(self,f):
  n=f.stat().st_size;start=0;end=n-1;partial=False;rg=self.headers.get('Range')
  if rg:
   import re
   m=re.fullmatch(r'bytes=(\d+)-(\d*)',rg)
   if not m:return self.send_error(416)
   start=int(m[1]);end=min(int(m[2]) if m[2] else n-1,n-1);partial=True
   if start>end:return self.send_error(416)
  self.send_response(206 if partial else 200);self.send_header('Content-Type',mimetypes.guess_type(str(f))[0] or 'application/octet-stream');self.send_header('Content-Length',str(end-start+1));self.send_header('Accept-Ranges','bytes');self.send_header('Cache-Control','no-cache')
  if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{n}')
  self.end_headers()
  with f.open('rb') as src:
   src.seek(start);left=end-start+1
   try:
    while left:
     b=src.read(min(left,1024*1024))
     if not b:break
     self.wfile.write(b);left-=len(b)
   except (BrokenPipeError,ConnectionResetError):pass
 def do_POST(self):
  app=self.server.app
  endpoint=urlparse(self.path).path
  if endpoint not in ['/api/review/verified','/api/review/group-verified','/api/review/representative']:return self.send_error(404)
  origin=self.headers.get('Origin')
  if self.headers.get('X-Review-Token')!=app.token or (origin and urlparse(origin).netloc!=self.headers.get('Host')):return self.respond({'error':'request origin/token rejected'},403)
  try:
   n=int(self.headers.get('Content-Length','0'));assert 0<n<4096
   v=json.loads(self.rfile.read(n));assert type(v.get('verified',False)) is bool
   if endpoint=='/api/review/verified':app.setflag(v['key'],v['verified'],self.ns())
   else:app.setgroup(v['group_key'],v['key'],v.get('verified',False),self.ns(),choose=endpoint.endswith('/representative'))
   return self.respond({'saved':True,'verified':v.get('verified',False),'key':v['key']})
  except (ValueError,AssertionError,KeyError) as e:return self.respond({'error':str(e)},409)
def main(argv=None):
 p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);p.add_argument('--registry',required=True);p.add_argument('--db',default='state/reviews.sqlite3');a=p.parse_args(argv);s=ThreadingHTTPServer(('127.0.0.1',a.port),Handler);s.app=App(a.registry,a.db);print('Review: http://127.0.0.1:'+str(a.port)+'/review/',flush=True);s.serve_forever()
if __name__=='__main__':main()
