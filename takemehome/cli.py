import argparse
import json
from pathlib import Path
from .artifacts import load,save
from .config import Config

def main():
    p=argparse.ArgumentParser(prog='takemehome');s=p.add_subparsers(dest='cmd',required=True)
    q=s.add_parser('list');q.add_argument('--configs',default='configs')
    q=s.add_parser('inspect');q.add_argument('episode')
    q=s.add_parser('review-config');q.add_argument('--configs',default='configs');q.add_argument('--data',default='data');q.add_argument('--output',default='local.review.json')
    q=s.add_parser('review');q.add_argument('--registry',required=True);q.add_argument('--db',default='state/reviews.sqlite3');q.add_argument('--port',type=int,default=8765)
    q=s.add_parser('generate');q.add_argument('--configs',default='configs');q.add_argument('--data',default='data');q.add_argument('--state',default='state');q.add_argument('--adapter',required=True);q.add_argument('--site',required=True);q.add_argument('--case')
    a=p.parse_args()
    if a.cmd=='list':
        c=Config(a.configs);print(json.dumps(dict(sites=list(c.catalog['sites']),conditions=len(c.catalog['episodes']),routes=len({r['route'] for r in c.catalog['episodes']})),indent=2))
    elif a.cmd=='inspect':
        ep,t,r=load(a.episode);print(json.dumps(dict(site=ep['site'],case=ep['case'],frames=ep['frames'],scene=ep['scene'],completed=r['completed'],trajectory_shapes={k:list(v.shape) for k,v in t.items()}),indent=2))
    elif a.cmd=='review-config':save(a.output,dict(catalog=str((Path(a.configs)/'catalog.json').resolve()),data_root=str(Path(a.data).resolve())))
    elif a.cmd=='review':
        from .review import main as review
        review(['--registry',a.registry,'--db',a.db,'--port',str(a.port)])
    else:
        from .generate import run
        run(a.configs,a.data,a.state,a.adapter,a.site,a.case)
if __name__=='__main__':main()
