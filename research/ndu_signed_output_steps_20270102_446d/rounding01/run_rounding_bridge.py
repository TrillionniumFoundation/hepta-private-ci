"""One frozen scalar output/quality execution; no model or holdout code."""
import argparse, ast, hashlib, json, os, platform, resource, signal, struct, sys, time
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UNIT = 1 << 1074
BETA = Q(3602879701896397, 1 << 55)
AH = Q(2296835809958953, 1 << 51)
LIP = 1 + 4 * BETA

def require(v, message):
    if not v: raise ValueError(message)

def sha(b): return hashlib.sha256(b).hexdigest()

def fraction(x):
    require(type(x) is dict and set(x) == {'numerator', 'denominator'}, 'fraction fields')
    a, b = int(x['numerator']), int(x['denominator'])
    require(b > 0 and max(abs(a).bit_length(), b.bit_length()) <= 65536, 'fraction bound')
    return Q(a, b)

def encode(x):
    if isinstance(x, Q): return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}
    if isinstance(x, dict): return {k: encode(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [encode(v) for v in x]
    return x

def units(word):
    e, m = (word >> 52) & 2047, word & ((1 << 52) - 1)
    require(e != 2047, 'nonfinite word')
    x = m if e == 0 else ((1 << 52) + m) << (e - 1)
    return -x if word >> 63 else x

def bits(v): return struct.unpack('<Q', struct.pack('<d', v))[0]
def exact(v): return Q(units(bits(v)), UNIT)
def word(v): return {'word_hex': format(bits(v), '016x'), 'float_hex': v.hex()}

def write_once(path, value):
    with path.open('x') as f:
        json.dump(encode(value), f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')

def execute(data, freeze, result):
    work = dict(source_words_checked=0, pcm_words_decoded=262144, pcm_padding_checked=0,
        target_words_verified=0, baseline_integer_square_terms=0, baseline_float_square_terms=0,
        baseline_float_sum_terms=0, baseline_rows=0, scaled_output_words=0, scaled_output_exact=0,
        candidate_float_residuals=0, candidate_float_squares=0, candidate_float_sum_terms=0,
        candidate_rows=0, saved_polynomial_evaluations=0, new_coordinate_dot_products=0,
        new_model_calls=0, new_tanh_calls=0, new_fits=0, new_inverse_roots=0,
        validation_test_numeric_reads=0, image_numeric_reads=0,
        model_weights_written=0, prediction_arrays_written=0)
    result['work'] = work
    lengths = list(struct.unpack('<64I', data['speech.train.valid.u32le']))
    require(all(1 <= n <= 4096 for n in lengths) and sum(lengths) == 219723, 'length mask')
    pcm = struct.unpack('<262144h', data['speech.train.s16le'])
    saved, signed = (json.loads(data[n]) for n in ('EXACT_OOF_RAYS.private.json', 'SIGNED_STEP_RESULT.json'))
    require(saved['lengths'] == lengths and signed['passed'], 'oracle/step identity')
    require(len(saved['rays']) == len(signed['rows']) == 4, 'four rays')
    require([r['alpha_power_of_two_exponent'] for r in signed['rows']] == [-10, -10, -10, -1], 'fixed steps')
    require(signed['original_source_freeze_sha256'] == freeze['original_source_freeze_sha256'], 'original freeze')
    base_mse, base_quality, base_error, target_rows = [], [], [], []
    for i, n in enumerate(lengths):
        targets, acc, integer_sum = [], 0.0, 0
        for j in range(4096):
            sample = pcm[i * 4096 + j]
            if j >= n:
                require(sample == 0, 'PCM padding'); work['pcm_padding_checked'] += 1
                continue
            target = float(sample) / 32768.0
            require(units(bits(target)) == sample << 1059, 'target conversion')
            targets.append(target); work['target_words_verified'] += 1
            delta = 0.0 - target
            squared = delta * delta
            acc = acc + squared
            integer_sum += sample * sample
            work['baseline_integer_square_terms'] += 1
            work['baseline_float_square_terms'] += 1
            work['baseline_float_sum_terms'] += 1
        mse = acc / n
        quality = -0.25 - 0.5 * mse
        C = Q(integer_sum, n * (1 << 30))
        require(all(fraction(r['mse_C'][i]) == C for r in saved['rays']), 'target/C binding')
        require(-4 <= exact(quality) <= 0, 'baseline box')
        base_mse.append(mse); base_quality.append(quality)
        base_error.append(abs(exact(quality) - (-Q(1, 4) - C / 2)))
        target_rows.append(targets); work['baseline_rows'] += 1
    base_acc = 0.0
    for x in base_mse: base_acc = base_acc + x
    base_mean = base_acc / 64.0
    rows = []
    result['rows'] = rows
    result['baseline_quality_words'] = [word(x) for x in base_quality]
    result['baseline_quality_error_exact'] = base_error
    for k, step in enumerate(signed['rows']):
        require(step['index'] == saved['rays'][k]['index'] == k, 'ray order')
        aq = fraction(step['alpha'])
        exponent = -step['alpha_power_of_two_exponent']
        require(aq == Q(1, 1 << exponent), 'dyadic step')
        alpha = 1.0 / (1 << exponent)
        require(exact(alpha) == aq, 'actual dyadic scalar')
        raw = data[f'OOF.{k}.npy']
        require(raw[:8] == b'\x93NUMPY\x01\x00', 'NPY version')
        offset = 10 + struct.unpack_from('<H', raw, 8)[0]
        require(offset == 128 and len(raw) - offset == 64 * 4096 * 8, 'NPY bounded size')
        header = ast.literal_eval(raw[10:offset].decode('ascii').strip())
        require(header == {'descr': '<f8', 'fortran_order': False, 'shape': (64, 4096)}, 'NPY fields')
        for (w,) in struct.iter_unpack('<Q', memoryview(raw)[offset:]):
            require((w & ((1 << 63) - 1)) <= 0x3ff0000000000000, 'OOF word bound')
            work['source_words_checked'] += 1
        native_rows, errors, mses = [], [], []
        digest, scale_exact = hashlib.sha256(), 0
        for i, n in enumerate(lengths):
            acc = 0.0
            for j, target in enumerate(target_rows[i]):
                at = offset + (i * 4096 + j) * 8
                value = struct.unpack_from('<d', raw, at)[0]
                source_word = struct.unpack_from('<Q', raw, at)[0]
                predicted = -alpha * value
                pw = bits(predicted)
                if units(pw) * (1 << exponent) == -units(source_word): scale_exact += 1
                digest.update(struct.pack('<Q', pw))
                delta = predicted - target
                squared = delta * delta
                acc = acc + squared
                work['scaled_output_words'] += 1
                work['candidate_float_residuals'] += 1
                work['candidate_float_squares'] += 1
                work['candidate_float_sum_terms'] += 1
            mse = acc / n
            quality = -0.25 - 0.5 * mse
            oracle = saved['rays'][k]
            ideal_mse = fraction(oracle['mse_C'][i]) + 2 * aq * fraction(oracle['mse_A'][i]) + aq * aq * fraction(oracle['mse_Q'][i])
            ideal_quality = -Q(1, 4) - ideal_mse / 2
            require(-4 <= exact(quality) <= 0 and -4 <= ideal_quality <= 0, 'candidate box')
            error = abs(exact(quality) - ideal_quality)
            errors.append(error); mses.append(mse)
            native_rows.append({'row': i, 'length': n, 'mse': word(mse), 'quality': word(quality), 'quality_error_exact': error})
            work['candidate_rows'] += 1
            work['saved_polynomial_evaluations'] += 1
        work['scaled_output_exact'] += scale_exact
        mse_acc = 0.0
        for x in mses: mse_acc = mse_acc + x
        mean = mse_acc / 64.0
        observed_drop = base_mean - mean
        R = LIP * (sum(errors, Q(0)) + sum(base_error, Q(0))) / 128
        B = fraction(step['F_gain_lower'])
        lower = B - R
        drop_exact = exact(base_mean) - exact(mean)
        require(lower > 0 and drop_exact > 0 and observed_drop > 0.0, 'rounded positive margin')
        require(R <= B / 4, 'original total rounding budget')
        rows.append({'index': k, 'ridge': step['ridge_label'], 'alpha': aq,
            'valid_scaled_outputs': sum(lengths), 'exact_scaled_outputs': scale_exact,
            'valid_scaled_output_words_sha256': digest.hexdigest(), 'row_results': native_rows,
            'native_mean_mse': word(mean), 'baseline_native_mean_mse': word(base_mean),
            'native_mean_mse_word_decrease_exact': drop_exact, 'native_subtracted_mse_decrease': word(observed_drop),
            'ideal_F_gain_lower': B, 'actual_quality_word_F_error_bound': R,
            'actual_quality_word_F_gain_lower': lower, 'conditional_exact_U_gain_lower': lower / AH,
            'remaining_quality_cost_strict_upper': lower / LIP,
            'display_approximations': {'F_error_bound': format(float(R), '.17g'),
                'F_gain_lower': format(float(lower), '.17g'), 'speech_mean_MSE_decrease': format(float(drop_exact), '.17g'),
                'remaining_quality_cost_strict_upper': format(float(lower / LIP), '.17g')}})
        print(json.dumps({'completed_ray': k, 'rows': 64, 'positive_margin': True}), flush=True)
    require(work['source_words_checked'] == 1048576 and work['scaled_output_words'] == 878892
            and work['candidate_rows'] == 256 and work['baseline_rows'] == 64, 'work reconciliation')
    work.update(native_mean_reductions=5, native_mean_sum_terms=320)
    return result

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--freeze-sha256', required=True)
    args = parser.parse_args()
    frozen = (ROOT / 'FREEZE.json').read_bytes()
    require(sha(frozen) == args.freeze_sha256, 'freeze identity')
    freeze = json.loads(frozen)
    for name, pin in freeze['sources'].items():
        raw = (ROOT / name).read_bytes()
        require(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'source pin ' + name)
    out = ROOT / 'execution01'; out.mkdir(exist_ok=False)
    started, cpu_started = time.perf_counter(), time.process_time()
    write_once(out / 'STARTED.json', {'schema': 'signed-output-rounding-start.v1', 'freeze_sha256': args.freeze_sha256, 'automatic_retry': False})
    result = {'schema': 'signed-output-scalar-rounding-bridge.v1', 'passed': False,
              'freeze_sha256': args.freeze_sha256, 'automatic_retry': False}
    try:
        resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
        resource.setrlimit(resource.RLIMIT_CPU, (40, 40))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))}); os.nice(10)
        signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('wall limit')))
        signal.alarm(70)
        require(sys.version.split()[0] == freeze['python_version'], 'Python version')
        require(sha(Path(sys.executable).resolve().read_bytes()) == freeze['python_executable_sha256'], 'Python executable')
        require((sys.float_info.radix, sys.float_info.mant_dig, sys.float_info.max_exp, sys.float_info.min_exp) == (2, 53, 1024, -1021), 'binary64 format')
        require(not any(x in sys.modules for x in ('numpy', 'torch')), 'stdlib only')
        data = {}
        for name, pin in freeze['inputs'].items():
            raw = (ROOT / 'inputs' / name).read_bytes()
            require(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'input pin ' + name)
            data[name] = raw
        execute(data, freeze, result)
        for name, raw in data.items(): require((ROOT / 'inputs' / name).read_bytes() == raw, 'input changed')
        for name, pin in freeze['sources'].items(): require(sha((ROOT / name).read_bytes()) == pin['sha256'], 'source changed')
        require((ROOT / 'FREEZE.json').read_bytes() == frozen, 'freeze changed')
        result['work'].update(input_bytes_first_pass=sum(map(len, data.values())), input_bytes_second_pass=sum(map(len, data.values())))
        result.update(passed=True, error=None, input_identity_before_after_equal=True, source_identity_before_after_equal=True,
            qualification={'fixed_saved_development_data_only': True, 'actual_scalar_output_and_quality_execution': True,
                'uniform_F_bound_for_actual_quality_words': True, 'actual_F_scalar_or_H_inverse_executed': False,
                'torch_or_numpy_reduction_qualified': False, 'tensor_weight_mapping_qualified': False,
                'actual_cost_to_quality_mapping_measured': False, 'fresh_cross_source_adoption': False,
                'production_adoption_authorized': False})
    except BaseException as e:
        result['error'] = type(e).__name__ + ': ' + str(e)
        raise
    finally:
        signal.alarm(0)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result['runtime'] = {'python': sys.version, 'platform': platform.platform(),
            'elapsed_seconds': time.perf_counter() - started, 'process_cpu_seconds': time.process_time() - cpu_started,
            'max_rss_platform_units': usage.ru_maxrss, 'max_rss_units': 'KiB on Linux; platform dependent otherwise',
            'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.getpriority(os.PRIO_PROCESS, 0),
            'rlimit_as': resource.getrlimit(resource.RLIMIT_AS), 'rlimit_cpu': resource.getrlimit(resource.RLIMIT_CPU), 'cgroup_quota_claimed': False}
        write_once(out / 'RESULT.json', result)
    print(json.dumps({'passed': True, 'rays': len(result['rows']), 'work': result['work'], 'runtime': result['runtime']}))

if __name__ == '__main__': main()
