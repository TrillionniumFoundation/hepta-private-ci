"""Lossless long scalar tuples, not quantization or a numerical evaluator.

Only builtin int64 tuples and builtin binary64 tuples are encoded.  Original
tuple identity remains a per-logical-graph instance; equal bytes in different
instances do not imply object identity.  The original typed codec continues to
own all other types, arrays, classes, ordering, and references.
"""
import hashlib
import struct

MARKER = '__joint_gain_dense_scalar_tuple_v1r1__'
MIN_WORDS = 64
MAX_WORDS = 65536
MAX_INSTANCES = 4096
MAX_PROJECTED_CONTAINERS = 32768
MAX_VISITS = 16000000
MAX_DEPTH = 128
KINDS = {'i64-le': 'q', 'f64-le': 'd'}


def kind(value):
    """Return None for unsupported tuples; never coerce or clip an input."""
    if type(value) is not tuple or not MIN_WORDS <= len(value) <= MAX_WORDS:
        return None
    if all(type(x) is int and -(1 << 63) <= x < (1 << 63) for x in value):
        return 'i64-le'
    if all(type(x) is float for x in value):
        return 'f64-le'
    return None


def pack(value, encoding):
    if encoding not in KINDS or kind(value) != encoding:
        raise TypeError('Exact homogeneous builtin scalar tuple, without casts')
    return struct.pack('<%d%s' % (len(value), KINDS[encoding]), *value)


def key_of(encoding, count, raw):
    if (encoding not in KINDS or type(count) is not int
            or not MIN_WORDS <= count <= MAX_WORDS or type(raw) is not bytes
            or len(raw) != 8 * count):
        raise ValueError('Complete bounded scalar tuple words')
    return '%s:%d:%s' % (encoding, count, hashlib.sha256(raw).hexdigest())


def unpack(encoding, count, raw):
    key_of(encoding, count, raw)
    value = struct.unpack('<%d%s' % (count, KINDS[encoding]), raw)
    if len(value) != count or pack(value, encoding) != raw:
        raise ValueError('Every tuple word must round-trip without arithmetic')
    return value


def compare_original(value, encoding, raw):
    restored = unpack(encoding, len(value), raw)
    if type(value) is not tuple or kind(value) != encoding:
        raise TypeError('Original tuple type and word kind')
    for original, actual in zip(value, restored):
        if type(actual) is not type(original):
            raise ValueError('Original builtin scalar types')
        if encoding == 'i64-le':
            if actual != original:
                raise ValueError('Full signed integer tuple comparison')
        elif struct.pack('<d', actual) != struct.pack('<d', original):
            raise ValueError('Full binary64 tuple word comparison')
    return {'passed': True, 'kind': encoding, 'count': len(value),
            'raw_bytes': len(raw), 'complete_word_comparison': True,
            'numerical_replay_calls': 0}


def load_item(key, item, load_raw):
    if (type(key) is not str or type(item) is not dict
            or set(item) != {'kind', 'count', 'raw'} or not callable(load_raw)):
        raise ValueError('Exact complete dense-tuple catalog item')
    raw = load_raw(item['raw'])
    if key_of(item['kind'], item['count'], raw) != key:
        raise ValueError('Dense tuple content identity, length, and encoding')
    return unpack(item['kind'], item['count'], raw)


def expand_inert(value, catalog, load_raw, expected_instances):
    """Expand only inert materialized graphs; never restore live classes.

    Arrays and immutable byte objects remain the exact objects supplied by
    GraphView.  A distinct marker node creates a distinct tuple even when its
    content key is equal.  Repeated references to that marker reuse its tuple.
    Marker dictionaries in original inputs are rejected by the producer.
    """
    if type(catalog) is not dict or type(expected_instances) not in (tuple, list):
        raise TypeError('Complete catalog and original ordered instance table')
    if len(expected_instances) > MAX_INSTANCES:
        raise ValueError('Bounded dense instance table')
    expected = {}
    for position, item in enumerate(expected_instances):
        if (type(item) is not dict or set(item) != {'instance', 'key'}
                or type(item['instance']) is not int or item['instance'] != position
                or type(item['key']) is not str or item['key'] not in catalog):
            raise ValueError('Contiguous exact dense tuple instance table')
        expected[position] = item['key']
    memo, active, found, instance_nodes = {}, set(), {}, {}
    visits = 0
    expanded_words = 0

    def walk(node, depth):
        nonlocal visits, expanded_words
        visits += 1
        if visits + expanded_words > MAX_VISITS or depth > MAX_DEPTH:
            raise ValueError('Bounded complete inert dense expansion')
        if type(node) not in (dict, list, tuple):
            return node
        token = id(node)
        if token in active:
            raise ValueError('No cyclic inert dense graph')
        if token in memo:
            return memo[token]
        if len(memo) + len(active) >= MAX_PROJECTED_CONTAINERS:
            raise ValueError('Original small materialized graph bound')
        active.add(token)
        if type(node) is dict and MARKER in node:
            if (set(node) != {MARKER, 'instance'} or type(node['instance']) is not int
                    or type(node[MARKER]) is not str):
                raise ValueError('Exact dense tuple marker')
            instance, key = node['instance'], node[MARKER]
            if expected.get(instance) != key:
                raise ValueError('Every marker is bound to its saved instance')
            if instance in instance_nodes and instance_nodes[instance] != token:
                raise ValueError('Distinct original nodes cannot share an instance')
            instance_nodes[instance] = token
            found[instance] = key
            count = catalog[key].get('count')
            if type(count) is not int or count < 0 or visits + expanded_words + count > MAX_VISITS:
                raise ValueError('Bounded complete expanded scalar words')
            expanded_words += count
            result = load_item(key, catalog[key], load_raw)
        elif type(node) is dict:
            result = {}
            for k, x in node.items():
                restored_key = walk(k, depth + 1)
                if restored_key in result:
                    raise ValueError('No duplicate restored ordered mapping key')
                result[restored_key] = walk(x, depth + 1)
        elif type(node) is list:
            result = [walk(x, depth + 1) for x in node]
        else:
            result = tuple(walk(x, depth + 1) for x in node)
        memo[token] = result
        active.remove(token)
        return result

    result = walk(value, 0)
    if found != expected:
        raise ValueError('No missing or unused logical dense tuple occurrence')
    return result, {'passed': True, 'instances': len(found), 'expanded_scalar_words': expanded_words,
                    'inert_containers': len(memo), 'visits': visits,
                    'tuple_aliases_preserved': True,
                    'live_constructors': 0, 'numerical_replay_calls': 0}
