"""Content-addressed shared plans and exact ordered scene contracts."""
from pathlib import Path
import hashlib
import json
from .artifacts import read

class Config:
    def __init__(self, root):
        self.root = Path(root)
        self.catalog = read(self.root / 'catalog.json')
    def episode(self, site, case):
        row = next(x for x in self.catalog['episodes'] if x['site'] == site and x['case'] == case)
        result = dict(row, scene=self.catalog['sites'][site]['scene'])
        for field, directory in [('plan', 'routes'), ('settings', 'settings')]:
            value = read(self.root / directory / (row[field] + '.json'))
            raw = json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
            if hashlib.sha256(raw).hexdigest() != row[field]:
                raise ValueError('changed shared input: ' + field)
            result[field] = value
        return result
    def targets(self, site, tower):
        table = read(self.root / 'sites' / site / 'targets.json')
        return [table['records'][k] for k in table['ordered_targets'][tower]]
    def preparation(self, site, tower):
        table = read(self.root / 'sites' / site / 'preparation.json')
        def expand(v, stack=frozenset()):
            if isinstance(v, dict) and set(v) == {'$ref'}:
                key = v['$ref']
                if key in stack:
                    raise ValueError('cyclic input reference')
                item = table['objects'][key]
                raw = json.dumps(item, sort_keys=True, separators=(',', ':')).encode()
                if hashlib.sha256(raw).hexdigest()[:24] != key:
                    raise ValueError('changed preparation object')
                return expand(item, stack | {key})
            if isinstance(v, dict):
                return {k: expand(x, stack) for k, x in v.items()}
            if isinstance(v, list):
                return [expand(x, stack) for x in v]
            return v
        return expand(table['towers'][tower])
