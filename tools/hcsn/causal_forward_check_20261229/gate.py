"""Offline second opinion for a chronological series of projected snapshots.

Run the original unmodified join. Independently check arithmetic and keep
cross-snapshot contradictions visible even across an incomplete middle read.
Only summary diagnostics leave this process. No remote access or actions.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import chain
import json
import math
from pathlib import Path
import sys

from preflight import FORWARD, PROSPECT, PRIMARY, REFERENCES, SEAL, data, panel, require, report

# In addition to the publication lock, pin the two later reader files.
data(FORWARD/'adjudicate.py', 'b6e8321492827a049067b3899ca9acafb5f34a7ad8f04424879944e5becc385c')
data(PROSPECT/'window.py', 'cbc935ddb47bf1f44210bc601dad2f5f9edd29edf4ab2b8c8450f7456f08c8bc')
TABLE = panel()
sys.path[:0] = [str(FORWARD), str(PROSPECT)]
import adjudicate as original
import window as w

require(Path(original.__file__).resolve() == FORWARD/'adjudicate.py' and
        Path(w.__file__).resolve() == PROSPECT/'window.py', 'reader origin')
require(original.frozen() == TABLE, 'frozen table')
require((original.START, original.END, original.CUTOFF) == (w.START, w.END, w.CUTOFF), 'dates')
HISTORY = json.loads((PROSPECT/'history.json').read_bytes())
ROW = {'repository', 'head_branch', 'event', 'workflow_id', 'id', 'run_number', 'run_attempt',
       'head_sha', 'created_at', 'updated_at', 'status', 'conclusion', 'error'}


def unique(pairs):
    d = {}
    for k, v in pairs:
        require(k not in d, 'duplicate JSON key')
        d[k] = v
    return d


def read(content):
    return json.loads(content, object_pairs_hook=unique,
                      parse_constant=lambda _: require(False, 'nonfinite JSON number'))


def timestamp(value):
    try:
        d = datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ')
        require(d.strftime('%Y-%m-%dT%H:%M:%SZ') == value, 'noncanonical time')
    except (TypeError, ValueError):
        raise ValueError('invalid UTC timestamp') from None
    return value


def checked_rows(entry):
    require(set(entry) <= {'observed_at', 'pages', 'attempts'}, 'extra snapshot fields')
    pages, attempts = entry.get('pages') or [], entry.get('attempts') or {}
    require(isinstance(pages, list) and isinstance(attempts, dict), 'projection format')
    rows = []
    for p in pages:
        require(isinstance(p, dict) and set(p) <= {'page','total_count','workflow_runs','error'},
                'extra page fields')
        require(isinstance(p.get('workflow_runs', []), list), 'page runs')
        rows.extend(p.get('workflow_runs', []))
    for item in chain(rows, attempts.values()):
        require(isinstance(item, dict) and set(item) <= ROW, 'extra run fields')
        repo = item.get('repository', {})
        require(isinstance(repo, dict) and set(repo) <= {'id','full_name'}, 'extra repo fields')
    return rows


class Evidence:
    """Retain observations of stable identities and first attempts across all passes."""
    def __init__(self):
        self.issues = defaultdict(set)
        self.ids, self.numbers, self.first, self.terminal = {}, {}, {}, {}
        self.seen, self.closed, self.clock, self.latest = defaultdict(set), {}, {}, {}
        self.historical = {e['run_id'] for src in HISTORY for e in src['events']}
        self.past_numbers = {(src['repo'], e['run_number']) for src in HISTORY for e in src['events']}

    def fact(self, key, item, row):
        rid = row['run_id']
        value = (item.get('status'), item.get('conclusion'), row['updated_at'])
        if rid in self.terminal and value != self.terminal[rid]:
            self.issues[key].add('first_attempt_terminal_changed')
        if item.get('status') == 'completed':
            self.terminal.setdefault(rid, value)

    def add(self, source, entry, now):
        key = source['repo']
        issues = self.issues[key]
        at = timestamp(entry['observed_at'])
        require(w.START <= at <= now and self.clock.get(key, at) <= at, 'snapshot chronology')
        self.clock[key] = at
        rows = checked_rows(entry)
        seen = set()
        for item in rows:
            try:
                row = w._row(item, source, at)
            except (w._Invalid, TypeError, AttributeError):
                continue  # The original reports malformed pages as unknown.
            rid, num = row['run_id'], row['run_number']
            seen.add(rid)
            ident = (key, num, row['sha'], row['created_at'])
            if rid in self.historical or (key,num) in self.past_numbers:
                issues.add('historical_id_or_number_reused')
            if self.ids.setdefault(rid, ident) != ident:
                issues.add('identity_changed_or_shared')
            if self.numbers.setdefault((key,num), rid) != rid:
                issues.add('run_number_reassigned')
            previous = self.latest.get(rid)
            if previous:
                if row['attempt'] < previous['attempt']:
                    issues.add('attempt_decreased')
                if row['updated_at'] < previous['updated_at']:
                    issues.add('update_decreased')
            self.latest[rid] = row
            if row['attempt'] == 1:
                self.fact(key, item, row)
                continue
            attempts = entry.get('attempts') or {}
            first = attempts.get(str(rid))
            if not first or first.get('error'):
                continue
            try:
                initial = w._row(first, source, at)
            except (w._Invalid, TypeError, AttributeError):
                issues.add('invalid_first_attempt')
                continue
            if (initial['attempt'] != 1 or w._stable_identity(initial) != w._stable_identity(row)
                    or initial['updated_at'] > row['updated_at'] or first.get('status') != 'completed'):
                issues.add('inconsistent_first_attempt')
                continue
            self.fact(key, first, initial)
        # Even an incomplete page may have shown a real run that later disappears.
        try:
            w._ordered(source, entry.get('pages'), at)
        except (w._Invalid, TypeError, AttributeError, KeyError):
            self.seen[key].update(seen)
            return
        if self.seen[key] - seen:
            issues.add('previously_seen_run_missing')
        if key in self.closed and seen != self.closed[key]:
            issues.add('post_creation_window_set_changed')
        if at >= w.END:
            self.closed.setdefault(key, seen)
        self.seen[key].update(seen)
        raw = w.evaluate(source, entry['pages'], at, entry.get('attempts'))
        if raw['status'] == 'observed':
            rid = raw['run']['run_id']
            if self.first.setdefault(key, rid) != rid:
                issues.add('first_target_changed')


def close(a, b):
    require(math.isclose(a, b, abs_tol=1e-12, rel_tol=0), 'arithmetic mismatch')


def verify_score(result, rows):
    """Reconstruct all policy metrics, sample gates, pair tests and deletion checks."""
    facts = result['facts']
    require(result['seal'] == SEAL and result['actions'] == 0 and result['authority']=='DENY_ALL', 'seal')
    selected = [(r, facts[r['repo']]) for r in rows if facts[r['repo']]['status'] == 'observed']
    n = len(selected)
    require(Counter(f['status'] for f in facts.values()) == result['coverage'] and
            result['observations'] == n and result['eligible_sources'] == len(rows), 'coverage')
    ev = result['evaluation']
    if not result['final_window']:
        require(ev is None, 'interim disclosure')
        return False
    require(ev['n'] == n, 'observed count')
    if not n:
        require(ev['eligible'] is False and not ev.get('meets_observational_rule'), 'empty qualification')
        return False
    losses = defaultdict(list)
    for r, f in selected:
        first = f['run']
        require(first['attempt'] == 1 and first['status'] == 'completed' and
                first['conclusion'] in ('success', 'failure') and
                w.START <= first['created_at'] < w.END and first['updated_at'] < w.CUTOFF, 'target')
        y = int(first['conclusion']=='failure')
        require(type(f['y']) is int and y == f['y'], 'label')
        for name, p in r['p_failure'].items():
            losses[name].append((p, y))
    require(set(losses) == set(ev['metrics']), 'metrics')
    vectors = {}
    for name, pairs in losses.items():
        brier = [(p-y)**2 for p, y in pairs]
        metrics = ev['metrics'][name]
        close(math.fsum(brier)/n, metrics['brier'])
        for c in (1, 5, 20):
            confusion = Counter(((1+c)*p >= 1, y) for p, y in pairs)
            counts = dict(false_positive=confusion[True,0], false_negative=confusion[False,1],
                          hit=confusion[True,1], correct_silence=confusion[False,0])
            cost = metrics['c'+str(c)]
            require(all(cost[k] == v for k,v in counts.items()), 'policy counts')
            close((confusion[True,0]+c*confusion[False,1])/n, cost['mean'])
        vectors[name] = dict(brier=brier,
            cost5=[(1-y) if 6*p>=1 else 5*y for p,y in pairs])
    robust = []
    require(len(ev['comparisons']) == 4, 'comparison count')
    for ref in REFERENCES:
        for metric in ('brier','cost5'):
            diff = [x-y for x,y in zip(vectors[PRIMARY][metric], vectors[ref][metric], strict=True)]
            refstats = ev['comparisons'][ref+'_'+metric]
            have = {row['repo']: v for (row,_),v in zip(selected, diff)}
            require(refstats['delta_by_source'] == have, 'source deltas')
            wins = sum(d < -1e-10 for d in diff)
            losses_n = sum(d > 1e-10 for d in diff)
            m = wins+losses_n
            require((refstats['win'],refstats['loss'],refstats['tie']) == (wins,losses_n,n-m), 'signs')
            tail = sum(math.comb(m,i) for i in range(m+1) if math.comb(m,i) <= math.comb(m,wins))
            close(refstats['sign_p'], tail / (2**m))
            avg = math.fsum(diff)/n
            close(refstats['mean'], avg)
            ok = False
            if n > 1:
                ordered = sorted(diff)
                lo, hi = math.fsum(ordered[:-1])/(n-1), math.fsum(ordered[1:])/(n-1)
                close(refstats['omit_range'][0], lo)
                close(refstats['omit_range'][1], hi)
                ok = max(avg, hi) < -1e-10
            else:
                require(refstats['omit_range'] is None, 'singleton')
            require(refstats['robust'] == ok, 'leave-one-out')
            robust.append(ok)
    failures = sum(f['y'] for _, f in selected)
    eligible = n >= math.ceil(.8*len(rows)) and 5 <= failures <= n-5
    require((ev['failures'],ev['successes'],ev['eligible']) == (failures,n-failures,eligible), 'sample gate')
    require(ev['meets_observational_rule'] == (eligible and all(robust)), 'decision')
    return eligible


def audit(snapshots, now):
    """now is explicit for offline artificial boundary tests. CLI uses system UTC."""
    timestamp(now)
    history = Evidence()
    prior = None
    size = 0
    for snap in snapshots:
        require(set(snap) == {r['repo'] for r in TABLE['rows']}, 'snapshot coverage')
        for source in TABLE['rows']:
            history.add(source, snap[source['repo']], now)
        prior = original.join(TABLE, snap, max(history.clock.values()), prior)
        eligible = verify_score(prior, TABLE['rows'])
        size += 1
    require(prior is not None, 'no snapshot')
    final = all(t >= w.CUTOFF for t in history.clock.values())
    require(prior['final_window'] == final, 'time gate')
    impossible = report()['observational_rule_impossible']
    passed = bool(prior['evaluation'].get('meets_observational_rule')) if final else None
    require(not (impossible and passed), 'infeasible acceptance')
    issues = {k:sorted(v) for k,v in history.issues.items() if v}
    return dict(snapshot_count=size, final_window=final, coverage=prior['coverage'],
                reason_counts=dict(Counter(f['reason'] for f in prior['facts'].values())),
                sample_eligible=eligible if final else None, original_rule_met=passed,
                rule_impossible_from_forecasts=impossible, evidence_review_required=bool(issues),
                anomalies_by_source=issues, external_origin_authenticated=False,
                actions=0, authority='DENY_ALL')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshots', nargs='+', type=Path)
    args = parser.parse_args()
    clock = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    print(json.dumps(audit((read(p.read_bytes()) for p in args.snapshots), clock), indent=2))
