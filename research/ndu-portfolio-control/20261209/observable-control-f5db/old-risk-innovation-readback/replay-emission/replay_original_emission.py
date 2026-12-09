"""Deterministic replay of exactly 960 retained designated emission records.

No neural model, checkpoint, new seed, new independent sample or model score.
The original primitive is AST-extracted without editing its body. Its complete
owned RNG state is restored before all three media draws and both text draws.
"""
from pathlib import Path
import argparse
import ast
import gzip
import hashlib
import io
import json
import math
import platform
import time
import traceback

TASKS = Path('/home/qq/HeptaRuntimeTasks')
STUDY = TASKS / 'ndu-rr-constrained-training-b388-ai395-v2'
SOURCE = TASKS / 'ndu-media-cv-b388-ai395-cross-profile-v1/admitted/v5/source'
PREFIX = 'experiments/multimodal_output_portfolio/joint_hepta_20261029/'
PARENT_SHA = 'a48728f2f56c1599d4b5f312a7cc62d1809a296a7d39e1fd96bd3bf50093799e'
MODELS = ('ancestor', 'cv_fixed_risk-seed202612091801')

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write(path, obj):
    with path.open('x') as handle:
        json.dump(obj, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write('\n')

def main():
    need(__debug__, 'Python optimization disallowed')
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    args.output.mkdir()
    evidence = args.output / 'source-evidence'
    evidence.mkdir()
    inputs, completed, context = {}, 0, {}
    start, cpu = time.perf_counter(), time.process_time()

    def original(path, expected=None):
        need(path.is_file() and not path.is_symlink(), 'Original input missing or aliased')
        raw = path.read_bytes()
        need(expected is None or sha(raw) == expected, 'Original input changed: ' + str(path))
        inputs[str(path)] = {'bytes': len(raw), 'sha256': sha(raw)}
        return raw

    manifest_raw = original(SOURCE / 'NUMERICAL_SOURCE_MANIFEST.json', PARENT_SHA)
    manifest = json.loads(manifest_raw)['files']
    (evidence / 'NUMERICAL_SOURCE_MANIFEST.json').write_bytes(manifest_raw)
    source_bytes = {}
    for name in ('model.py', 'kernel_control_variate_v4.py', 'observable_codec_v3.py'):
        raw = original(SOURCE / (PREFIX + name), manifest[PREFIX + name])
        source_bytes[name] = raw
        (evidence / name).write_bytes(raw)

    import numpy as np
    import torch
    torch.set_num_threads(1)
    need(platform.python_version() == '3.14.4' and torch.__version__ == '2.13.0+rocm10.0.0'
         and np.__version__ == '2.5.2' and torch.is_grad_enabled(), 'Original numerical runtime changed')
    global_rng_before = torch.get_rng_state().clone()

    def literal(filename, key):
        nodes = [node for node in ast.parse(source_bytes[filename]).body
                 if isinstance(node, ast.Assign) and len(node.targets) == 1
                 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == key]
        need(len(nodes) == 1, 'Original constant declaration changed')
        return ast.literal_eval(nodes[0].value)

    def functions(filename, names, namespace):
        nodes = [node for node in ast.parse(source_bytes[filename]).body
                 if isinstance(node, ast.FunctionDef) and node.name in names]
        need({node.name for node in nodes} == set(names), 'Original function population changed')
        exec(compile(ast.Module(body=nodes, type_ignores=[]), filename, 'exec'), namespace)

    codec = {'np': np, 'SHAPES': literal('observable_codec_v3.py', 'SHAPES')}
    functions('observable_codec_v3.py', ['validate_observation', 'quantize_sample'], codec)
    namespace = {'torch': torch, 'math': math,
        'SHAPES': literal('model.py', 'SHAPES'), 'CLASSES': literal('model.py', 'CLASSES'),
        'EMISSION_SIGMA': literal('model.py', 'EMISSION_SIGMA'), 'quantize_sample': codec['quantize_sample']}
    need(list(namespace['SHAPES']) == ['image', 'audio', 'video'] and namespace['CLASSES'] == (63, 17)
         and namespace['EMISSION_SIGMA'] == .035, 'Original draw order/constants changed')
    functions('kernel_control_variate_v4.py', ['registered_emission_particle'], namespace)
    primitive = namespace['registered_emission_particle']

    def checked(root, inventory, name):
        row = inventory['files'][name]
        data = original(root / name, row['sha256'])
        need(len(data) == row['bytes'], 'Original input size changed')
        return data

    def packet(root, inventory, name):
        need(name.endswith(('/RAW_DECODER.pt', '/RAW_EMISSION.pt')) and 'case-' in name,
             'Checkpoint loading is forbidden')
        return torch.load(io.BytesIO(checked(root, inventory, name)), weights_only=True, map_location='cpu')

    def tensor_bits(value):
        need(torch.is_tensor(value) and value.device.type == 'cpu', 'Expected original CPU tensor')
        raw = value.detach().contiguous().numpy().tobytes()
        return {'shape': list(value.shape), 'dtype': str(value.dtype), 'bytes': len(raw), 'sha256': sha(raw)}

    def compare(left, right, name, comparisons):
        a, b = tensor_bits(left), tensor_bits(right)
        need(a == b, 'Original deterministic primitive replay differs: ' + name)
        comparisons[name] = a

    try:
        with gzip.open(args.output / 'REPLAY_ROWS.jsonl.gz', 'xt') as rows:
            for endpoint in MODELS:
                for shard in (0, 1):
                    root = STUDY / 'blocks' / 'CONFIRMATION' / endpoint / str(shard)
                    inventory = json.loads(original(root / 'ALL_FILES.json'))
                    result = json.loads(checked(root, inventory, 'RESULTS.json'))
                    need(result['status'] == 'complete_registered_NDU_CONFIRMATION_block'
                         and len(result['cases']) == 60 and result['actual_autograd_calls'] == 0,
                         'Original complete confirmation population differs')
                    for case in result['cases']:
                        for index in range(4):
                            prefix = f"case-{case['index']:03d}/tree-{index:02d}/child-00/child-00/child-00"
                            context = {'endpoint': endpoint, 'shard': shard, 'case_index': case['index'], 'root_index': index}
                            delivery = json.loads(checked(root, inventory, prefix + '/DELIVERY.json'))
                            need(delivery['address'] == [0, 0, 0], 'Designated original path changed')
                            raw = packet(root, inventory, prefix + '/RAW_DECODER.pt')
                            saved = packet(root, inventory, prefix + '/RAW_EMISSION.pt')
                            need(saved['seed'] == delivery['emission_seed'], 'Saved owned RNG identity changed')
                            for value in [raw[name] for name in ('image', 'audio', 'video')] + list(raw['text']):
                                need(value.dtype == torch.float64 and bool(torch.isfinite(value).all()), 'Nonfinite original decoder tensor')
                                # Original live decoder outputs had generator graph connectivity.
                                # No backward is requested; this does not instantiate any NN layer.
                                value.requires_grad_(True)
                            generator = torch.Generator(device='cpu')
                            generator.set_state(saved['rng_before'])
                            need(torch.equal(generator.get_state(), saved['rng_before']), 'RNG state restoration differs')
                            replay = primitive(raw, generator)
                            comparisons = {}
                            for modality in ('image', 'audio', 'video'):
                                compare(replay['raw_latents'][modality], saved['raw_latents'][modality], 'raw_latents/' + modality, comparisons)
                            for modality in ('image', 'audio', 'video', 'text'):
                                compare(replay['sampled'][modality], saved['sampled'][modality], 'sampled/' + modality, comparisons)
                            for head in range(2):
                                compare(replay['text_probabilities'][head], saved['text_probabilities'][head], 'text_probabilities/' + str(head), comparisons)
                            compare(generator.get_state(), saved['rng_after'], 'rng_after', comparisons)
                            record = {**context, 'case_id': case['case_id'],
                                'seed_identity_decimal_string': str(saved['seed']),
                                'raw_decoder_file_sha256': inventory['files'][prefix + '/RAW_DECODER.pt']['sha256'],
                                'raw_emission_file_sha256': inventory['files'][prefix + '/RAW_EMISSION.pt']['sha256'],
                                'restored_rng_before': tensor_bits(saved['rng_before']), 'exact_comparisons': comparisons}
                            rows.write(json.dumps(record, sort_keys=True, allow_nan=False) + '\n')
                            completed += 1
        need(completed == 960, 'Original designated replay population incomplete')
        need(torch.equal(global_rng_before, torch.get_rng_state()), 'Global unowned RNG changed')
        with gzip.open(args.output / 'INPUT_FILES.json.gz', 'xt') as handle:
            json.dump({'count': len(inputs), 'files': inputs}, handle, sort_keys=True)
        receipt = {'schema': 'hepta.original-owned-emission-deterministic-replay.v1', 'status': 'passed',
            'completed_original_designated_emissions': completed, 'tensor_and_rng_bit_comparisons': completed * 10,
            'original_primitive_calls_replayed': completed, 'original_normal_calls_replayed': completed * 3,
            'original_categorical_calls_replayed': completed * 2, 'normal_scalar_values_reconstructed': completed * 4864,
            'new_scientific_samples': 0, 'new_seeds': 0, 'new_model_scores': 0,
            'model_instantiations': 0, 'neural_forward_calls': 0, 'autograd_calls': 0, 'optimizer_updates': 0,
            'private_checkpoint_loads': 0, 'global_rng_unchanged': True,
            'gradient_context': 'Global enabled, original saved raw decoder tensors marked requires_grad; no autograd called',
            'replay_input': 'Complete original RAW_DECODER and complete saved RNG-before; all original media draws precede both head draws',
            'source_body_modified': False, 'function_extraction': 'Original AST FunctionDef compiled unchanged with original constant literals and quantizer functions',
            'source_sha256': {k: sha(v) for k, v in source_bytes.items()},
            'source_manifest_sha256': PARENT_SHA, 'independent_or_ideal_conditional_distribution_proved': False,
            'unresolved': 'Bit-consistent deterministic replay does not attribute the finite sampled-minus-RB discrepancy',
            'wall_seconds': time.perf_counter() - start, 'cpu_seconds': time.process_time() - cpu,
            'replay_rows_sha256': sha((args.output / 'REPLAY_ROWS.jsonl.gz').read_bytes()),
            'input_files_sha256': sha((args.output / 'INPUT_FILES.json.gz').read_bytes())}
        write(args.output / 'RESULT.json', receipt)
        print(json.dumps({'status': 'passed', 'emissions': completed, 'result_sha256': sha((args.output / 'RESULT.json').read_bytes())}, sort_keys=True))
    except BaseException as exc:
        write(args.output / 'FAILED.json', {'completed_original_emissions': completed, 'context': context,
            'class': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc(),
            'new_model_or_seed_or_scientific_sample': False})
        raise

if __name__ == '__main__':
    main()
