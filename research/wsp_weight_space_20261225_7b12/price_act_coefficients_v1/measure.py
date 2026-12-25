"""Single exact-rational parameter accounting, not a model evaluation."""
from pathlib import Path
from fractions import Fraction
import datetime
import hashlib
import importlib.util
import json
import os
import struct
import time

HERE = Path(__file__).resolve().parent

def pairs_unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate JSON key: ' + key)
        obj[key] = value
    return obj

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def decode(raw):
    if len(raw) % 4:
        raise ValueError('unaligned F32 payload')
    values = []
    for (word,) in struct.iter_unpack('<I', raw):
        exponent = (word >> 23) & 255
        fraction = word & 0x7fffff
        if exponent == 255:
            raise ValueError('nonfinite F32 input')
        numerator = fraction if exponent == 0 else fraction + (1 << 23)
        power = -149 if exponent == 0 else exponent - 150
        if word >> 31:
            numerator = -numerator
        values.append(Fraction(numerator << power) if power >= 0 else Fraction(numerator, 1 << -power))
    return values

def number(value):
    return {'numerator': value.numerator, 'denominator': value.denominator,
            'display_approximation_only': format(float(value), '.17g')}

def write_json(path, obj):
    raw = (json.dumps(obj, indent=2) + '\n').encode()
    with path.open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())

def main():
    cpu0, wall0 = time.process_time_ns(), time.perf_counter_ns()
    spec_raw = (HERE / 'INPUTS.json').read_bytes()
    config = json.loads(spec_raw, object_pairs_hook=pairs_unique)
    frozen_raw = (HERE / 'SOURCE_FREEZE.json').read_bytes()
    frozen = json.loads(frozen_raw, object_pairs_hook=pairs_unique)
    for item in frozen['files']:
        raw = Path(item['path']).read_bytes()
        assert len(raw) == item['bytes'] and sha(raw) == item['sha256']
    intent = {'request_id': config['request_id'], 'at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'source_freeze_sha256': sha(frozen_raw), 'inputs_sha256': sha(spec_raw), 'execution_scope': 'exact parameter arithmetic only; no model or data rows'}
    write_json(HERE / 'INTENT.json', intent)
    payloads = {}
    for item in config['inputs']:
        raw = Path(item['path']).read_bytes()
        assert len(raw) == item['bytes'] and sha(raw) == item['sha256']
        payloads[item['id']] = raw
    adapter = payloads['adapter']
    header_size = struct.unpack('<Q', adapter[:8])[0]
    assert header_size == 464
    header = json.loads(adapter[8:472].decode(), object_pairs_hook=pairs_unique)
    assert header['model.act_head.2.A'] == {'dtype': 'F32', 'shape': [1, 64], 'data_offsets': [0, 256]}
    assert header['model.act_head.2.B'] == {'dtype': 'F32', 'shape': [2, 1], 'data_offsets': [256, 264]}
    factors = {}
    for item in config['factor_slices']:
        raw = adapter[item['absolute_start']:item['absolute_end']]
        assert len(raw) == item['bytes'] and sha(raw) == item['sha256']
        factors[item['id']] = decode(raw)
    act0 = payloads['act0']
    columns = [decode(act0[4*(772*i+768):4*(772*i+771)]) for i in range(256)]
    base_flat = decode(payloads['act2_base'])
    base = [base_flat[:256], base_flat[256:]]
    helper_path = Path(config['helper_path'])
    module_spec = importlib.util.spec_from_file_location('price_act_exact_bound', helper_path)
    helper = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(helper)
    coefficients = helper.rankone_act_coefficients(columns, base, factors['A'], factors['B'])
    slope = Fraction(5, 4) * (coefficients[0]/4 + coefficients[1]/2 + Fraction(21, 2)*coefficients[2])
    ceiling = Fraction(5, 4) * sum(coefficients, Fraction(0))
    result = {
        'schema': 'hepta-price-act-coefficients-result-v1',
        'request_id': config['request_id'], 'completed': True,
        'source_freeze_sha256': sha(frozen_raw), 'inputs_sha256': sha(spec_raw),
        'input_bytes_read': sum(len(v) for v in payloads.values()),
        'F32_words_decoded': 1346,
        'coefficients_c0_c1_c2': [number(c) for c in coefficients],
        'small_oscillation_region': {'lower': number(Fraction(0)), 'upper': number(Fraction(2,21))},
        'small_oscillation_slope': number(slope),
        'global_real_margin_change_bound': number(ceiling),
        'CPU_seconds_before_final_record': (time.process_time_ns()-cpu0)/1e9,
        'wall_seconds_before_final_record': (time.perf_counter_ns()-wall0)/1e9,
        'new_model_forward_gradient_optimizer_DP_native_solver_world_calls': [0]*7,
        'machine_stability_established': False,
        'real_checkpoint_quality_gain_established': False,
        'scope': 'Original unmerged factor words interpreted over real arithmetic. No new row, margin measurement, candidate edit, machine error bound or inference authority.'}
    write_json(HERE / 'RESULT.json', result)
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
