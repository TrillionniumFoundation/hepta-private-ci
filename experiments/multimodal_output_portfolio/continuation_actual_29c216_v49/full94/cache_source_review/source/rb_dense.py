"""Original dense expansion walk with an explicit verified-content loader.

Only its loader argument/call differ from gain_dense.expand_inert. The
loader below is supplied by rb_store and returns a new tuple for every
marker instance; no source monkeypatch or shared-container substitution.
"""
from gain_dense import (MARKER, MAX_INSTANCES, MAX_PROJECTED_CONTAINERS,
                        MAX_VISITS, MAX_DEPTH)


def expand_inert(value, catalog, load_verified, expected_instances):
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
            result = load_verified(key, catalog[key])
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
