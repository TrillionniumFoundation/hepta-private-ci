"""Exact source/aggregate replay and real-arithmetic domain bounds; zero NN."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from math import isqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
BINDINGS_SHA = 'ae5a5cd5cb345d9372db042d1ecbdfe3337c1722617b63ce245b533c0e1ef772'
BOUNDS_SHA = 'f7259a3472d036518a7815ff5085b825cad9346121c7ae00445c6e558ffb5b67'
ROWS_SHA = 'd2beb6d2ddb1962852c03d98478bce9321a4dc82fbdc6715e4ca39f10ab2e648'
PREFIX = b'#if !defined(TORCH_STABLE_ONLY) && !defined(TORCH_TARGET_VERSION)\n'
SUFFIX = (b'\n#else\n#error "This file should not be included when either TORCH_STABLE_ONLY '
          b'or TORCH_TARGET_VERSION is defined."\n#endif  // !defined(TORCH_STABLE_ONLY) '
          b'&& !defined(TORCH_TARGET_VERSION)\n')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked(path, expected):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, 'Input identity differs: ' + str(path))
    return raw


def packed(value):
    return {'exact': str(value), 'decimal_display_only': float(value)}


def sqrt_upper(value, scale=10**9):
    integer = isqrt((value.numerator * scale**2) // value.denominator)
    if F(integer**2, scale**2) < value:
        integer += 1
    require(F((integer - 1)**2, scale**2) < value <= F(integer**2, scale**2),
            'Directed rational square-root enclosure failed')
    return F(integer, scale)


def ceil_fraction(value):
    return -(-value.numerator // value.denominator)


def logarithm_two_bounds(terms=20):
    # log(2) = 2 atanh(1/3); positive tail is bounded by a geometric series.
    x = F(1, 3)
    lower = 2 * sum((x**(2*j + 1) / (2*j + 1) for j in range(terms)), F(0))
    tail = 2 * x**(2*terms + 1) / ((2*terms + 1) * (1 - x*x))
    require(F(69, 100) < lower < lower + tail < F(7, 10), 'log2 enclosure changed')
    return lower, lower + tail


def verify_sources():
    bindings = json.loads(checked(HERE / 'SOURCE_BINDINGS.json', BINDINGS_SHA))
    for relative, row in bindings['sources'].items():
        require(row['path'] == relative, 'Source path changed')
        raw = checked(HERE / relative, row['sha256'])
        require(len(raw) == row['bytes'], 'Source length changed')
    pairs = []
    for name in ('CPUGeneratorImpl.h', 'DistributionTemplates.h', 'DistributionsHelper.h',
                 'MT19937RNGEngine.h', 'TransformationHelper.h'):
        require((HERE / 'installed' / name).read_bytes()
                == PREFIX + (HERE / 'upstream' / name).read_bytes() + SUFFIX,
                'Installed header differs beyond the exact stable-API wrapper')
        pairs.append(name)
    for row in bindings['original_hepta_sources'].values():
        require(len(checked(Path(row['path']), row['sha256'])) == row['bytes'], 'Hepta source size differs')
    return {'exact_torch_commit': bindings['exact_torch_commit'],
            'official_upstream_files_checked': 8, 'installed_header_pairs_exact': pairs,
            'stable_api_wrapper_bytes': len(PREFIX + SUFFIX), 'original_hepta_files_checked': 8,
            'compiled_binary_to_source_equivalence_formally_proved': False}


def derive_model(name, aggregate, row_result, log2_low, log2_high, zmax):
    fields = aggregate['generator_fields']

    def field(parameter, kind='maximum_absolute'):
        return F(fields[parameter][kind]['rational'])

    def core(parameter, kind='maximum_absolute'):
        return field('core.layers.0.' + parameter, kind)

    def affine(prefix, maximum_input):
        weight = F(fields[prefix + '.weight']['maximum_row_L1_upper_exact'])
        bias = field(prefix + '.bias') if prefix + '.bias' in fields else F(0)
        return weight * maximum_input + bias

    def softplus_upper(parameter):
        return log2_high + max(F(0), core(parameter, 'maximum'))

    def softplus_lower(parameter):
        return max(F(0), log2_low + core(parameter, 'minimum') / 2)

    require(aggregate['generator_sha256'] == row_result['generator_sha256'], 'Generator identity differs')
    require(aggregate['config']['width'] == 32 and aggregate['config']['depth'] == 1
            and aggregate['config']['mode'] == 'dual' and aggregate['config']['boundary'] == 'direct',
            'Bounds are only for the frozen models')
    # The literal Python 1e-4 is represented by this exact binary64 rational.
    epsilon = F.from_float(1e-4)
    recovery = softplus_upper('raw_recovery')
    regeneration = softplus_upper('raw_regeneration')
    diffusion_low = softplus_lower('raw_diffusion') + epsilon
    diffusion_high = softplus_upper('raw_diffusion') + epsilon
    boundary_low = softplus_lower('raw_boundary') + epsilon
    boundary_high = softplus_upper('raw_boundary') + epsilon
    require(core('raw_adaptation', 'maximum') < -2 * log2_high,
            'The proved softplus(adaptation) < 1/4 condition fails')
    adaptation = F(1, 4)
    require(0 < recovery < 2 and diffusion_low > 0 and boundary_low > 0, 'Coarse positive domain fails')
    c_low, c_high = core('drift_bias', 'minimum'), core('drift_bias', 'maximum')
    noise = diffusion_high * sqrt_upper(F(1, 2)) * zmax
    lower = upper = A = F(0)
    steps = []
    for t in range(3):
        k = 1 - recovery / 2
        products = (lower, upper, k * lower, k * upper)
        endpoint_low = min(products) + (c_low - 1 - A) / 2 - noise
        endpoint_high = max(products) + (c_high + 1 + (regeneration if t else 0)) / 2 + noise
        drift_low = c_low - 1 - recovery * max(0, upper) - A
        drift_high = c_high + 1 + recovery * max(0, -lower) + (regeneration if t else 0)
        lower, upper = min(F(0), endpoint_low), max(F(0), min(endpoint_high, boundary_high))
        A += adaptation
        steps.append({'completed_shared_steps': t + 1, 'voltage_lower': packed(lower),
                      'voltage_upper_relaxed': packed(upper), 'adaptation_upper': packed(A),
                      'drift_lower_before_step': packed(drift_low),
                      'drift_upper_before_step': packed(drift_high),
                      'unreset_endpoint_lower': packed(endpoint_low),
                      'unreset_endpoint_upper': packed(endpoint_high),
                      'strict_coordinate_voltage_below_own_boundary': 'conditional on the exact bridge branch'})
    # For mathematical LayerNorm with width W, mean-zero variance yields sqrt(W-1).
    norm = core('norm.weight') * sqrt_upper(F(31)) + core('norm.bias')
    inputs = {'image_encoder.0': F(1), 'audio_encoder.0': F(1), 'video_encoder.0': F(1),
              'encoder_fusion.0': max(F(1), field('token_encoder.weight')), 'initial_slots': F(1),
              'core.layers.0.drift_input': norm, 'core.layers.0.channel_gates': max(norm, F(1)),
              'core.layers.0.content_input': norm, 'core.layers.0.content_state': F(1),
              'core.layers.0.output': F(1), 'emissions.text': F(7, 4)}
    inputs.update({'adapters.' + modality + '.0': F(3, 2) for modality in ('image', 'audio', 'video', 'text')})
    inputs.update({'emissions.' + modality + '.0': F(7, 4) for modality in ('image', 'audio', 'video')})
    affine_bounds = {prefix: packed(affine(prefix, magnitude)) for prefix, magnitude in inputs.items()}
    signals = [affine('transition_input', 1 + F(t, 4)) + field('action_embedding.weight')
               + field('feedback_projection.bias') for t in range(3)]
    text_bound = affine('emissions.text', F(7, 4))
    text_power = ceil_fraction(2 * text_bound / log2_low) + 6
    require(text_bound < 10**6 and text_power < 1022, 'Coarse text probability bound fails')
    decoder = {}
    for layer, record in row_result['decoder_bounds'].items():
        bound = F(record['maximum_row_L1_plus_own_bias_exact'])
        require(bound < 8 and record['bound_strictly_below_32'], 'Recorded media domain bound changed')
        decoder[layer] = {'real_mean_bound': packed(bound), 'margin_to_32': packed(32 - bound),
                          'real_noisy_latent_bound': packed(bound + F.from_float(.035) * zmax),
                          'float_guard_sufficient_condition': 'finite |tanh hidden|<=1 and absolute final-dot error<=1',
                          'guard_under_that_condition': bound + 1 < 32}
    return {'model': name, 'generator_sha256': aggregate['generator_sha256'],
            'real_arithmetic_only': True, 'binary64_error_included': False,
            'parameter_ranges': {'recovery_upper': packed(recovery), 'regeneration_upper': packed(regeneration),
                'adaptation_jump_upper': packed(adaptation), 'diffusion_lower': packed(diffusion_low),
                'diffusion_upper': packed(diffusion_high), 'boundary_lower': packed(boundary_low),
                'boundary_upper': packed(boundary_high)}, 'three_step_state_enclosures': steps,
            'LayerNorm_real_affine_maxabs': packed(norm), 'other_real_affine_maxabs': affine_bounds,
            'real_transition_signal_maxabs': [packed(v) for v in signals],
            'text_logit_real_maxabs': packed(text_bound),
            'text_each_probability_real_lower': packed(F(1, 2**text_power)),
            'text_probability_power_of_two': text_power, 'media_decoders': decoder,
            'strict_CDF_transport_guards_proved': False}


def run():
    sources = verify_sources()
    bounds = json.loads(checked(HERE.parent / 'readonly-model-bounds/RESULT.json', BOUNDS_SHA))
    rows = json.loads(checked(HERE.parent / 'readonly-model-bounds/exact-row-l1-execution/RESULT.json', ROWS_SHA))
    require(bounds['backend']['torch_git_version'] == sources['exact_torch_commit'], 'Actual Torch commit differs')
    installed_bound_pairs = 0
    for artifact in bounds['backend']['installed_artifacts']:
        local = HERE / 'installed' / Path(artifact['path']).name
        if local.is_file():
            require(len(checked(local, artifact['sha256'])) == artifact['bytes'], 'Installed readbacks disagree')
            installed_bound_pairs += 1
    require(installed_bound_pairs == 3, 'Original installed header coverage differs')
    for record in (bounds, rows):
        require(record['global_cpu_rng_unchanged'] and record['model_forward_calls'] == 0
                and record['autograd_calls'] == 0 and not record['alpha_reserved'], 'Readback scope changed')
    low, high = logarithm_two_bounds()
    gaussian = sqrt_upper(106 * high)
    require(gaussian < F(8572, 1000), 'Rational Gaussian bound differs')
    models = {name: derive_model(name, value, rows['models'][name], low, high, gaussian)
              for name, value in bounds['models'].items()}
    # Exact representability of uniform extreme words, no PRNG execution.
    word_checks = (0, 1, 2**52 - 1, 2**52, 2**53 - 2, 2**53 - 1)
    for word in word_checks:
        uniform = F(word, 2**53)
        require(F.from_float(float(uniform)) == uniform and F.from_float(1 - float(uniform)) == 1 - uniform,
                'IEEE dyadic endpoint check failed')
    # A counterexample to sufficiency of these BOXES, not a reachable seed/path.
    require(32 > 46 * high and 603 > 800 * high
            and F(1, 2**49) + F(1, 2**800) < F(1, 10**12), 'Guard-box tail comparison failed')
    for model in models.values():
        prior = model['three_step_state_enclosures'][1]
        parameters = model['parameter_ranges']
        require(F(prior['voltage_lower']['exact']) < -10 < F(prior['voltage_upper_relaxed']['exact'])
                and F(parameters['boundary_lower']['exact']) < 1 < F(parameters['boundary_upper']['exact'])
                and F(parameters['diffusion_lower']['exact']) < F(7, 10) < F(parameters['diffusion_upper']['exact']),
                'Illustrative relaxed-box point is outside a derived marginal box')
        third = model['three_step_state_enclosures'][2]
        require(F(third['drift_lower_before_step']['exact']) < 1 < F(third['drift_upper_before_step']['exact'])
                and gaussian > 8, 'Illustrative drift or noise is outside its relaxed box')
    return {'schema': 'hepta.fixed-model-reachability.partial-exact-bound.f5db.v1',
            'derivation_script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'proof_sha256': hashlib.sha256((HERE / 'PROOF.zh-CN.md').read_bytes()).hexdigest(),
            'source_bindings_sha256': BINDINGS_SHA, 'aggregate_readback_sha256': BOUNDS_SHA,
            'exact_row_readback_sha256': ROWS_SHA, 'source_verification': sources,
            'original_backend_and_new_header_readbacks_matching': installed_bound_pairs,
            'log2_lower': packed(low), 'log2_upper': packed(high),
            'real_Gaussian_absolute_upper': packed(gaussian), 'uniform_gap_from_one': str(F(1, 2**53)),
            'dyadic_endpoint_checks': len(word_checks),
            'normal_core_elements_per_three_step_path': 96, 'bridge_uniform_elements_per_path': 96,
            'normal_media_elements_per_delivery': 4864, 'fixed_normal_calls_use_multiple_of_16_contiguous_double': True,
            'same_low32_seed_gives_same_MT_engine_word_sequence_given_fresh_cache': True,
            'relaxed_box_is_insufficient_for_direct_survivor_guard': {
                'x': '-10', 'b': '1', 'mu': '1', 'sigma': '7/10', 'dt': '1/2',
                'gaussian_box_point': '8', 'bridge_uniform': '1/2',
                'conditional_CDF_tail_upper': str(F(1, 2**49) + F(1, 2**800)),
                'below_original_1e_minus12_margin': True,
                'actual_parameter_coordinate_or_reachable_PRNG_word_sequence': False,
                'actual_fixed_model_failure_claimed': False},
            'models': models, 'new_NN_calls': 0, 'new_alpha': 0,
            'machine_normal_bound_proved': False, 'old_law_totality_proved': False,
            'actual_fixed_model_rejection_found': False,
            'remaining_conditions': ['compiled binary implements the reviewed source branches',
                'native math/dense/LayerNorm finite-step and binary64 error contracts',
                'all reachable v5 strict mass, direct survivor, score and near-barrier guards',
                'softmax/multinomial operational completion including CPU exponential-zero handling',
                'codec/IO/target measurement completion; these are not numerical absorbing outputs']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = run()
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with args.output.open('xb') as stream:
        stream.write(raw)
    print(json.dumps({'status': 'partial_exact_bounds_replayed', 'sha256': hashlib.sha256(raw).hexdigest(),
                      'bytes': len(raw), 'new_NN_calls': 0, 'old_law_totality_proved': False}))
