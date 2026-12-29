"""Read existing B2 values; no candidate, codec, target source or solver import.

The new 16-action routing model is a deliberately optimistic counterfactual.
It is not the already-executed five-action/common-four-block controller.
"""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import math
import os
import resource
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / 'vendor'))
from proof_math import exp_interval, STATS
from robust_kl import log_interval

ETA = F(4)
CHECKS = []
MAX_WIDTH = F(1, 1 << 160)
START = time.monotonic()


def require(condition, label):
    CHECKS.append({'label': label, 'passed': bool(condition)})
    if not condition:
        raise ValueError(label)
    if time.monotonic() - START >= 90:
        raise TimeoutError('Fixed saved-word arithmetic wall budget')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def exact(value):
    require(type(value) is dict and set(value) == {'numerator', 'denominator'},
            'Exact original Fraction JSON projection')
    return F(int(value['numerator']), int(value['denominator']))


def load(rec):
    raw = Path(rec['path']).read_bytes()
    require(pin(raw) == {k: rec[k] for k in ('bytes', 'sha256')}, 'Complete pinned original: ' + rec['path'])
    return json.loads(raw)


def project(value):
    if type(value) is F:
        return str(value)
    if type(value) in (tuple, list):
        return [project(x) for x in value]
    if type(value) is dict:
        return {k: project(v) for k, v in value.items()}
    return value


def save(path, value):
    raw = (json.dumps(project(value), sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    require(path.read_bytes() == raw, 'Complete create-only arithmetic output: ' + path.name)
    return pin(raw)


def sub(left, right):
    return left[0] - right[1], left[1] - right[0]


def ce(values):
    """Normalized real uniform-two-context CE, enclosed without libm."""
    require(len(values) == 2 and all(0 <= x <= 1 for x in values), 'Fixed positive net-value domain')
    terms = [exp_interval(-ETA * x) for x in values]
    lo = (terms[0][0] + terms[1][0]) / 2
    hi = (terms[0][1] + terms[1][1]) / 2
    log_lo = log_interval(lo)[0]
    log_hi = log_interval(hi)[1]
    answer = -log_hi / ETA, -log_lo / ETA
    require(0 <= answer[1] - answer[0] <= MAX_WIDTH, 'Fixed rational CE enclosure width')
    return answer


def fee_contract(study):
    policy = study['fee_policy']; value = policy['value']
    price = F(value['price_nominal'])
    require(price == F(1, 2000) and value['new_critic_units'] == 1
            and value['new_whole_modal_units'] == [1, 1, 1, 1]
            and value['static_base_units'] == 6 and value['dynamic_base_units'] == 7,
            'Saved normative tariff, not a guessed fee or an altered price')
    raw_price = float.fromhex(value['price_actual_hex'])
    require(raw_price.hex() == float(price).hex(), 'Original binary64 price word')
    emit, refine, extra = exact(policy['emit']), exact(policy['refine']), exact(policy['extra'])
    require(emit == F.from_float(9 * raw_price) == F(value['emit_actual_fraction'])
            and refine == F.from_float(18 * raw_price) == F(value['refine_actual_fraction']),
            'Preserved original F64 fee multiplication words')
    require(extra == F.from_float(struct.unpack('>d', bytes.fromhex(value['extra_root_F64_word']))[0])
            == F(value['extra_root_exact']), 'Preserved extra-root fee word')
    require(hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            == policy['identity'], 'Saved immutable fee-policy identity')
    fees = []; all_totals = []
    for i, record in enumerate(study['fee_records']):
        q = record['fees']; c = exact(q['critic'])
        require(c == value['new_critic_units'] * price, 'Actual additional critic fee row ' + str(i))
        common = F(value['setup']) + record['visible_count'] * F(value['copy_price']) + extra
        totals = tuple(exact(x) for x in q['static_total'])
        require(len(totals) == 16 and totals == tuple(6 * price + emit + common + m.bit_count() * price
                    for m in range(16)), 'All16 static fees from actual visible count and preserved words row ' + str(i))
        require(exact(q['dynamic_root']) == 7 * price + common + 4 * price
                and all(exact(x) == refine for x in q['current'])
                and all(exact(x) == emit + price for x in q['terminal']),
                'Existing dynamic-root/edge/terminal fee positions row ' + str(i))
        require(record['constant_static_bypass_does_not_run_or_pay_critic'] is True
                and record['Stop_pays_actual_common_four_blocks_and_critic_but_no_dynamic_entry'] is True,
                'Existing prefix semantics are distinct from the proposed early menu')
        require(q['resource_policy_sha256'] == policy['identity']
                and q['old_fee_record_sha256'] == value['old_fee_source_sha256'], 'Original fee source binding')
        fees.append(c); all_totals.append(totals)
    require(len(fees) == 2 and fees[0] == fees[1], 'Same actual critic fee on the two development contexts')
    return tuple(fees), tuple(all_totals), {'policy_identity': policy['identity'],
        'critic_exact': fees[0], 'critic_F64_word': F.from_float(float(fees[0])),
        'critic_F64_minus_exact': F.from_float(float(fees[0])) - fees[0],
        'emit_saved_word': emit, 'refine_saved_word': refine, 'extra_root_saved_word': extra,
        'new_price_exact': price, 'visible_counts': tuple(x['visible_count'] for x in study['fee_records']),
        'hardware_time_calibrated': False,
        'no_dynamic_entry_or_refine_fee_in_this_counterfactual_static_subset_menu': True}


def obtain_rows(study, analysis, name, totals):
    endpoint = study[name]; exact_rows = []; word_rows = []; identities = []
    for i, (row, local) in enumerate(zip(endpoint['rows'], endpoint['local_objectives'])):
        outputs = {tuple(x['key']): x for x in row['outputs']}
        require(len(outputs) == 24, 'Complete saved endpoint24 outputs, without regeneration')
        values = []
        for mask in range(16):
            quality = outputs['static', mask]['quality']
            q = tuple(exact(x) for x in quality['per_modality']); gross = exact(quality['joint'])
            require(len(q) == 4 and all(0 <= x <= 1 for x in q)
                    and gross == sum(q) / 8 + min(q) / 2,
                    'Independent exact joint formula on saved quality, ' + name + '/' + str(i) + '/' + str(mask))
            values.append(gross - totals[i][mask])
        diag = tuple(F(x) for x in analysis['diagnostics'][name]['rows'][i]['exact_quality_and_static_fee_net'])
        require(tuple(values) == diag, 'Join root16 Fraction diagnostic to original saved quality and fees')
        saved = local['static_values']
        require(len(saved) == 16 and all(type(x) is float and math.isfinite(x) for x in saved),
                'All16 returned F64 static net values')
        require(all(float(q).hex() == v.hex() for q, v in zip(values, saved)),
                'Original float(exact gross minus exact static fee) conversion for every saved word')
        require(local['fees'] == study['fee_records'][i]['fees'], 'Original local objective used the same full fee record')
        exact_rows.append(tuple(values)); word_rows.append(tuple(F.from_float(x) for x in saved))
        identities.append({k: row[k] for k in ('row_identity', 'packet_identity', 'actuator_identity', 'base_identity', 'target_law_identity')})
    require(len(exact_rows) == 2, 'Two fixed development contexts')
    return tuple(exact_rows), tuple(word_rows), identities


def oracle(rows, fees):
    per_row_best = tuple(max(range(16), key=lambda m: (row[m], -m)) for row in rows)
    ceilings = tuple(row[m] for row, m in zip(rows, per_row_best))
    static = tuple(ce(tuple(row[m] for row in rows)) for m in range(16))
    best = max(range(16), key=lambda m: (static[m][0], -m))
    require(all(static[best][0] > static[m][1] for m in range(16) if m != best),
            'Unique global constant-mask optimum proved by disjoint exact intervals')
    free = ce(ceilings); paid = ce(tuple(x - c for x, c in zip(ceilings, fees)))
    free_gap, paid_gap = sub(free, static[best]), sub(paid, static[best])
    require(free_gap[0] >= -MAX_WIDTH, 'Context oracle includes every global constant subset')
    require(paid_gap[1] < 0, 'Even the ideal16-action selector cannot recover the actual critic fee here')
    require(sub(free, paid)[0] <= fees[0] <= sub(free, paid)[1],
            'Equal root fee translated outside uniform CE exactly once')
    return {'per_context_best_masks': per_row_best, 'per_context_best_net': ceilings,
        'per_context_paid_oracle_net': tuple(x - c for x, c in zip(ceilings, fees)),
        'best_global_static_mask': best, 'all16_global_static_CE_intervals': static,
        'best_global_static_CE_interval': static[best], 'free_oracle_CE_interval': free,
        'paid_oracle_CE_interval': paid, 'free_adaptivity_gain_interval': free_gap,
        'maximum_common_affordable_critic_fee_interval': free_gap,
        'paid_oracle_minus_best_global_static_interval': paid_gap,
        'positive_deficit_even_for_perfect_selector': (-paid_gap[1], -paid_gap[0]),
        'per_context_paid_oracle_minus_same_global_mask': tuple(x - c - row[best] for x, c, row in zip(ceilings, fees, rows)),
        'normalized_all_policy_upper_bound': True, 'target_oracle_deployed': False}


def main():
    for kind, soft, hard in ((resource.RLIMIT_AS, 384 << 20, 384 << 20),
                             (resource.RLIMIT_CPU, 85, 90), (resource.RLIMIT_FSIZE, 8 << 20, 8 << 20)):
        _, cap = resource.getrlimit(kind); bound = hard if cap == resource.RLIM_INFINITY else min(cap, hard)
        resource.setrlimit(kind, (min(soft, bound), bound))
    output = ROOT / 'first_saved_analysis_v1'; output.mkdir(exist_ok=False)
    result = {'schema': 'ndu.modal4.static-menu-oracle-result.v1', 'passed': False,
        'new_target_model_encoder_native_codec_or_score_calls': 0, 'checks': CHECKS}
    try:
        pins = json.loads((ROOT / 'INPUT_AND_SOURCE_PINS.json').read_bytes())
        for rec in pins['B2_semantic_sources'].values():
            raw = Path(rec['path']).read_bytes(); require(pin(raw) == {k: rec[k] for k in ('bytes', 'sha256')},
                'Exact inherited semantic-source original: ' + rec['path'])
        for dest, rec in pins['pure_math_originals'].items():
            require(pin((ROOT / dest).read_bytes()) == {k: rec[k] for k in ('bytes', 'sha256')},
                'Unchanged pure-math original: ' + dest)
        actual = load(pins['saved_inputs']['actual_result']); analysis = load(pins['saved_inputs']['root_public_analysis'])
        require(actual['passed'] is True and analysis['passed'] is True and analysis['source'] ==
                {k: pins['saved_inputs']['actual_result'][k] for k in ('bytes', 'sha256')}, 'Original B2 result to root public diagnostic')
        study = actual['study']; fees, totals, fee = fee_contract(study)
        phases = {}; compact = {}
        for name in ('baseline', 'shared'):
            exact_rows, word_rows, identities = obtain_rows(study, analysis, name, totals)
            q = oracle(exact_rows, fees)
            # This is a real function of the original returned binary64 net
            # values and the actual float-converted critic fee. It does not
            # claim that a counterfactual NumPy graph has been executed.
            c64 = tuple(F.from_float(float(c)) for c in fees)
            w = oracle(word_rows, c64)
            saved_globals = study[name]['global_objectives']['static_comparators']
            require(tuple(x['mask'] for x in saved_globals) == tuple(range(16)), 'Original ordered16 static global returns')
            best = q['best_global_static_mask']; machine_best = saved_globals[best]['value']
            require(best == w['best_global_static_mask'] == study[name]['global_objectives']['best_static_development_diagnostic'],
                    'Exact-quality, saved-word and original machine best constant mask agree')
            phases[name] = {'identities': identities, 'exact_quality_and_fee_model': q,
                'saved_binary64_point_model_with_binary64_critic_fee': w,
                'max_static_net_conversion_error': max(abs(a-b) for x,y in zip(exact_rows,word_rows) for a,b in zip(x,y)),
                'actual_saved_global_static_machine_value': {'value': machine_best, 'hex': machine_best.hex(), 'exact_word': F.from_float(machine_best)},
                'machine_saved_value_minus_normalized_real_word_CE':
                    sub((F.from_float(machine_best),)*2, w['best_global_static_CE_interval']),
                'no_whole_graph_IEEE_error_claim': True}
            compact[name] = {'row_identities': identities, 'net_exact_quality': exact_rows,
                'net_saved_binary64_words': word_rows, 'critic_exact': fees, 'critic_word': c64,
                'saved16_global_machine_values': saved_globals}
        require(tuple(x['packet_identity'] for x in phases['baseline']['identities']) ==
                tuple(x['packet_identity'] for x in phases['shared']['identities']) and
                tuple(x['target_law_identity'] for x in phases['baseline']['identities']) ==
                tuple(x['target_law_identity'] for x in phases['shared']['identities']), 'Same actual contexts/target law across owner families')
        compact_pin = save(output / 'COMPACT_SAVED_INPUTS.json', compact)
        result.update(passed=True, fee_contract=fee, endpoints=phases, compact_input=compact_pin,
            uniform_context_weights=('1/2','1/2'), inverse_temperature='4',
            scope='Fixed saved2-context16-subset tables; ideal pre-actuator target oracle with explicit critic tariff. Not an executed or deployed actor.',
            actual_existing_critic_is_five_action_after_common_four_block_prefix=True,
            new16_output_critic_or_budget_contract_not_implemented=True,
            exact_common_root_log_word_shift_cancels_in_relative_gains=True,
            full_recursive_C0_or_physical_action_table_changed=False,
            source_N7_and_prices_unchanged=True, exp_stats=STATS,
            elapsed_seconds=time.monotonic()-START, error=None)
    except BaseException as exc:
        result.update(error={'type':type(exc).__name__, 'message':str(exc)}, elapsed_seconds=time.monotonic()-START)
    result['check_count'] = len(CHECKS)
    p = save(output / 'RESULT.json', result)
    print(json.dumps({'passed':result['passed'], 'checks':result['check_count'], 'result':p,
                      'elapsed_seconds':result['elapsed_seconds']}, sort_keys=True))
    if not result['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
