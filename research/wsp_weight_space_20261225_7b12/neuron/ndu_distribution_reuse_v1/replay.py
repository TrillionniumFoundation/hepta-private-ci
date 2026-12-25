"""Exact distribution checks on an explicitly exposed saved checkpoint run."""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import resource
import signal
import time

HERE = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin_read(path, pin):
    raw = path.read_bytes()
    require(len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256'], 'Input identity mismatch')
    return raw


def tail_loss(pmf, alpha):
    remaining, total = 1-alpha, F(0)
    for x, mass in sorted(pmf.items()):
        taken = min(remaining, mass)
        total -= taken*x
        remaining -= taken
        if not remaining:
            return total/(1-alpha)
    raise ArithmeticError('Tail mass missing')


def distribution(row):
    pairs = [(F(x['payoff']), F(x['mass'])) for x in row['pmf']]
    require(len({x for x, _ in pairs}) == len(pairs), 'Duplicate payoff atoms')
    pmf = dict(pairs)
    require(all(p > 0 and -3 <= x <= 1 for x, p in pairs), 'Payoff support or probability')
    require(sum(pmf.values(), F(0)) == 1, 'Non-unit probability')
    mean = sum((x*p for x, p in pairs), F(0))
    risk = tail_loss(pmf, F(19, 20))
    require(mean == F(row['value']) and risk == F(row['cvar95']), 'Saved mean/CVaR mismatch')
    calls = F(row['calls'])
    require(1 <= calls <= 7, 'Call support contract')
    return pmf, mean, risk, calls


def distances(a, b):
    support = sorted(set(a) | set(b))
    variation, cumulative, transport = F(0), F(0), F(0)
    previous = support[0]
    for x in support:
        transport += abs(cumulative)*(x-previous)
        difference = b.get(x, F(0))-a.get(x, F(0))
        variation += abs(difference)
        cumulative += difference
        previous = x
    require(cumulative == 0, 'CDF endpoint')
    return variation/2, transport


def compare(case, protocol, counts, summary):
    rows = []
    require(set(case['actions']) == set(protocol['all_arms']), 'Unexpected model arms')
    for action in case['actions'].values():
        body = bytes.fromhex(action['hex'])
        require(len(body) == action['bytes'] == case['states'] and hashlib.sha256(body).hexdigest() == action['sha256'], 'Frozen action identity')
        counts['verified_saved_action_vectors'] += 1
    for law in protocol['laws']:
        data = {arm: distribution(case['laws'][law][arm]) for arm in protocol['all_arms']}
        counts['verified_saved_PMFS'] += len(data)
        parent, mean0, risk0, calls0 = data['e6']
        for arm in protocol['candidate_arms']:
            pmf, mean1, risk1, calls1 = data[arm]
            delta = F(case['laws'][law][arm]['first_mass'])
            require(0 <= delta <= 1, 'First-divergence probability')
            tv, w1 = distances(parent, pmf)
            mean_change, risk_change, calls_change = mean1-mean0, risk1-risk0, calls1-calls0
            risk_bound = min(F(4), 20*w1)
            bound = w1 + risk_bound/4 + 6*delta/100
            actual = mean_change-risk_change/4-calls_change/100
            require(tv <= delta, 'TV exceeds first divergence')
            require(abs(mean_change) <= w1 <= 4*tv, 'Wasserstein/mean inequality')
            require(abs(risk_change) <= risk_bound, 'CVaR inequality')
            require(abs(calls_change) <= 6*delta, 'Call inequality')
            require(abs(actual) <= bound, 'NDU inequality')
            require(delta != 0 or parent == pmf and calls0 == calls1, 'Zero-divergence reuse')
            rows.append(dict(case=case['name'], split=case['split'], law=law, arm=arm,
                first_divergence=str(delta), total_variation=str(tv), wasserstein1=str(w1),
                mean_change=str(mean_change), cvar_change=str(risk_change), calls_change=str(calls_change),
                J_change=str(actual), absolute_J_bound=str(bound), cvar_bound=str(risk_bound)))
            item = summary.setdefault(law+':'+arm, dict(comparisons=0, zero_divergence=0, identical_payoff_distribution=0,
                risk_bound_saturates_range=0, first_divergence_total=0.0, total_variation_total=0.0,
                wasserstein1_total=0.0, absolute_J_change_total=0.0, absolute_J_bound_total=0.0))
            item['comparisons'] += 1
            item['zero_divergence'] += delta == 0
            item['identical_payoff_distribution'] += pmf == parent
            item['risk_bound_saturates_range'] += risk_bound == 4
            for key, value in [('first_divergence',delta),('total_variation',tv),('wasserstein1',w1),('absolute_J_change',abs(actual)),('absolute_J_bound',bound)]:
                item[key+'_total'] += float(value)
            counts['exact_comparisons'] += 1
    counts['cases'] += 1
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    start_cpu, start_wall = time.process_time(), time.monotonic()
    protocol_raw = (HERE/'PROTOCOL.json').read_bytes()
    protocol = json.loads(protocol_raw)
    require(hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == protocol['source_sha256'], 'Source changed')
    resource.setrlimit(resource.RLIMIT_CPU, (protocol['CPU_soft_seconds'], protocol['CPU_hard_seconds']))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('Frozen replay wall budget')))
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(TimeoutError('Frozen replay CPU budget')))
    signal.alarm(protocol['wall_seconds'])
    args.output.mkdir(parents=True, exist_ok=False)
    counts = Counter()
    rows, summary = [], {}
    try:
        manifest = json.loads(pin_read(args.inputs/'ALL_EVALUATIONS.json', protocol['evaluation_manifest']))
        require(manifest['complete'] is True and len(manifest['records']) == 256, 'Frozen complete archive')
        for source in protocol['upstream_sources']:
            pin_read(args.inputs/source['relative_to_input_root'], source)
        with (args.output/'JOURNAL.jsonl').open('x') as journal:
            for record in manifest['records']:
                name = Path(record['file'])
                require(not name.is_absolute() and '..' not in name.parts, 'Input path')
                case = json.loads(gzip.decompress(pin_read(args.inputs/name, record)))
                rows.extend(compare(case, protocol, counts, summary))
                journal.write(json.dumps({'case':case['name'],'completed_counts':dict(counts),
                    'CPU_seconds':time.process_time()-start_cpu})+'\n')
                journal.flush()
        require(counts['cases'] == 256 and counts['exact_comparisons'] == 2048, 'Incomplete archive')
        detail = (json.dumps(rows, sort_keys=True, separators=(',',':'))+'\n').encode()
        compressed = gzip.compress(detail, mtime=0)
        with (args.output/'COMPARISONS.private.json.gz').open('xb') as stream:
            stream.write(compressed)
        result = dict(schema='hepta-ndu-distribution-reuse-replay-v1', completed=True,
            counts=dict(counts), groups=summary, new_Actor_calls=0, new_gradients=0, new_worlds=0, new_value_DPs=0,
            source_sha256=protocol['source_sha256'], protocol_sha256=hashlib.sha256(protocol_raw).hexdigest(),
            exact_comparison_artifact=dict(bytes=len(compressed),sha256=hashlib.sha256(compressed).hexdigest()),
            first_divergence='Reused saved root_eval first_mass, source-pinned; not recomputed here',
            statistics_scope='Descriptive aggregates only; no independent confirmation or population inference',
            CPU_seconds=time.process_time()-start_cpu,wall_seconds=time.monotonic()-start_wall,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception as error:
        result = dict(schema='hepta-ndu-distribution-reuse-replay-v1', completed=False,counts=dict(counts),
            error=repr(error), CPU_seconds=time.process_time()-start_cpu, wall_seconds=time.monotonic()-start_wall)
        raise
    finally:
        if 'result' in locals():
            with (args.output/'RESULT.json').open('x') as stream:
                json.dump(result,stream,indent=2,sort_keys=True);stream.write('\n')
            print(json.dumps(result))
        signal.alarm(0)


if __name__ == '__main__':
    main()
