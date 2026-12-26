"""Read saved evidence only; no model, compiler, graph DP or policy replay."""
from fractions import Fraction as F
from collections import defaultdict
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import zipfile


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def document(entries, name, decoder):
    obj = json.loads(entries[name + '.json'])
    values = []
    for i, expected in enumerate(obj['fraction_parts']):
        raw = entries[name + '.fractions.' + str(i).zfill(3) + '.bin']
        assert pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}
        first, rows = decoder.slots(raw)
        assert first == len(values) == expected['first'] and len(rows) == expected['count']
        assert all(len(row) == 1 for row in rows)
        values.extend(row[0] for row in rows)
    assert len(values) == obj['fraction_count']
    def walk(x):
        if type(x) is dict:
            if set(x) == {'$fraction'}:
                assert type(x['$fraction']) is int and 0 <= x['$fraction'] < len(values)
                return values[x['$fraction']]
            return {k: walk(v) for k, v in x.items()}
        if type(x) is list:
            return [walk(v) for v in x]
        return x
    return walk(obj['document']), len(values)


def at(vector, theta):
    return theta * vector[0] + (1 - theta) * vector[1]


def certificate(hull, original):
    original = [tuple(v) for v in original]  # Preserve declared Cartesian multiplicity.
    assert all(tuple(v) in original for v in hull['vectors'])
    assert hull['cuts'][0] == 0 and hull['cuts'][-1] == 1
    assert len(hull['cuts']) == len(hull['vectors']) + 1
    checks = 0
    for i, active in enumerate(hull['vectors']):
        lo, hi = hull['cuts'][i:i + 2]
        assert lo < hi
        for v in original:
            for theta in (lo, hi):
                assert at(v, theta) <= at(active, theta)
                checks += 1
    return checks


def pmf(rows, prefix):
    result = {}
    for row in rows:
        key = (row['reward'], row['suffix_calls'] + prefix)
        assert key not in result and 0 < row['probability'] <= 1
        result[key] = row['probability']
    assert sum(result.values(), F(0)) == 1
    return result


def metrics(values, eta, prefix):
    mean = sum((r * p for (r, n), p in values.items()), F(0))
    calls = sum((n * p for (r, n), p in values.items()), F(0))
    remaining, loss = F(1, 20), F(0)
    for (reward, _), probability in sorted(values.items()):
        take = min(remaining, probability)
        loss -= take * reward
        remaining -= take
        if not remaining:
            break
    assert remaining == 0
    risk = loss * 20
    fixed = mean - 5 * sum((p * max(-r - eta, F(0)) for (r, n), p in values.items()), F(0))
    fixed -= calls / 100 + eta / 4
    value = mean - risk / 4 - calls / 100
    assert value >= fixed
    return dict(mean=mean, calls=calls, CVaR95=risk, research_J=value,
                fixed_eta_lower_bound=fixed, eta_gap=value-fixed, prefix_calls=prefix)


def canonical(values):
    return [[str(r), n, str(p)] for (r, n), p in sorted(values.items())]


def old_saved_pmf(raw, decoder):
    # HPTSPM1 is the independently pinned support-safe producer's version.
    # Its canonical row encoding is the same joint reward/call format.
    import struct
    from math import gcd
    assert len(raw) >= 16
    magic, count, size = struct.unpack_from('<8sII', raw)
    assert magic in (b'HPTGPM1\0', b'HPTSPM1\0') and count == 2
    assert 1 <= size <= 8192 and 16 + size <= len(raw) and raw[16] != 0
    denominator = int.from_bytes(raw[16:16+size], 'big')
    position, answer, prior, all_gcd = 16+size, {}, None, denominator
    for _ in range(count):
        reward, position = decoder.fraction(raw, position)
        assert -4 <= reward <= 1
        assert max(abs(reward.numerator).bit_length(), reward.denominator.bit_length()) <= 128
        assert position+5 <= len(raw)
        calls, length = struct.unpack_from('<BI', raw, position)
        position += 5
        assert 1 <= calls <= 7 and 1 <= length <= 8192 and position+length <= len(raw)
        assert raw[position] != 0
        numerator = int.from_bytes(raw[position:position+length], 'big')
        position += length
        assert 0 < numerator <= denominator
        all_gcd = gcd(all_gcd, numerator)
        key = (reward, calls)
        assert prior is None or key > prior
        prior = key
        answer[key] = F(numerator, denominator)
    assert position == len(raw) and all_gcd == 1 and sum(answer.values(), F(0)) == 1
    return answer


def audit(study, old_bundle):
    work = study / 'run_local_v2' / 'work'
    decoder_path = study / 'code' / 'evidence_decode.py'
    assert pin(decoder_path.read_bytes())['sha256'] == '2ff01632e14d5eeb8b445e70551fa7db2a92589b12f89866c968e4c58aa17515'
    spec = importlib.util.spec_from_file_location('old_evidence_decoder_only', decoder_path)
    decoder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(decoder)
    summary = json.loads((work / 'SUMMARY.json').read_bytes())
    dispatch = json.loads((work / 'DISPATCH.json').read_bytes())
    assert summary['completed'] is dispatch['scientific_completed'] is True
    assert dispatch['child_returncode'] == 0 and dispatch['science_child_dispatch_bound'] == [1, 1]
    entries, locations, parts = {}, {}, []
    assert len(summary['evidence']['parts']) == 14
    for index in range(14):
        path = work / ('EVIDENCE_' + str(index).zfill(2) + '.zip')
        expected = summary['evidence']['parts'][index]
        raw = path.read_bytes()
        assert expected['file'] == path.name and pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}
        with zipfile.ZipFile(path) as z:
            members = json.loads(z.read('MANIFEST.json'))['entries']
            assert len(z.namelist()) == len(set(z.namelist()))
            assert set(z.namelist()) == {x['name'] for x in members} | {'MANIFEST.json'}
            for item in members:
                body = z.read(item['name'])
                assert pin(body) == {k: item[k] for k in ('bytes', 'sha256')}
                assert item['name'] not in entries
                entries[item['name']] = body
                locations[item['name']] = dict(part=index, **item)
        parts.append(dict(file=path.name, **pin(raw)))
    assert locations == {x['name']: x for x in summary['evidence']['entries']}
    assert locations['RESULT.json'] == summary['result_record']
    result = json.loads(entries['RESULT.json'])
    assert result['completed'] is True and result['profiles'] == summary['profiles']
    for name in ('PROTOCOL.json', 'SOURCE_BINDINGS.json'):
        assert entries[name] == (study / name).read_bytes()
    qualification, _ = document(entries, 'SYNTHETIC_QUALIFICATION', decoder)
    assert qualification['passed'] is True and len(qualification['fixtures']) == 4
    loaded, _ = document(entries, 'INPUT_VALIDATION', decoder)
    assert loaded['counts']['paired_control_nodes_validated'] == 396
    old_manifest_raw = (old_bundle / 'MANIFEST.json').read_bytes()
    old_manifest = json.loads(old_manifest_raw)
    old_pmfs, old_pins = {}, {}
    for law in ('learned_exact', 'archived_independent'):
        for label in ('e6', 'safe', 'global'):
            name = law + '_' + label + '.pmf.bin'
            raw = (old_bundle / name).read_bytes()
            assert pin(raw) == old_manifest['files'][name]
            old_pmfs[(law, label)] = old_saved_pmf(raw, decoder)
            old_pins[name] = pin(raw)
    profiles, catalog = [], []
    total_checks = 0
    for node in (0, 66):
        name = 'ROOT_' + str(node).zfill(3)
        doc, n_fractions = document(entries, name, decoder)
        assert doc['node'] == node and doc['depth'] == 2
        heads = doc['heads']
        originals = doc['independent_Cartesian_policy_vectors']
        assert set(originals) == set(heads['actions'])
        checks = sum(certificate(heads['actions'][a], values) for a, values in originals.items())
        checks += certificate(heads['value'], [v for values in originals.values() for v in values])
        assert checks == doc['counts']['all_theta_certificate_inequalities']
        total_checks += checks
        for query in doc['normalized_Bayes_queries']:
            scores = {a: max(at(v, query['theta']) for v in hull['vectors']) for a, hull in heads['actions'].items()}
            assert scores == query['scores']
            winner = min(int(a) for a in scores if scores[a] == max(scores.values()))
            assert winner == query['action']
        identities, reports = [], []
        for record in doc['fixed_prior_PMFS']:
            theta, prefix = record['theta'], doc['prior_calls']
            values = [pmf(rows, prefix) for rows in record['components']]
            mixture = defaultdict(F)
            for coefficient, component in ((theta, values[0]), (1-theta, values[1])):
                for key, probability in component.items():
                    mixture[key] += coefficient * probability
            mixture = {key: probability for key, probability in mixture.items() if probability}
            assert mixture == pmf(record['mixture'], prefix)
            assert [metrics(value, doc['eta'], prefix) for value in values] == record['component_metrics']
            stats = metrics(mixture, doc['eta'], prefix)
            assert stats == record['mixture_metrics']
            root_value = max(at(v, theta) for v in heads['value']['vectors'])
            assert stats['fixed_eta_lower_bound'] + doc['eta']/4 + F(prefix,100) == root_value
            oracle = theta * max(v[0] for v in heads['value']['vectors'])
            oracle += (1-theta) * max(v[1] for v in heads['value']['vectors'])
            assert oracle-root_value == record['perfect_law_information_upper_gap'] >= 0
            pair = [canonical(value) for value in values]
            identity = hashlib.sha256(json.dumps(pair, separators=(',', ':')).encode()).hexdigest()
            identities.append(identity)
            matches = {label: all(value == old_pmfs[(law,label)] for law,value in zip(('learned_exact','archived_independent'), values))
                       for label in ('e6','safe','global')}
            reports.append(dict(theta=str(theta), action=record['action'], component_outcome_signature=identity,
                old_fixed_policy_component_PMF_matches=matches,
                mixture_metrics_display={k: float(v) for k,v in stats.items()}))
            catalog.append(dict(profile_node=node, initial_controller_prior=str(theta), prefix_calls=prefix,
                component_PMFS_including_prefix_calls=pair,
                component_law_order=['learned_exact','archived_independent'],
                controller_is_frozen_when_unknown_outer_law_mixture_changes=True,
                controller_document_pin=pin(entries[name+'.json']), component_outcome_signature=identity))
        assert [r['theta'] for r in doc['fixed_prior_PMFS']] == [F(0),F(1,2),F(1)]
        profiles.append(dict(node=node,fraction_count=n_fractions,
            all_theta_certificate_inequalities_rechecked=checks,
            global_value_hull_vectors=len(heads['value']['vectors']),
            root_action_hull_vector_counts={a:len(h['vectors']) for a,h in heads['actions'].items()},
            root_actions_at_all_saved_exact_knots=[p['action'] for p in doc['all_theta_partition']['points']],
            root_actions_on_all_saved_open_intervals=[p['action'] for p in doc['all_theta_partition']['open_intervals']],
            distributionally_distinct_frozen_policies_on_two_laws=len(set(identities)), fixed_prior_diagnostics=reports))
    catalog_raw = (json.dumps(dict(schema='joint-law-history-frozen-root-policy-catalog-v1',
        source_protocol_pin=pin(entries['PROTOCOL.json']),
        profiles_must_remain_distinct_unless_new_mixture_class_declared=True,policies=catalog),indent=2)+'\n').encode()
    return dict(schema='joint-law-history-v2-independent-saved-audit-v1',passed=True,parts=parts,
        entry_count=len(entries),all_14_slots_and_all_members_verified=True,RESULT_pin=pin(entries['RESULT.json']),
        component_PMFS_rechecked=12,component_mixtures_rechecked=6,all_theta_certificate_inequalities_rechecked=total_checks,
        independent_CVaR_method='worst 1/20 mass accumulation by sorted loss',profiles=profiles,
        old_policy_PMF_comparison=dict(post_hoc_readonly_deduplication=True,old_bundle_manifest_pin=pin(old_manifest_raw),
            old_PMF_pins=old_pins,no_new_policy_selection_or_DP=True),private_catalog_pin=pin(catalog_raw),
        actual_worlds_generated=0,Actor_calls=0,graph_DP_reexecutions=0,gradient_updates=0,qualification_reruns=0),catalog_raw


def save_new(path, raw):
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    assert not sys.flags.optimize
    study = Path(__file__).resolve().parent
    old_bundle = study.parents[1] / 'runtime' / 'root_lottery_v1' / 'bundle'
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    signal.alarm(15)
    source = pin(Path(__file__).read_bytes())
    intent = dict(schema='saved-evidence-only-audit-intent-v1', source_pin=source,
        CPU_soft_hard_seconds=[10,12], wall_alarm_seconds=15,
        original_science_reexecutions_allowed=0,
        no_model_or_DP_imports=True, no_policy_optimization=True)
    save_new(study/'SAVED_AUDIT_V3_INTENT.json', (json.dumps(intent,indent=2)+'\n').encode())
    start_cpu, start_wall = time.process_time(), time.monotonic()
    result = dict(passed=False, source_pin=source)
    try:
        result, catalog = audit(study, old_bundle)
        save_new(study/'ROOT_POLICY_CATALOG.private.json', catalog)
    except BaseException as error:
        result.update(passed=False, failure_type=type(error).__name__,
                      failure_message=str(error)[:2000], failure_traceback=traceback.format_exc()[-8000:])
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        result.update(source_pin=source, audit_CPU_seconds=time.process_time()-start_cpu,
                      audit_wall_seconds=time.monotonic()-start_wall,
                      counters_scope='saved artifact validation and exact scalar algebra only')
        save_new(study/'INDEPENDENT_SAVED_AUDIT_V3.json',
                 (json.dumps(result,indent=2,sort_keys=True)+'\n').encode())
    print(json.dumps({k:result[k] for k in ('passed','audit_CPU_seconds','audit_wall_seconds')}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
