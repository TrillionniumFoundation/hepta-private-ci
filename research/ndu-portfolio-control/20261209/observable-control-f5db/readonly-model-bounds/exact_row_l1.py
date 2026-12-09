"""Tighten three fixed decoder row norms; no model construction or forward.

All sums use exact Fractions of the original finite IEEE tensor entries.
Only maxima are exported. This is a domain input, not a totality proof.
"""
import argparse
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path
import sys

READER_SHA = 'a4d517853fb8ef5549a1ce9c0947300b575bbda53fa40265e9810bb4b4dd2f28'
BOUNDS_SHA = 'f7259a3472d036518a7815ff5085b825cad9346121c7ae00445c6e558ffb5b67'
LAYERS = ('emissions.image.2', 'emissions.audio.2', 'emissions.video.2')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_reader(path):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == READER_SHA, 'Original aggregate reader changed')
    scope = {'__name__': 'pinned_aggregate_reader', '__file__': str(path)}
    exec(compile(raw, str(path), 'exec'), scope)
    return scope


def exact_norms(state, torch):
    result = {}
    for prefix in LAYERS:
        weight, bias = state[prefix + '.weight'], state[prefix + '.bias']
        require(weight.ndim == 2 and bias.shape == (weight.shape[0],)
                and weight.dtype == bias.dtype == torch.float64
                and weight.device.type == bias.device.type == 'cpu', 'Decoder matrix schema differs')
        maximum_l1 = maximum_bias = maximum_affine = F(0)
        for index in range(weight.shape[0]):
            row_l1 = sum((F.from_float(abs(value)) for value in weight[index].tolist()), F(0))
            bias_magnitude = F.from_float(abs(bias[index].item()))
            maximum_l1 = max(maximum_l1, row_l1)
            maximum_bias = max(maximum_bias, bias_magnitude)
            maximum_affine = max(maximum_affine, row_l1 + bias_magnitude)
        result[prefix] = {
            'weight_shape': list(weight.shape), 'bias_shape': list(bias.shape),
            'maximum_row_L1_exact': str(maximum_l1),
            'maximum_absolute_bias_exact': str(maximum_bias),
            'maximum_row_L1_plus_own_bias_exact': str(maximum_affine),
            'real_arithmetic_output_bound_if_input_maxabs_le_one': str(maximum_affine),
            'bound_strictly_below_32': maximum_affine < 32,
            'floating_matmul_error_included': False,
            'method': 'Exact per-row Fraction sum, then exact maximum; no floating reduction'}
    return result


def run(args):
    helper = load_reader(args.reader)
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    before_rng = torch.get_rng_state().clone()
    bounds = json.loads(helper['checked_bytes'](args.bounds_result, BOUNDS_SHA))
    frozen = json.loads(helper['checked_bytes'](args.frozen, helper['FROZEN_SHA']))
    digest = helper['digest_function'](torch)
    receipt = frozen['endpoints']['ancestor']['import_receipt']
    expected_candidate = frozen['endpoints']['cv_fixed_risk-seed202612091801']
    require(str(torch.__version__) == bounds['backend']['torch_version']
            and str(torch.version.git_version) == bounds['backend']['torch_git_version'],
            'Readback backend changed')
    reports = {}
    for name, path, file_sha in (
            ('ancestor', helper['ANCESTOR'], helper['ANCESTOR_SHA']),
            ('candidate1801', helper['CANDIDATE'], helper['CANDIDATE_SHA'])):
        raw = helper['checked_bytes'](path, file_sha)
        payload = torch.load(io.BytesIO(raw), map_location='cpu', weights_only=True)
        state = payload['model']
        helper['finite_state'](state, torch)
        identity = digest(state)
        require(identity == bounds['models'][name]['loaded_full_model_sha256'], 'Fixed full model differs')
        generator = {key: value for key, value in state.items() if not key.startswith(helper['HEADS'])}
        if name == 'ancestor':
            require(identity == receipt['entry']['model_sha256']
                    and payload['config'] == receipt['original_config']
                    and set(generator) == set(receipt['transferred_names'])
                    and digest(generator) == receipt['original_generator_sha256'], 'Ancestor import chain differs')
            generator = {key: value.to(dtype=torch.float64) for key, value in generator.items()}
            require(digest(generator) == receipt['converted_generator_sha256'], 'Ancestor conversion differs')
        else:
            require(identity == expected_candidate['model_sha256']
                    and file_sha == expected_candidate['checkpoint_sha256']
                    and payload['completed_updates'] == 120
                    and payload['run']['run_id'] == 'cv_fixed_risk-seed202612091801', 'Candidate identity differs')
        generator_identity = digest(generator)
        require(generator_identity == bounds['models'][name]['generator_sha256'], 'Executed generator differs')
        rows = exact_norms(generator, torch)
        require(digest(state) == identity and digest(generator) == generator_identity,
                'Aggregation changed a tensor')
        reports[name] = {
            'checkpoint_file_sha256': file_sha, 'loaded_full_model_sha256': identity,
            'generator_sha256': generator_identity, 'decoder_bounds': rows,
            'optimizer_object_instantiated_or_restored': False,
            'checkpoint_optimizer_tensor_payload_loaded_but_not_inspected': 'optimizer' in payload}
        del payload, state, generator, raw
    require(torch.equal(before_rng, torch.get_rng_state()), 'Readback changed CPU global RNG')
    return {
        'schema': 'hepta.fixed-two-models.exact-decoder-row-l1.f5db.v1',
        'status': 'complete_readonly_exact_decoder_row_bounds',
        'reader_sha256': READER_SHA, 'original_aggregate_result_sha256': BOUNDS_SHA,
        'frozen_endpoints_sha256': helper['FROZEN_SHA'],
        'torch_version': str(torch.__version__), 'torch_git_version': str(torch.version.git_version),
        'models': reports, 'global_cpu_rng_unchanged': True,
        'model_instances_constructed': 0, 'model_forward_calls': 0, 'autograd_calls': 0,
        'optimizer_updates': 0, 'scientific_random_draws': 0, 'alpha_reserved': False,
        'private_tensor_arrays_exported': False, 'old_law_totality_proved': False}


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser()
    parser.add_argument('--reader', type=Path, required=True)
    parser.add_argument('--bounds-result', type=Path, required=True)
    parser.add_argument('--frozen', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    arguments = parser.parse_args()
    require(not arguments.output.exists(), 'Use a new independent output directory')
    result = run(arguments)
    arguments.output.mkdir(parents=True, exist_ok=False)
    raw_result = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with (arguments.output / 'RESULT.json').open('xb') as stream:
        stream.write(raw_result)
    print(json.dumps({'status': result['status'], 'result_bytes': len(raw_result),
                      'result_sha256': hashlib.sha256(raw_result).hexdigest(), 'new_forward_calls': 0}))
