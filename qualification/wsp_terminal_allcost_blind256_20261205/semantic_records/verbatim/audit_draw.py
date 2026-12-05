"""Independent read-only rank/journal verifier; no sampler or model import."""
from pathlib import Path
import hashlib
import json
import sys
import time

ROOT = Path(__file__).resolve().parent
FIELDS = ('schema', 'deadline', 'initial_budget', 'target_tick', 'duration', 'drive',
          'reliability', 'read_price', 'read_delay', 'prior_distance', 'latency_price',
          'repair_price', 'failure_probability')
NAMESPACE = 'hepta-terminal-allcost-blind256-20261205/v1'
checks = 0


def check(ok):
    global checks
    checks += 1
    assert ok, checks


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(name):
    return json.loads((ROOT / name).read_bytes())


def schedulesha(public):
    return sha(encode({key: public[key] for key in FIELDS}))


def decode(rank, protocol, domain, ordinal):
    cfg = protocol['train_domain' if domain == 'iid' else 'ood_domain']
    groups = [(key, cfg[name]) for key, name in (
        ('duration', 'durations'), ('drive', 'drives'), ('reliability', 'reliabilities'),
        ('read_price', 'prices'), ('read_delay', 'delays'))]
    menus = [(key, choices) for key, choices in groups for _ in range(6)]
    menus.append(('prior_distance', protocol['prior_distances']))
    support = 1
    for _, choices in menus:
        check(len(set(choices)) == len(choices) > 0)
        support *= len(choices)
    check(support == (36691771392 if domain == 'iid' else 417942208512))
    check(0 <= rank < support)
    digits, remaining = [], rank
    for _, choices in reversed(menus):
        remaining, index = divmod(remaining, len(choices))
        digits.append(index)
    check(remaining == 0)
    digits.reverse()
    public = {'schema': 'joint-current-at-due-fixed-deadline-v1',
        'id': f'{NAMESPACE}/{domain}/{ordinal:04d}', 'deadline': 6, 'initial_budget': 3,
        'target_tick': 6, 'packets': [f'not_read_{j}.json' for j in range(6)],
        'packet_sha256': ['0' * 64] * 6}
    for key in ('latency_price', 'repair_price', 'failure_probability'):
        public[key] = cfg[key]
    reconstructed = 0
    for (key, choices), index in zip(menus, digits):
        value = choices[index]
        reconstructed = reconstructed * len(choices) + index
        if key == 'prior_distance':
            public[key] = value
        else:
            public.setdefault(key, []).append(value)
    check(reconstructed == rank and set(public) == set(FIELDS) | {'id', 'packets', 'packet_sha256'})
    return public, support


def main(expected_plan, expected_draw):
    start = time.perf_counter()
    rawplan = (ROOT / 'EXECUTION_PLAN.json').read_bytes()
    rawdraw = (ROOT / 'draw/RESULT.json').read_bytes()
    check(sha(rawplan) == expected_plan and sha(rawdraw) == expected_draw)
    plan, draw = json.loads(rawplan), json.loads(rawdraw)
    check(plan['status'] == 'SEALED_BEFORE_ENTROPY' and draw['status'] == 'COMPLETE_ONE_DRAW')
    check(draw['model_calls'] == draw['optimizer_calls'] == 0)
    check(draw['plan_sha256'] == expected_plan and draw['missing512_exclusion_proven'] is False)
    for field, name in (('schedules', 'draw/SCHEDULES.json'), ('entropy', 'draw/ENTROPY.jsonl')):
        raw = (ROOT / name).read_bytes()
        check(len(raw) == draw[field]['bytes'] and sha(raw) == draw[field]['sha256'])
    scheduled = load('draw/SCHEDULES.json')
    check(scheduled['plan_sha256'] == expected_plan and len(scheduled['worlds']) == 256)
    known = set(load('inputs/known_history.json'))
    check(len(known) == 17076)
    for name, count in (('previous_exposed64.json', 64), ('previous_exposed256.json', 256),
                        ('previous_joint256.json', 256)):
        previous = load('inputs/' + name)['worlds']
        check(len(previous) == count)
        for world in previous:
            digest = schedulesha(world['public'])
            check(digest == world['schedule13_sha256'] and digest not in known)
            known.add(digest)
    check(known == set(plan['excluded_schedule13']) and len(known) == plan['excluded_count'] == 17652)
    records = [json.loads(line) for line in (ROOT / 'draw/ENTROPY.jsonl').read_bytes().splitlines()]
    check(len(records) == 2 * draw['entropy_requests'] and 256 <= draw['entropy_requests'] <= 4096)
    protocol, selected, accepted = load('inputs/protocol.json'), set(), []
    rejections = {'modulo_tail': 0, 'known_history': 0, 'duplicate': 0}
    for index in range(draw['entropy_requests']):
        entropy, decision = records[2*index:2*index+2]
        domain = 'iid' if len(accepted) < 128 else 'ood'
        ordinal = len(accepted) % 128
        check(len(accepted) < 256 and entropy['kind'] == 'entropy' and decision['kind'] == 'decision')
        check(entropy['request'] == decision['request'] == index and entropy['domain'] == domain)
        word = bytes.fromhex(entropy['hex'])
        check(len(word) == 32)
        integer = int.from_bytes(word, 'little')
        support = 36691771392 if domain == 'iid' else 417942208512
        if integer >= (1 << 256) // support * support:
            check(decision['reason'] == 'modulo_tail')
            rejections['modulo_tail'] += 1
            continue
        rank = integer % support
        public, recomputed_support = decode(rank, protocol, domain, ordinal)
        check(recomputed_support == support)
        digest = schedulesha(public)
        reason = 'known_history' if digest in known else 'duplicate' if digest in selected else 'accepted'
        check(decision['reason'] == reason and decision['rank'] == rank)
        check(decision['domain'] == domain and decision['ordinal'] == ordinal)
        check(decision['schedule13_sha256'] == digest)
        if reason != 'accepted':
            rejections[reason] += 1
            continue
        row = scheduled['worlds'][len(accepted)]
        check(row['domain'] == domain and row['ordinal'] == ordinal)
        check(row['entropy_request'] == index and row['rank'] == rank)
        check(row['public'] == public and row['schedule13_sha256'] == digest)
        check(row['public_sha256'] == sha(encode(public) + b'\n'))
        selected.add(digest)
        accepted.append(row)
    check(len(accepted) == len(selected) == 256 and selected.isdisjoint(known))
    check((ROOT / 'EXECUTION_PLAN.json').read_bytes() == rawplan)
    check((ROOT / 'draw/RESULT.json').read_bytes() == rawdraw)
    for field, name in (('schedules', 'draw/SCHEDULES.json'), ('entropy', 'draw/ENTROPY.jsonl')):
        check(sha((ROOT / name).read_bytes()) == draw[field]['sha256'])
    result = {'status': 'PASS_INDEPENDENT_DRAW_AUDIT', 'checks': checks, 'worlds': 256,
        'known_excluded': len(known), 'entropy_requests': draw['entropy_requests'],
        'recorded_rejections': rejections, 'plan_sha256': expected_plan, 'draw_result_sha256': expected_draw,
        'new_entropy': 0, 'new_models': 0, 'new_optimizer_calls': 0,
        'os_entropy_origin_or_global_host_history_authenticated': False,
        'wall_seconds': time.perf_counter() - start}
    with (ROOT / 'DRAW_AUDIT_RESULT.json').open('xb') as stream:
        stream.write(encode(result) + b'\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    assert len(sys.argv) == 3
    main(sys.argv[1], sys.argv[2])
