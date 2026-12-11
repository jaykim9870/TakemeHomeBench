"""Disposable review media; FFV1 source is never rewritten."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import numpy as np
from .artifacts import read
LOCK = threading.RLock()
CACHE = Path(os.environ.get('TAKEMEHOME_REVIEW_CACHE', tempfile.gettempdir() + '/takemehome-review'))

def assets(d, key):
    ep = read(d / 'episode.json')
    return {'reference': d/'reference.png', 'return': d/'last.png', 'original': d/'actual.mkv', 'audit': d/'result.json'}, list(range(ep['frames']))

def render(d, key, asset):
    # Hash names from the catalog instead of trusting user supplied path fragments.
    cache = CACHE / hashlib.sha256(key.encode()).hexdigest()
    with LOCK:
        cache.mkdir(parents=True, exist_ok=True)
        os.utime(cache, None)
        if asset == 'bev':
            with np.load(d/'trajectory.npz', allow_pickle=False) as z:
                track = z['poses'][:, [0, 2]]
            lo = track.min(0)
            scale = 440 / max(float(np.ptp(track, axis=0).max()), 1)
            points = ' '.join('%.2f,%.2f' % tuple(30+(p-lo)*scale) for p in track)
            f = cache/'bev.svg'
            f.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="500" height="500"><rect width="500" height="500" fill="white"/><polyline points="'+points+'" fill="none" stroke="blue" stroke-width="2"/></svg>')
        else:
            if not asset.startswith('frame-'):
                return None
            i = int(asset[6:]); ep = read(d/'episode.json')
            if not 0 <= i < ep['frames']:
                raise ValueError('frame outside episode')
            f = cache / ('%04d.jpg' % i)
            if not f.exists():
                subprocess.run(['ffmpeg','-v','error','-threads','1','-i',str(d/'actual.mkv'),'-vf',f'select=eq(n\\,{i})','-frames:v','1','-y',str(f)],check=True,timeout=30,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        # Bounded disposable cache; never touches data or the review database.
        import shutil
        old = sorted((x for x in CACHE.iterdir() if x.is_dir() and x != cache), key=lambda p:p.stat().st_mtime, reverse=True)
        for stale in old[2:]:
            shutil.rmtree(stale)
        return f
