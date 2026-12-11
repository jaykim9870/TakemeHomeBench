'Preparation-only equivalence for explicitly persistent leaves. Raw states untouched.'
import json
from .grid_checker import mismatches as exact_mismatches
LEAVES = {'minecraft:leaves': 18, 'minecraft:leaves2': 161}

def persistent(q):
    rid = q.get('registry_id') or 'minecraft:' + q['block']
    return q.get('reason') == 'persistent_known_leaf' and rid in LEAVES and (type(q.get('meta')) is int) and (0 <= q['meta'] <= 15) and bool(q['meta'] & 4)

def flag_only(q, c):
    rid = q.get('registry_id') or 'minecraft:' + q['block']
    return persistent(q) and c['registry_id'] == rid and (c['numeric_id'] == LEAVES[rid]) and (type(c['metadata']) is int) and (0 <= c['metadata'] <= 15) and bool(c['metadata'] & 4) and (c['metadata'] ^ q['meta'] == 8)

def compare(idx, targets):
    bad = exact_mismatches(idx, targets)
    accepted = []
    rejected = []
    for row in bad:
        (accepted if flag_only(row['target'], row['actual']) else rejected).append(row)
    return (rejected, accepted)

