"""Local info copier; no global monkeypatch. Compatible with pinned CPython deepcopy order."""
from copy import deepcopy, _keep_alive
_FIELDS = frozenset(('corridor_absolute_audit', 'tower_reserved_audit'))
_ATOMIC = frozenset((str, int, float, bool, type(None)))
_MISSING = object()

def copy_info(value, memo=None):
    # Unknown root/key types retain the complete standard path, including custom hooks.
    if type(value) is not dict or any(type(k) is not str for k in value):
        return deepcopy(value, memo)
    if memo is None:
        memo = {}
    prior = memo.get(id(value), _MISSING)
    if prior is not _MISSING:
        return prior
    result = {}
    memo[id(value)] = result
    # Same value-before-key evaluation and insertion order as copy._deepcopy_dict.
    # Do not preseed field lists: earlier aliases/custom __deepcopy__ must see the
    # same progressively populated memo as the reference traversal.
    for key, item in value.items():
        prior = memo.get(id(item), _MISSING)
        if key in _FIELDS and type(item) is list and prior is _MISSING and all(type(x) in _ATOMIC and id(x) not in memo for x in item):
            # deepcopy consults memo even for atomic scalar objects. Any scalar
            # override (caller-supplied or installed by an earlier hook) forces
            # the standard traversal, preserving its replacement/alias semantics.
            copied = item.copy()
            memo[id(item)] = copied
            _keep_alive(item, memo)
        else:
            copied = deepcopy(item, memo)
        result[deepcopy(key, memo)] = copied
    _keep_alive(value, memo)
    return result
