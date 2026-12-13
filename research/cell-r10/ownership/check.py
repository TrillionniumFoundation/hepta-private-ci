"""Offline judge. No worker/SQL imports, compilation, third-party packages or calls."""
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def inputs():
    for filename, sha in (
        ('requests.json', 'f4cf8c743781d1d5601140c695c9fd9032c24a4b66c1d6ebf80adf53e3690290'),
        ('truth.csv', '4b8276a3ce77e474dafef36eaccdb5c2e3e46e8de5f1ccffaa2393c0b6377c46'),
        ('score.hepta', 'b79661e5e52786cacdea4a5a0caea1e0eda9ef16d715fc66fb24062209690598'),
    ):
        assert hashlib.sha256((HERE / filename).read_bytes()).hexdigest() == sha


def sha(x):
    raw = json.dumps(x, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def verify(evidence):
    inputs()
    phases = {}

    def phase(name, count, **counts):
        phases[name] = dict(contenders=count, replies=counts)

    for step in ('part', 'rotate', 'commit', 'abstain', 'resend'):
        for fate in ('before', 'after'):
            phase(step + '_' + fate, 1, unknown=1)
    phase('parts', 4, accepted=137, same=139, bad_value=138, bad_slot=36)
    phase('prechecks', 7, missing=6, live=6, wrong_run=36, wrong_key=36,
          wrong_deadline=36, conflict=36, stale=36)
    phase('cutoff', 2, expired=12)
    phase('race_reopen', 4, stale=19, reopened=5)
    phase('stragglers', 3, stale=12, accepted=6)
    phase('partial', 1, missing=6)
    phase('repair', 3, accepted=18, same=18, bad_value=6)
    phase('split_authority', 2, committed=2)
    phase('decisions', 6, committed=35, prior=109, conflict=36, stale=6)
    phase('after_close', 5, prior=72, closed=72, conflict=36)
    phase('resend_before_retry', 1, ok=1)
    phase('resend_after_retry', 1, ok=1)
    phase('queued', 1, unknown=1)
    phase('query_retry', 1, ok=1)
    for case, reply in [('before', 'absent'), ('after', 'settled'), ('queued', 'absent'),
                        ('duplicated', 'duplicate')]:
        step = 'seal_' + case
        if case in ('before', 'after'):
            phase(step, 1, unknown=1)
            phase(step + '_lost_barrier', 1, unknown=1)
        elif case == 'queued':
            phase(step, 1, fenced=1)
        else:
            phase(step, 2, ok=2)
        phase(step + '_recover', 1, **{reply: 1})
        if reply == 'absent':
            phase(step + '_replace', 1, ok=1)
            phase(step + '_close', 1, settled=1)
        phase(step + '_late', 2, fenced=2)
    assert evidence['phases'] == phases, {
        k: (v, evidence['phases'].get(k)) for k, v in phases.items() if v != evidence['phases'].get(k)}
    assert len(bytes.fromhex(evidence['native'])) == 32
    jobs = json.loads((HERE / 'requests.json').read_bytes())
    with (HERE / 'truth.csv').open() as source:
        truth = list(csv.DictReader(source))
    assert len(jobs) == len({x['id'] for x in jobs}) == len(truth) == 36
    old_hits = new_hits = 0
    effects, head, shards = [], [], []
    for i, (q, t) in enumerate(zip(jobs, truth)):
        assert q['id'] == t['id']
        rows = q['facts']
        assert len(rows) == 32
        scores = [w + 2 * p + 7 * h for doc, w, p, h, _ in rows]
        best = scores.index(max(scores))
        doc = rows[best][0]
        old = max(rows, key=lambda row: row[1] + 2 * row[2] + row[3] + row[4] // 3)[0]
        assert old == int(t['old']) and old != doc
        old_hits += int(t['true']) == old
        new_hits += int(t['true']) == doc
        run = 'run-%02d' % i
        latest = int(i < 6)
        effect = [i, q['id'], sha([q, 'grid-1270']), doc, latest, 1]
        head.append([i, run, effect[1], effect[2], latest, 20])
        for version in range(latest + 1):
            parts = []
            for j in range(3 if version < latest else 4):
                eight = scores[8*j:8*j+8]
                winner = max(eight)
                parts.append([j, 8*j + eight.index(winner), winner])
                shards.append([i, version, *parts[-1]])
        receipt = sha([run, 20, effect, parts])
        effects.append(effect + [receipt])
    assert evidence['main'] == dict(head=head, shards=shards, effects=effects,
                                    split=[[effects[35]], [effects[35]]])
    raw = [effects[0][1], effects[0][3], 1]
    traces = [dict(strategy=strategy, fate=fate, first_reply=None,
                   effects=[raw] * (int(fate == 'after') + int(strategy == 'resend')))
              for strategy in ('abstain', 'resend') for fate in ('before', 'after')]
    assert evidence['opaque'] == dict(traces=traces, lookup=[], delayed=[raw, raw])
    replacement = dict(rows=[raw], seals=[[0, 'absent', None, None], [1, 'settled', *raw[1:]]])
    assert evidence['seal'] == dict(
        before=replacement, queued=replacement, after=dict(rows=[raw], seals=[[0, 'settled', *raw[1:]]]),
        duplicated=dict(rows=[raw, raw], seals=[[0, 'duplicate', None, None]]))
    ledger = [[r[0], r[3], r[4], r[5]] for r in effects]
    return dict(workers_busy_then_released=sum(z['contenders'] for z in phases.values()),
                lost_replies=sum(z['replies'].get('unknown', 0) for z in phases.values()),
                unique_business=len(effects), charges=sum(r[5] for r in effects),
                branches=len(shards), old_hits=old_hits, new_hits=new_hits,
                projected_ledger_sha256=sha(ledger), split_effects=2, plain_query_effects=2,
                seal_effects={name: len(result['rows']) for name, result in evidence['seal'].items()})


if __name__ == '__main__':
    import sys
    if not __debug__:
        raise RuntimeError('assertions are required')
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / 'observed.json'
    data = json.loads(path.read_bytes())
    assert verify(data) == data['summary']
    print(json.dumps(data['summary'], sort_keys=True))
