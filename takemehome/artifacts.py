"""Read/write the six-file compact format without retaining raw observations."""
import hashlib
import json
import os
from pathlib import Path
import numpy as np

FILES = ('episode.json', 'trajectory.npz', 'actual.mkv', 'reference.png', 'last.png', 'result.json')

def read(path):
    return json.loads(Path(path).read_text())

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.pending')
    with temporary.open('w') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    temporary.replace(path)

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def load(path):
    """Structural loading only: this does not repeat engine or lossless checks."""
    path = Path(path)
    for name in FILES:
        if not (path / name).is_file():
            raise ValueError('missing artifact: ' + name)
    ep, result = read(path / 'episode.json'), read(path / 'result.json')
    n = ep['frames']
    if ep['format'] != 'tower_compact_v1' or not (result.get('completed') is True and result.get('passed') is True and result.get('checks_passed') is True):
        raise ValueError('not a completed compact episode')
    if result['frames'] != n or ep['reference_frame'] != 24 or ep['last_frame'] != n - 1 or len(ep['frame_phase']) != n:
        raise ValueError('frame correspondence mismatch')
    with np.load(path / 'trajectory.npz', allow_pickle=False) as z:
        trajectory = {k: z[k].copy() for k in z.files}
    if trajectory['actions'].shape != (n, 8) or trajectory['poses'].shape != (n, 5):
        raise ValueError('action/pose shape mismatch')
    for k in ('received_monotonic', 'time', 'post_step'):
        if trajectory[k].shape != (n,):
            raise ValueError('time/index shape mismatch: ' + k)
    if not np.all(np.isfinite(trajectory['poses'])) or np.any(np.diff(trajectory['received_monotonic']) < 0):
        raise ValueError('invalid poses or observation times')
    return ep, trajectory, result

def artifact_key(path):
    """Retain migrated review identity; regenerated artifacts must get a new key."""
    return read(Path(path) / 'episode.json')['review_key']

def shared_settings(root, value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
    h = hashlib.sha256(raw).hexdigest()
    p = Path(root) / 'shared' / (h + '.json')
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.read_bytes() != raw:
        raise ValueError('shared settings collision')
    if not p.exists():
        p.write_bytes(raw)
    return {'path': 'shared/' + p.name, 'sha256': h}
