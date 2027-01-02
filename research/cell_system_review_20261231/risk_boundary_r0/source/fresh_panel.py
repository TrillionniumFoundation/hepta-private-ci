"""One preregistered fresh validation stream per already-frozen candidate.

The caller supplies the actual native gate. Every sample chunk is saved before
its gate call. No training, changed candidate, replayed old counts or adoption.
"""
from bisect import bisect_right
import hashlib
import json
from pathlib import Path
import platform
import random
import struct
import sys
import time


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def run(source_root, output, protocol, read_file, write_file, write_json, gate):
    raw = read_file(Path(source_root)/'FROZEN_CANDIDATES_R0.json')
    frozen = json.loads(raw)
    plan = protocol['fresh_panel']
    need(frozen['schema'] == 'hepta.d5-risk-boundary.frozen-candidates.r0', 'candidate schema')
    need(frozen['training_fits'] == 0 and frozen['old_validation_consumed_by_new_gate'] is False,
         'original projection scope')
    need(len(frozen['records']) == 96 and len(frozen['catalog']) == 32, 'whole panel')
    Q, D, base = 1 << 24, 7372800, 1 << 23
    catalog = frozen['catalog']
    need(all(type(r) is list and len(r) == 2 and all(type(x) is int and 1 <= x <= D for x in r)
             for r in catalog), 'complete integer component law')
    need(sum(r[0] for r in catalog) == sum(r[1] for r in catalog) == D, 'component normalization')
    wanted = {(family, replica) for family in ('quarter', 'half', 'three_quarters')
              for replica in range(32)}
    observed = {(r['family'], r['replica']) for r in frozen['records']}
    need(observed == wanted and len(observed) == 96, 'candidate family/replica identities')
    need(plan['checkpoints'] == [256, 512, 1024, 2048, 4096, 8192, 16384]
         and plan['threshold'] == 3840 and plan['series_round'] == 0
         and plan['round_error_budget'] == [1, 40]
         and plan['candidate_error_budget'] == [1, 3840], 'frozen statistical budget')
    need(plan['seed_namespace'] == 'hepta.d5.risk-boundary.a77714.r0.fresh96.20261231',
         'frozen fresh namespace')
    value_raw = read_file(Path(source_root)/'Q16_VALUE_DIAGNOSTIC_R1_RESULT.json')
    value = json.loads(value_raw)
    need(value['schema'] == 'hepta.value-bridge.q16-diagnostic.r1'
         and len(value['records']) == 480 and value['new_samples'] == 0
         and value['new_statistical_gates'] == 0 and value['owner_adoptions'] == 0,
         'existing exhaustive conditional Q16 values')
    value_rows = {}
    for row in value['records']:
        key = (row['family'], row['replica'])
        value_rows.setdefault(key, []).append(row)
    need(set(value_rows) == wanted and all(len(rows) == 5 for rows in value_rows.values()),
         'all fixed candidate/fee values')
    samples = Path(output)/'samples'
    samples.mkdir(mode=0o700)
    total_samples = total_calls = 0
    records = []
    started = time.monotonic()
    for candidate in frozen['records']:
        need(set(candidate) == {'family', 'replica', 'alternate_word', 'shrink_word'},
             'no historical validation fields in candidate')
        family, replica = candidate['family'], candidate['replica']
        a, c = candidate['alternate_word'], candidate['shrink_word']
        need(type(replica) is int and type(a) is int and type(c) is int and Q//4 <= a <= 3*Q//4,
             'typed frozen candidate')
        expected_c = (a+base+1)//2 if a < base else (a+base)//2
        need(c == expected_c, 'original selected shrink word')
        d = c+(1 if c <= base else -1)*(abs(base-c)//4)
        label = family+'_'+str(replica)
        directory = samples/label
        directory.mkdir(mode=0o700)
        seed_text = '\0'.join((plan['seed_namespace'], digest(raw), family, str(replica)))
        seed_bytes = hashlib.sha256(seed_text.encode('ascii')).digest()
        seed = int.from_bytes(seed_bytes, 'big')
        rng = random.Random(seed)
        k = {'quarter': 1, 'half': 2, 'three_quarters': 3}[family]
        masses = [(4-k)*u+k*v for u, v in catalog]
        cumulative = []
        s = 0
        for mass in masses:
            s += mass
            cumulative.append(s)
        need(s == 4*D and all(m > 0 for m in masses), 'exact sampling law')
        write_json(directory/'VALIDATION_INTENT.json', {
            'candidate': candidate, 'boundary_word': d,
            'candidate_source_sha256': digest(raw),
            'seed_text': seed_text, 'seed_sha256': seed_bytes.hex(),
            'seed_integer_decimal': str(seed), 'rng': 'random.Random / MT19937',
            'rng_state_before': rng.getstate(),
            'python_implementation': platform.python_implementation(), 'python_version': sys.version,
            'law_masses_over_4D': masses, 'denominator': 4*D,
            'checkpoints': plan['checkpoints'], 'first_crossing_stops_actual_sampling': True,
            'no_old_validation_counts': True, 'native_gate_called_yet': False,
        })
        counts = [0]*32
        prefix_records = []
        observed_n = 0
        accepted = False
        sample_wall = sample_cpu = 0.0
        record_start = time.monotonic()
        if c != base:
            for end in plan['checkpoints']:
                begin = observed_n
                chunk = bytearray(struct.pack('<8sII', b'D5RKSMP0', begin, end))
                ws, cs = time.monotonic(), time.process_time()
                for _ in range(begin, end):
                    rank = rng.randrange(4*D)
                    word = bisect_right(cumulative, rank)
                    need(0 <= word < 32, 'sample support')
                    counts[word] += 1
                    chunk.extend(struct.pack('<IB', rank, word))
                sample_wall += time.monotonic()-ws
                sample_cpu += time.process_time()-cs
                observed_n = end
                need(sum(counts) == end, 'complete prefix counts')
                chunk_id = write_file(directory/('prefix_'+str(end)+'.bin'), bytes(chunk))
                rows = [(u, v, n) for (u, v), n in zip(catalog, counts)]
                called = gate('fresh_'+label+'_'+str(end), rows, a, c, d)
                need(type(called['accepted']) is bool and called['no_update'] is False,
                     'actual native decision and nontrivial policy')
                total_calls += 1
                prefix_records.append({'n': end, 'counts': list(counts), 'sample_chunk': chunk_id,
                                       'gate': called})
                if called['accepted']:
                    accepted = True
                    break
        total_samples += observed_n
        theta_word = k*Q//4
        domain = [Q//4, d] if c < base else ([d, 3*Q//4] if c > base else [Q//4, 3*Q//4])
        fees = []
        for original in value_rows[(family, replica)]:
            need(original['candidate_word'] == c and original['boundary_word'] == d
                 and original['hypothetical_domain_words'] == domain
                 and original['nonfee_costs_measured'] is False, 'same actual policy and risk domain')
            lower = int(original['minimum_lower_q128'])
            upper = int(original['minimum_upper_q128'])
            need(lower <= upper and original['fee'] in plan['fee_fractions'], 'frozen fee result')
            fees.append({'fee': original['fee'], 'risk_domain_words': domain,
                         'conditional_lower_q128': str(lower), 'conditional_upper_q128': str(upper),
                         'strictly_positive_fee_only_lower': lower > 0,
                         'new_risk_gate_and_positive_fee_only_lower': accepted and lower > 0,
                         'additional_cost_must_be_strictly_below_q128': str(lower),
                         'nonfee_costs_measured': False, 'owner_adoption_eligible': False,
                         'refusal': 'missing_complete_cost_mapping_and_original_owner_evidence'})
        need(len({tuple(r['fee']) for r in fees}) == 5, 'all five distinct fees')
        record = {'candidate': candidate, 'risk_boundary_word': d, 'risk_domain_words': domain,
                  'accepted': accepted, 'no_update': c == base, 'sample_count': observed_n,
                  'prefixes': prefix_records, 'first_crossing_n': observed_n if accepted else None,
                  'known_law_risk_domain_covered': domain[0] <= theta_word <= domain[1],
                  'known_law_used_for_gate_or_candidate': False,
                  'sampling_wall_seconds': sample_wall, 'sampling_cpu_seconds': sample_cpu,
                  'record_wall_seconds': time.monotonic()-record_start,
                  'rng_state_after': rng.getstate(), 'fees': fees,
                  'old_validation_used': False, 'new_fit': False, 'owner_adoptions': 0}
        write_json(directory/'VALIDATION_RESULT.json', record)
        records.append(record)
    need(len(records) == 96 and total_samples <= 96*16384 and total_calls <= 96*7,
         'frozen whole panel bounds')
    summary = []
    for family in ('quarter', 'half', 'three_quarters'):
        rows = [r for r in records if r['candidate']['family'] == family]
        summary.append({'family': family, 'candidates': len(rows),
                        'accepted': sum(r['accepted'] for r in rows),
                        'wrong_domain_acceptances': sum(r['accepted'] and not r['known_law_risk_domain_covered'] for r in rows),
                        'new_validation_episodes': sum(r['sample_count'] for r in rows),
                        'first_crossings': [r['first_crossing_n'] for r in rows],
                        'joint_fee_only_acceptances': [
                            {'fee': fee, 'count': sum(f['new_risk_gate_and_positive_fee_only_lower']
                                                     for r in rows for f in r['fees'] if f['fee'] == fee)}
                            for fee in plan['fee_fractions']]})
    return {'schema': 'hepta.d5-risk-boundary.fresh-panel.r0', 'records': records, 'summary': summary,
            'new_validation_episodes': total_samples, 'new_native_validation_calls': total_calls,
            'new_training_fits': 0, 'owner_adoptions': 0, 'full_cost_eligible': 0,
            'candidate_projection_sha256': digest(raw), 'saved_conditional_value_sha256': digest(value_raw),
            'elapsed_seconds': time.monotonic()-started,
            'scope': 'new pseudorandom finite-law validation; risk guarantee conditional on IID model; complete cost and owner absent'}
