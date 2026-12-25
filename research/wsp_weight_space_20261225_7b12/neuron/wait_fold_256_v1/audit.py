"""Uniform root WAIT-chain rewrite audit on an already exposed archive.

Candidate selection is structural only and is durably complete before any
posterior or saved payoff is used. No Actor or policy-value/PMF DP is called.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import time

GRAPH_SHA = 'dc913ee196ad39dad18bc695d642f8ccf92cebc8e2596e4b25643ab721149d34'
EVAL_SHA = '59a5097c2eff9e6a676d6dffc09f3a23dc473f6871b491107adcedf4df32fff1'
FAMILY_SHA = 'd6d1f029847f8c1c2e2cf1f10d3730b32920d2a864d14e5ded927a55f312d57b'
GAMMA, COST, TAIL = F(1, 4), F(1, 100), F(1, 20)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def word(x):
    x = float(x)
    assert math.isfinite(x)
    return F.from_float(x)


def encoded(v):
    return (json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def persist(path, value):
    raw = encoded(value)
    assert len(raw) < 4 * 1024**2
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {'bytes': len(raw), 'sha256': sha(raw)}


def read_pinned(folder, metadata):
    b = (folder / metadata['file']).read_bytes()
    assert len(b) == metadata['bytes'] and sha(b) == metadata['sha256']
    return json.loads(gzip.decompress(b))


def record(x):
    assert type(x) is F
    numerator, denominator = abs(x.numerator), x.denominator
    nb = numerator.to_bytes(max(1, (numerator.bit_length()+7)//8), 'big')
    db = denominator.to_bytes((denominator.bit_length()+7)//8, 'big')
    assert max(len(nb), len(db)) <= 2 * 1024**2
    raw = struct.pack('>BII', x < 0, len(nb), len(db)) + nb + db
    q = x * (1 << 48)
    lower = q.numerator // q.denominator
    upper = -((-q.numerator) // q.denominator)
    return {'display': float(x), 'Q48': [lower, upper], 'sha256': sha(raw)}


def pmf(rows):
    answer = defaultdict(F)
    for row in rows:
        p, reward = F(row['mass']), F(row['payoff'])
        assert p > 0
        answer[reward] += p
    assert answer and sum(answer.values(), F(0)) == 1
    return dict(answer)


def terminal(action, positive, fee):
    assert action in (0, 4, 5) and 0 <= positive <= 1
    if action == 0:
        return {-fee: F(1)}
    win = positive if action == 5 else 1-positive
    return {r: p for r, p in ((1-fee, win), (-1-fee, 1-win)) if p}


def metrics(distribution, calls):
    assert sum(distribution.values(), F(0)) == 1
    mean = sum((r*p for r, p in distribution.items()), F(0))
    remaining, risk = TAIL, F(0)
    for reward, p in sorted(distribution.items()):
        take = min(remaining, p)
        risk -= take * reward
        remaining -= take
        if remaining == 0:
            break
    assert remaining == 0
    risk /= TAIL
    return {'mean': mean, 'CVaR': risk, 'calls': calls,
            'J': mean-GAMMA*risk-COST*calls}


def gates(old, new):
    out = {'mean_not_lower': new['mean'] >= old['mean'],
           'CVaR_not_higher': new['CVaR'] <= old['CVaR'],
           'calls_not_higher': new['calls'] <= old['calls'],
           'J_strictly_higher': new['J'] > old['J']}
    out['three_hard_budgets'] = all(out[k] for k in ('mean_not_lower','CVaR_not_higher','calls_not_higher'))
    out['all_four'] = out['three_hard_budgets'] and out['J_strictly_higher']
    return out


def structural(graph, words):
    """Never uses a posterior, transition probability, or saved payoff."""
    chain, costs, node = [], [], 0
    while True:
        if len(chain) >= 7 or node in chain:
            return {'eligible': False, 'reason': 'not_bounded_acyclic_chain'}
        s = graph['states'][node]
        if s['history'] or s['pending'] is not None or s['submitted'] is not None:
            return {'eligible': False, 'reason': 'observation_or_outstanding_request'}
        if s['tick'] != len(chain) or s['terminal']:
            return {'eligible': False, 'reason': 'state_clock_or_terminal_mismatch'}
        action = words[node]
        assert graph['masks'][node][action]
        chain.append(node)
        if action in (0, 4, 5):
            if len(chain) == 1:
                return {'eligible': False, 'reason': 'already_terminal'}
            if not graph['masks'][0][action]:
                return {'eligible': False, 'reason': 'root_terminal_not_legal'}
            return {'eligible': True, 'chain': chain, 'terminal_action': action,
                    'total_edge_fee': str(sum(costs, F(0))), 'root_action': action,
                    'continuation_calls': len(chain)-1}
        if action != 1:
            return {'eligible': False, 'reason': 'non_WAIT_parent_action'}
        entries = graph['raw_laws']['learned']['edges'][node][action-1]
        if len(entries) != 1:
            return {'eligible': False, 'reason': 'non_singleton_structural_branch'}
        _, child, fee = entries[0]
        fee = word(fee)
        if fee < 0:
            return {'eligible': False, 'reason': 'negative_fee'}
        costs.append(fee)
        node = child


def main(args):
    cpu, wall = time.process_time(), time.perf_counter()
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    count = Counter()
    result = {'schema': 'hepta-uniform-root-wait-archive-result-v1', 'completed': False,
        'new_Actor_calls': 0, 'new_policy_DPs': 0, 'new_forward_PMF_DPs': 0,
        'new_worlds': 0, 'new_gradient_updates': 0, 'original_E6_parameter_edits': 0,
        'old_exposed_archive_only': True, 'production_adoption': False,
        'policy_class': 'one structural root program rewrite; not original Q147/159 parameter edits'}
    def phase(name, completed, total):
        persist(output/'PROGRESS.json', {'phase': name, 'completed': completed,
            'active_remaining_work_bound': [0, total-completed], 'counts_completed': dict(count),
            'source_sha256': sha(Path(__file__).read_bytes()), 'science_complete': False})
    try:
        phase('verification_and_structural_candidates', 0, 256)
        protocol_raw = (Path(__file__).parent/'PROTOCOL.json').read_bytes()
        protocol = json.loads(protocol_raw)
        assert protocol['source_sha256'] == sha(Path(__file__).read_bytes())
        result['protocol_sha256'] = sha(protocol_raw)
        blobs = {}
        for name, expected in (('ALL_GRAPHS_BEFORE_ACTOR.json',GRAPH_SHA),
                               ('ALL_EVALUATIONS.json',EVAL_SHA),('family.json',FAMILY_SHA)):
            raw = (args.archive/name).read_bytes(); assert sha(raw) == expected
            blobs[name] = json.loads(raw)
        graphs, evaluations = blobs['ALL_GRAPHS_BEFORE_ACTOR.json'], blobs['ALL_EVALUATIONS.json']
        assert graphs['complete'] and evaluations['complete']
        cases = graphs['cases']; records = evaluations['records']
        assert len(cases) == len(records) == 256
        assert Counter(row['split'] for row in cases) == {'iid': 128, 'ood': 128}
        candidates, reasons = [], Counter()
        for ordinal, (case, e_pin) in enumerate(zip(cases, records)):
            g, e = read_pinned(args.archive, case['world']), read_pinned(args.archive, e_pin)
            assert g['root'] == 0 and g['public']['target_tick'] == 6
            assert e['name'] == case['name'] and e['states'] == case['states'] == len(g['states'])
            action_pin = e['actions']['e6']; words = bytes.fromhex(action_pin['hex'])
            assert len(words) == action_pin['bytes'] == len(g['states'])
            assert sha(words) == action_pin['sha256']
            proposal = structural(g, words)
            proposal.update(name=case['name'], split=case['split'], parent_actions_sha256=sha(words))
            candidates.append(proposal)
            reasons['eligible' if proposal['eligible'] else proposal['reason']] += 1
            count['structural_cases_completed'] += 1
            if (ordinal+1) % 16 == 0:
                phase('verification_and_structural_candidates', ordinal+1, 256)
        result['candidate_file'] = persist(output/'CANDIDATES.private.json', candidates)
        result['candidate_frozen_before_any_posterior_or_saved_payoff_arithmetic'] = True
        result['structural_reasons'] = dict(reasons)
        pools = {(law, split, label): defaultdict(F) for law in ('learned','independent')
                 for split in ('iid','ood','all') for label in ('e6','rewrite')}
        calls_pool = defaultdict(F)
        rows, summaries = [], Counter()
        phase('exact_saved_and_terminal_evaluation', 0, 256)
        for ordinal, (case, e_pin, proposal) in enumerate(zip(cases, records, candidates)):
            g, e = read_pinned(args.archive, case['world']), read_pinned(args.archive, e_pin)
            row = {'name': case['name'], 'split': case['split'], 'eligible': proposal['eligible'], 'laws': {}}
            for law in ('learned', 'independent'):
                old = pmf(e['laws'][law]['e6']['pmf'])
                old_calls = F(e['laws'][law]['e6']['calls'])
                old_metrics = metrics(old, old_calls)
                count['archived_parent_PMFS_decoded'] += 1
                certificate = None
                if proposal['eligible']:
                    chain, action = proposal['chain'], proposal['terminal_action']
                    exact_fee, singleton = F(0), True
                    for i, j in zip(chain, chain[1:]):
                        edge = g['raw_laws'][law]['edges'][i][0]
                        singleton &= len(edge) == 1 and edge[0][1] == j and word(edge[0][0]) > 0
                        if len(edge) == 1:
                            exact_fee += word(edge[0][2])
                        count['chain_law_edges_read'] += len(edge)
                    positive = [word(g['raw_laws'][law]['posterior'][i]) for i in chain]
                    assert all(0 <= p <= 1 for p in positive)
                    root_fee = word(g['states'][0]['charges'])
                    expected_parent = terminal(action, positive[-1], root_fee+exact_fee)
                    new, new_calls = terminal(action, positive[0], root_fee), F(1)
                    count['new_analytic_terminal_PMFS'] += 1
                    constant = all(p == positive[0] for p in positive)
                    certificate = {'singleton_chain': singleton, 'constant_saved_probability': constant,
                        'exact_fee_matches_primary': exact_fee == F(proposal['total_edge_fee']),
                        'parent_PMF_matches_chain_formula': expected_parent == old,
                        'parent_calls_matches_chain': old_calls == len(chain)}
                    certificate['exact_translation_certificate'] = all(certificate.values())
                    summaries[law+'_exact_translation_certificates'] += certificate['exact_translation_certificate']
                else:
                    new, new_calls = old, old_calls
                    count['identity_parent_PMF_reuses'] += 1
                new_metrics = metrics(new, new_calls)
                gate = gates(old_metrics, new_metrics)
                for name, passed in gate.items():
                    summaries[law+'_'+name] += passed
                    if proposal['eligible']:
                        summaries[law+'_eligible_'+name] += passed
                row['laws'][law] = {'gates': gate, 'certificate': certificate,
                    'deltas': {k: record(new_metrics[k]-old_metrics[k]) for k in old_metrics}}
                for split, number in ((case['split'],128),('all',256)):
                    for label, dist, n in (('e6',old,old_calls),('rewrite',new,new_calls)):
                        for reward, mass in dist.items():
                            pools[(law,split,label)][reward] += mass/number
                        calls_pool[(law,split,label)] += n/number
                count['world_law_evaluations_completed'] += 1
            rows.append(row)
            if (ordinal+1) % 16 == 0:
                phase('exact_saved_and_terminal_evaluation', ordinal+1, 256)
        result['case_details'] = persist(output/'CASE_RESULTS.private.json', rows)
        result['per_world_gate_counts'] = dict(summaries)
        phase('pooled_risk_comparisons', 0, 6)
        pooled = {}
        for law in ('learned','independent'):
            pooled[law] = {}
            for split in ('iid','ood','all'):
                old = metrics(dict(pools[(law,split,'e6')]), calls_pool[(law,split,'e6')])
                new = metrics(dict(pools[(law,split,'rewrite')]), calls_pool[(law,split,'rewrite')])
                pooled[law][split] = {'old': {k:record(v) for k,v in old.items()},
                    'new': {k:record(v) for k,v in new.items()}, 'gates':gates(old,new),
                    'deltas':{k:record(new[k]-old[k]) for k in old},
                    'parent_atoms':len(pools[(law,split,'e6')]),
                    'rewrite_atoms':len(pools[(law,split,'rewrite')])}
                count['pooled_comparisons_completed'] += 1
        result.update(completed=True, cases=256, pooled=pooled,
            contextual_candidate_differs_from_parent=bool(reasons['eligible']),
            all_changed_worlds_have_exact_translation_certificate=all(
                summaries[law+'_exact_translation_certificates'] == reasons['eligible']
                for law in ('learned','independent')),
            population_quality_claim=False, no_new_independent_confirmation=True)
    except Exception as exc:
        result['failure_type'] = type(exc).__name__
    finally:
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        result.update(counts=dict(count), CPU_seconds=time.process_time()-cpu,
            wall_seconds=time.perf_counter()-wall, max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            source_sha256=sha(Path(__file__).read_bytes()))
        try:
            persist(output/'RESULT.json', result)
        except Exception:
            result['completed'] = False; result['result_write_failed'] = True
        persist(output/'SUMMARY.json', result)
    print(json.dumps({k:result.get(k) for k in ('completed','failure_type','counts','CPU_seconds','structural_reasons')},sort_keys=True))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--archive', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (40,45))
    resource.setrlimit(resource.RLIMIT_AS, (2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304,4194304))
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(TimeoutError('CPU bound')))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('wall bound')))
    signal.alarm(60)
    main(args)
