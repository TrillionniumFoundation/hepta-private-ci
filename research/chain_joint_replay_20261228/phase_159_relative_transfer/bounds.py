"""Finite abstraction of the G17A cache switch, not native execution or a workload."""
import argparse
from collections import deque
from itertools import product
import json
from pathlib import Path


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def check_pair(same_body, same_offset):
    # Labels stand for previously checked contents. The base object is not cached separately.
    pieces = [('ma', 'ba', 'oa'),
              ('mb', 'ba' if same_body else 'bb', 'oa' if same_offset else 'ob')]
    targets = {(v, n): pieces[v][:n] for v in (0, 1) for n in (2, 3)}
    initial = (frozenset(), None)
    waiting = deque([initial])
    states = {initial}
    edges = dict(commit_part=0, switch=0, replay=0, incomplete=0, stale=0, interrupted=0, reopen=0)

    def visit(state):
        if state not in states:
            states.add(state)
            waiting.append(state)

    while waiting:
        cache, selected = waiting.popleft()
        if selected is not None:
            require(cache.issuperset(targets[selected]), 'selection completeness')
        # Reopen, stale compare-and-swap and an aborted transaction leave the committed state.
        edges['reopen'] += 1
        for candidate, required in targets.items():
            edges['stale'] += 1
            missing = [x for x in required if x not in cache]
            if missing:
                edges['incomplete'] += 1
                continue
            if candidate == selected:
                edges['replay'] += 1
            else:
                edges['switch'] += 1
                edges['interrupted'] += 1
                visit((cache, candidate))
        for obj in set().union(*pieces):
            if obj in cache:
                continue
            # A manifest first. An offset additionally needs the corresponding body.
            if any(obj in seq and cache.issuperset(seq[:seq.index(obj)]) for seq in pieces):
                edges['commit_part'] += 1
                edges['interrupted'] += 1
                visit((cache | {obj}, selected))
    # All completed selections can be revisited from any choice with the same cache.
    reselect = 0
    for cache, selected in states:
        for candidate, required in targets.items():
            require(((cache, candidate) in states) == cache.issuperset(required), 'exact switch set')
            if selected and selected[0] != candidate[0] and cache.issuperset(required):
                reselect += 1
    require(reselect > 0 and (frozenset().union(*pieces), (1, 3)) in states, 'two completed versions')
    return dict(body_reused=same_body, offset_reused=same_offset, states=len(states),
                edges=edges, cross_version_choices=reselect)


def run():
    # Enumerate all 13 weak three-way orders including every tie placement.
    orders = set()
    for x, y, z in product(range(-1, 2), repeat=3):
        vals = x, y, z
        a, b = y-x, z-x
        picked = 0 if 0 >= a and 0 >= b else (1 if a >= b else 2)
        require(picked == vals.index(max(vals)), 'least top index')
        orders.add(tuple(sorted(set(vals)).index(k) for k in vals))
    require(len(orders) == 13, 'all weak orders')
    # Closed-form existence condition checked against construction at both interval endpoints.
    values = (-65536, -65535, -32768, -1, 0, 1, 32767, 65535, 65536)
    for a, b in product(values, repeat=2):
        lo = max(-32768 - t for t in (0, a, b))
        hi = min(32767 - t for t in (0, a, b))
        require((lo <= hi) == (max(0, a, b) - min(0, a, b) <= 65535), 'feasible common offset')
        if lo <= hi:
            require(all(-32768 <= w+t <= 32767 for w in (lo, hi) for t in (0, a, b)), 'endpoint')
    body = (257 * 34 + 7) // 8
    first = 108 + body + 2 * 40
    top_up = 257 * 2 + 40
    direct = 257 * 3 * 2 + 40
    raw_pieces = 108 + body + 514
    return dict(states=[check_pair(*p) for p in product((False, True), repeat=2)], weak_orders=len(orders),
                span_edge_pairs=len(values)**2, max_abs_difference=257*8*65535,
                max_abs_direct=257*8*32768, no_reuse_bytes=dict(body=body, direct=direct, top1=first,
                restore_after_top1=top_up, full=first+top_up, cache_payload_max_per_manifest=raw_pieces),
                break_even_count=[direct-first, top_up],
                scope='abstract two-version transitions, valid objects, atomic commits and no eviction')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    answer = json.dumps(run(), indent=2, sort_keys=True) + '\n'
    if args.check:
        require(Path(__file__).with_name('bounds.json').read_text() == answer, 'changed summary')
        print('OK G17A finite abstraction')
    else:
        print(answer, end='')
