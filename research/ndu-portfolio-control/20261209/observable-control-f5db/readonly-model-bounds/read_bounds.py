"""Pinned aggregate parameter readback; no model construction or forward.

Outputs exact scalar extrema/norm upper bounds, not private tensor arrays.
These are inputs to reachability analysis, not proof of old-law totality.
"""
import argparse
import ast
from fractions import Fraction as F
import hashlib
import importlib.metadata
import io
import json
import math
from pathlib import Path
import sys

ROOT = Path('/home/qq/HeptaRuntimeTasks')
SOURCE = ROOT / 'ndu-media-cv-b388-ai395-cross-profile-v1/admitted/v5/source'
MODEL_REL = 'experiments/multimodal_output_portfolio/joint_hepta_20261029/model.py'
MODEL_SHA = 'dcc20924b31d5bae40609c67b464f0662c0e6c492ba8500e14326b09ec29555e'
IMPORT_SHA = 'da484920a2ce7dd1f3dbf0425ebc340ac3cbf9bea58918456366116a7665b018'
FROZEN_SHA = 'd8d4989fa3e181e8ee0b186b87a606278f63f4e229fa6ec60d484700a37a60de'
ANCESTOR = ROOT / 'ndu-media-cv-b388-linux-v2/admitted/ancestors/checkpoints/hepta-17-32/MODEL.pt'
ANCESTOR_SHA = '61e71dc1f4923a6a8941592a769b857bbd2396d607c19e2f006fe3af4ea4076c'
CANDIDATE = ROOT / 'ndu-rr-constrained-training-b388-ai395-v2/blocks/TRAIN/cv_fixed_risk-seed202612091801/7/FINAL.pt'
CANDIDATE_SHA = 'd32f3e0b325222770d96528685ec67d237d40e46005b900539b154bf7d0dfef1'
HEADS = ('actor.', 'critic.', 'delivery_critic.')
CORE_FIELDS = ('drift_bias', 'raw_recovery', 'raw_regeneration', 'raw_diffusion', 'raw_boundary',
               'raw_adaptation', 'raw_adaptation_decay', 'raw_content_rate', 'norm.weight', 'norm.bias')
LINEARS = ('image_encoder.0', 'audio_encoder.0', 'video_encoder.0', 'encoder_fusion.0', 'initial_slots',
           'transition_input', 'feedback_projection', 'emissions.text')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_bytes(path, expected, maximum=134217728):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= maximum,
            'Input must be a bounded regular file')
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == expected, 'Pinned input bytes differ: ' + str(path))
    return data


def file_identity(path):
    path = Path(path)
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}


def exact(value):
    value = float(value)
    require(math.isfinite(value), 'Aggregate value is nonfinite')
    return {'hex': value.hex(), 'rational': str(F.from_float(value))}


def digest_function(torch):
    source = checked_bytes(SOURCE / MODEL_REL, MODEL_SHA, 1048576)
    checked_bytes(SOURCE / MODEL_REL.replace('model.py', 'sampled_branch_worker_v3.py'), IMPORT_SHA, 1048576)
    nodes = [node for node in ast.parse(source).body
             if isinstance(node, ast.FunctionDef) and node.name == 'tensor_digest']
    require(len(nodes) == 1, 'Original tensor_digest definition is not unique')
    scope = {'torch': torch, 'hashlib': hashlib}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE / MODEL_REL), 'exec'), scope)
    return scope['tensor_digest']


def finite_state(state, torch):
    require(isinstance(state, dict) and state and all(type(name) is str for name in state),
            'Expected a nonempty original state_dict')
    for value in state.values():
        require(type(value) is torch.Tensor and value.device.type == 'cpu' and value.numel() > 0
                and value.dtype in (torch.float32, torch.float64) and not value.requires_grad
                and bool(torch.isfinite(value).all()), 'Invalid original model tensor')


def state_bounds(state, config, torch):
    require(config['width'] == 32 and config['depth'] == 1
            and config['mode'] == 'dual' and config['boundary'] == 'direct',
            'Readback is scoped to the fixed original two models')
    linear = list(LINEARS)
    linear += ['adapters.' + m + '.0' for m in ('image', 'audio', 'video', 'text')]
    linear += ['emissions.' + m + '.' + l for m in ('image', 'audio', 'video') for l in ('0', '2')]
    linear += ['core.layers.0.' + l for l in ('drift_input', 'channel_gates', 'content_input', 'content_state', 'output')]
    required = {prefix + '.weight' for prefix in linear}
    required |= {'token_encoder.weight', 'action_embedding.weight'}
    required |= {'core.layers.0.' + field for field in CORE_FIELDS}
    require(required <= set(state), 'A required generator field is absent')
    rows = {}
    for name, value in sorted(state.items()):
        if name.startswith(HEADS):
            continue
        require(value.dtype == torch.float64, 'Actual converted CPUfloat64 generator required')
        minimum, maximum, magnitude = value.min().item(), value.max().item(), value.abs().max().item()
        row = {'shape': list(value.shape), 'dtype': str(value.dtype), 'elements': value.numel(),
               'minimum': exact(minimum), 'maximum': exact(maximum), 'maximum_absolute': exact(magnitude)}
        if name.endswith('.weight') and name[:-7] in linear:
            require(value.ndim == 2, 'Declared Linear weight is not a matrix')
            row['maximum_row_L1_upper_exact'] = str(value.shape[1] * F.from_float(magnitude))
            row['row_L1_method'] = 'input_width * exact maxabs; no floating sum'
            bias = state.get(name[:-7] + '.bias')
            row['bias_exists'] = bias is not None
            if bias is not None:
                require(bias.shape == (value.shape[0],), 'Linear bias shape differs')
        rows[name] = row
    require(set(rows) == set(state) - {n for n in state if n.startswith(HEADS)}, 'Generator coverage differs')
    return rows


def installed_backend(torch):
    package = Path(torch.__file__).resolve().parent
    normalization = package / 'nn/modules/normalization.py'
    classes = [node for node in ast.parse(normalization.read_bytes()).body
               if isinstance(node, ast.ClassDef) and node.name == 'LayerNorm']
    require(len(classes) == 1, 'Installed LayerNorm class is not unique')
    init = next(node for node in classes[0].body if isinstance(node, ast.FunctionDef) and node.name == '__init__')
    names = [arg.arg for arg in init.args.args]
    defaults = dict(zip(names[-len(init.args.defaults):], init.args.defaults, strict=True))
    require('eps' in defaults and isinstance(defaults['eps'], ast.Constant), 'LayerNorm eps is not literal')
    eps = defaults['eps'].value
    require(type(eps) is float and eps > 0, 'Installed LayerNorm eps differs')
    candidates = [Path(torch._C.__file__), package / 'lib/libtorch_cpu.so', package / 'lib/libtorch_python.so',
                  normalization, package / 'include/ATen/core/DistributionsHelper.h',
                  package / 'include/ATen/native/cpu/DistributionTemplates.h', package / 'include/ATen/CPUGeneratorImpl.h']
    record = importlib.metadata.distribution('torch').read_text('RECORD')
    return {'torch_version': str(torch.__version__), 'torch_git_version': str(torch.version.git_version),
            'python_version': sys.version, 'cpu_capability': torch.backends.cpu.get_cpu_capability(),
            'torch_build_configuration': torch.__config__.show(), 'torch_package': str(package),
            'LayerNorm_default_eps': exact(eps),
            'installed_artifacts': [file_identity(p) for p in candidates if p.is_file()],
            'package_RECORD_sha256': None if record is None else hashlib.sha256(record.encode()).hexdigest(),
            'actual_normal_algorithm_verified_from_matching_upstream_commit': False,
            'Gaussian_support_bound_proved': False, 'native_primitive_totality_proved': False}


def run(frozen_path):
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    before_rng = torch.get_rng_state().clone()
    tensor_digest = digest_function(torch)
    frozen = json.loads(checked_bytes(frozen_path, FROZEN_SHA))
    ancestor_info = frozen['endpoints']['ancestor']
    candidate_info = frozen['endpoints']['cv_fixed_risk-seed202612091801']
    receipt = ancestor_info['import_receipt']
    require(ancestor_info['model_sha256'] == 'c6bdc0649541a2062f41470b7dc2501015db09d9390ebd3faf223fd96fd88966'
            and candidate_info['model_sha256'] == 'c4b12b98227a5d59804e392fec378bfef3102b794a189bf4b099b24855b56e32',
            'Already fixed model pair changed')
    reports = {}
    for name, path, file_sha in (('ancestor', ANCESTOR, ANCESTOR_SHA), ('candidate1801', CANDIDATE, CANDIDATE_SHA)):
        raw = checked_bytes(path, file_sha)
        payload = torch.load(io.BytesIO(raw), map_location='cpu', weights_only=True)
        state = payload['model']
        finite_state(state, torch)
        loaded_identity = tensor_digest(state)
        if name == 'ancestor':
            require(loaded_identity == receipt['entry']['model_sha256'], 'Original ancestor full state differs')
            require(payload['config'] == receipt['original_config'], 'Ancestor configuration differs')
            original = {k:v for k,v in state.items() if not k.startswith(HEADS)}
            require(set(original) == set(receipt['transferred_names'])
                    and tensor_digest(original) == receipt['original_generator_sha256'], 'Original transferred fields differ')
            generator = {k:v.to(dtype=torch.float64) for k,v in original.items()}
            require(tensor_digest(generator) == receipt['converted_generator_sha256'], 'Original float64 conversion differs')
            scope = 'Converted generator fields only; unused newly initialized controller heads are NOT reconstructed'
        else:
            require(loaded_identity == candidate_info['model_sha256'] and file_sha == candidate_info['checkpoint_sha256']
                    and payload['completed_updates'] == 120
                    and payload['run']['run_id'] == 'cv_fixed_risk-seed202612091801', 'Fixed candidate differs')
            generator = {k:v for k,v in state.items() if not k.startswith(HEADS)}
            scope = 'Complete candidate model checked; statistics cover all executed generator fields'
        rows = state_bounds(generator, receipt['sampled_config'], torch)
        require(tensor_digest(state) == loaded_identity, 'Read-only aggregation mutated original state')
        reports[name] = {'checkpoint_file_sha256': file_sha, 'checkpoint_bytes': len(raw),
                         'loaded_full_model_sha256': loaded_identity, 'generator_sha256': tensor_digest(generator),
                         'identity_scope': scope, 'config': receipt['sampled_config'], 'generator_fields': rows,
                         'all_loaded_model_tensors_finite': True,
                         'optimizer_object_instantiated_or_restored': False,
                         'checkpoint_optimizer_tensor_payload_loaded_but_not_inspected': 'optimizer' in payload}
        del payload, state, generator, raw
    backend = installed_backend(torch)
    require(torch.equal(before_rng, torch.get_rng_state()), 'Statistics changed CPU global RNG')
    return {'schema': 'hepta.fixed-two-models.aggregate-bounds.readback.f5db.v1',
            'status': 'complete_readonly_parameter_bounds', 'frozen_endpoints_sha256': FROZEN_SHA,
            'original_model_source_sha256': MODEL_SHA, 'original_import_source_sha256': IMPORT_SHA,
            'models': reports, 'backend': backend, 'global_cpu_rng_unchanged': True,
            'model_instances_constructed': 0, 'model_forward_calls': 0, 'autograd_calls': 0,
            'optimizer_updates': 0, 'scientific_random_draws': 0, 'alpha_reserved': False,
            'private_tensor_arrays_exported': False, 'old_law_reachable_domain_or_totality_proved': False}


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser()
    parser.add_argument('--frozen', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), 'Use one new independent readback directory')
    result = run(args.frozen)
    args.output.mkdir(parents=True, exist_ok=False)
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with (args.output / 'RESULT.json').open('xb') as stream:
        stream.write(raw)
    print(json.dumps({'status': result['status'], 'result_sha256': hashlib.sha256(raw).hexdigest(),
                      'result_bytes': len(raw), 'new_forward_calls': 0}))
