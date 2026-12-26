"""Finite source/contract/algebra qualification; no torch/model/network execution."""
from pathlib import Path
import ast
import hashlib
import importlib.util
import json
import sys
import time

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / 'qualification_v1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def enc(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + '\n').encode()


def assignments(source):
    tree = ast.parse(source)
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ('CONFIG', 'SOURCES'):
                    found[target.id] = ast.literal_eval(node.value)
    return tree, found


def method(source, class_name, method_name):
    tree = ast.parse(source)
    cls = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == class_name)
    node = next(x for x in cls.body if isinstance(x, ast.FunctionDef) and x.name == method_name)
    return '\n'.join(source.splitlines()[node.lineno-1:node.end_lineno]) + '\n'


def main():
    OUTPUT.mkdir(exist_ok=False)
    start_wall, start_cpu = time.monotonic(), time.process_time()
    checks = []
    config = json.loads((ROOT / 'CONFIG_FROZEN.json').read_bytes())
    protocol = json.loads((ROOT / 'PROTOCOL_FROZEN.json').read_bytes())
    source_pins = {}
    cloud = (ROOT / 'CLOUD_PROGRAM.py').read_text()
    cloud_tree, embedded = assignments(cloud)
    assert embedded['CONFIG'] == config and config['protocol'] == protocol
    assert set(embedded['SOURCES']) == set(config['worker_sources'])
    for name, source in embedded['SOURCES'].items():
        raw = (ROOT / 'source' / name).read_bytes()
        assert source.encode() == raw
        compile(raw, str(ROOT / 'source' / name), 'exec')
        source_pins[name] = {'bytes': len(raw), 'sha256': sha(raw)}
        assert source_pins[name] == config['worker_sources'][name]
    checks.append({'name': 'complete_embedded_source_config_and_parse_identity', 'passed': True})

    v2_path = ROOT.parent / 'wsp_public_ml_v72/icl_v2_preparation/CLOUD_PROGRAM.py'
    v2_tree, _ = assignments(v2_path.read_text())
    def supervisor_nodes(tree):
        return [node for node in tree.body if not (isinstance(node, ast.Assign) and
            any(isinstance(target, ast.Name) and target.id in ('CONFIG', 'SOURCES') for target in node.targets))]
    assert ast.dump(ast.Module(body=supervisor_nodes(v2_tree), type_ignores=[])) == \
           ast.dump(ast.Module(body=supervisor_nodes(cloud_tree), type_ignores=[]))
    checks.append({'name': 'V2_outer_supervisor_and_collection_AST_unchanged', 'passed': True})

    original = (ROOT.parent / 'wsp_public_ml_v72/icl_v2_preparation/actual_v2/review_sources/source/icl_replay_worker.py').read_text()
    expected = method(original, 'Replay', 'evaluate')
    expected = expected.replace('        self.limits.check()\n',
        '        require(split_name == "test" and demos is None and template in FORMATS, "frozen_zero_shot_test_only")\n        self.limits.check()\n', 1)
    expected = expected.replace('self.generate_calls_started <= 54',
                                'self.generate_calls_started <= GENERATION_BATCHES')
    expected = expected.replace('ids_cpu.shape[1] <= 2048', 'ids_cpu.shape[1] <= 64')
    worker = (ROOT / 'source/icl_replay_worker.py').read_text()
    assert method(worker, 'SparseComparison', 'evaluate') == expected
    assert source_pins['public_support.py']['sha256'] == '57860db69e80d63688445cd2aced935487257523d6e4ca0cde883e43c7021318'
    checks.append({'name': 'generation_scoring_reuse_exact_except_declared_gates', 'passed': True})

    c = protocol['counts']
    assert c['generation_sequences'] == 9 * (4 * 114 + 114) == 5130
    assert c['generate_batches'] == 9 * (4 * 4 + 4) == 180
    assert c['teacher_root_forwards'] == sum(c['teacher_forward_decomposition'].values()) == 36
    assert c['target_root_forward_upper_bound'] == 180 * 8 + 3 * 24 + 36 == 1548
    assert c['input_token_slots_upper_bound'] == 5130 * (64 + 7) + 72 * 512 + 36 * 16 * 64 == 437958
    assert c['root_forward_sequence_rows_upper_bound'] == 5130 * 8 + 72 + 36 * 16 == 41688
    assert c['attention_mask_slots_upper_bound'] == 5130 * (8 * 64 + 28) + 36 * 16 * 64 == 2807064
    assert c['successful_full_parameter_hash_passes'] == 1 + 9 * 2 + 1 == 20
    assert c['successful_training_state_bytes'] == 32 * 6 * 3 * 896 * 4 < 4 * 1024**2
    assert c['successful_edit_slice_bytes'] == 20 * 3 * 896 * 4 < 4 * 1024**2
    assert 20 * protocol['bounds']['full_manifest_jsonl_max_line_bytes'] < 4 * 1024**2
    assert len(config['artifacts']) == len(set(config['artifacts'])) == 32
    assert len(cloud.encode()) <= protocol['bounds']['source_bytes_max'] == 262144
    assert protocol['bounds']['provider_cloud_wall_seconds'] == 600
    assert [protocol['bounds'][key] for key in ('worker_new_work_wall', 'worker_restoration_wall_limit',
        'outer_worker_deadline', 'outer_interrupt_grace')] == [530, 580, 585, 5]
    checks.append({'name': 'independent_schedule_budget_and_artifact_arithmetic', 'passed': True})

    # Importing only defines classes. Torch is absent and neither load nor main is
    # called. Exercise the production saved-output finite-difference code against
    # all 256 Boolean set functions, using an independent in-place Mobius oracle.
    assert importlib.util.find_spec('torch') is None, 'qualification scope expects no local torch'
    sys.path.insert(0, str(ROOT / 'source'))
    import icl_replay_worker as implementation
    tested = set()
    for start in (0, 114, 228):
        fixture = implementation.SparseComparison.__new__(implementation.SparseComparison)
        fixture.metrics = {}
        fixture.run_record = {key: 0 for key in ('editor_model', 'passes_budget', 'passes_used',
                                                'turns', 'seconds', 'usage', 'cost_estimate_usd')}
        fixture.all_generations = {}
        for arm in implementation.ARMS:
            mask = int(arm[-3:], 2) if arm.startswith('subset_') else 7
            fixture.all_generations[arm] = {}
            for template in implementation.FORMATS:
                fixture.all_generations[arm][template] = [
                    {'input': f'synthetic-{(start + i) % 256}', 'answers': ['synthetic-answer'],
                     'correct': bool(((start + i) % 256 >> mask) & 1),
                     'normalized': str(((start + i) % 256 >> mask) & 1)} for i in range(114)]
        fixture.build_comparisons()
        for i in range(114):
            code = (start + i) % 256
            tested.add(code)
            truth = [(code >> mask) & 1 for mask in range(8)]
            oracle = truth.copy()
            for bit in (1, 2, 4):
                for mask in range(8):
                    if mask & bit:
                        oracle[mask] -= oracle[mask ^ bit]
            for template in implementation.FORMATS:
                observed = fixture.metrics['eight_subset_finite_differences'][template]['differences']
                for mask in range(1, 8):
                    assert observed[f'{mask:03b}']['per_row_integer_difference'][i] == oracle[mask]
            for mask in range(8):
                assert sum(oracle[subset] for subset in range(8) if subset & mask == subset) == truth[mask]
    assert tested == set(range(256))
    checks.append({'name': 'production_finite_difference_code_against_256_Boolean_function_oracle',
                   'passed': True, 'distinct_functions': 256,
                   'scope': 'pure saved-output algebra only, no model/scorer/gradient evaluation'})
    for name, expected_pin in source_pins.items():
        raw = (ROOT / 'source' / name).read_bytes()
        assert {'bytes': len(raw), 'sha256': sha(raw)} == expected_pin
    result = {'schema': 'frozen-sparse-comparison-offline-qualification-v1',
              'passed': True, 'checks': checks, 'source_pins': source_pins,
              'cloud_sha256': sha(cloud.encode()), 'protocol_sha256': sha((ROOT / 'PROTOCOL_FROZEN.json').read_bytes()),
              'source_sha256': sha(Path(__file__).read_bytes()),
              'torch_available_locally': False,
              'torch_autograd_runtime_probe_executed_locally': False,
              'target_model_runs': 0, 'target_forward_calls': 0, 'target_backward_calls': 0,
              'network_calls': 0, 'provider_calls': 0, 'source_inputs_unchanged': True,
              'pending_before_real_quality_claim': 'normal approved real cloud execution, including separately counted CPU probe and true Qwen gradients',
              'wall_seconds': time.monotonic() - start_wall,
              'process_cpu_seconds': time.process_time() - start_cpu}
    with (OUTPUT / 'RESULT.json').open('xb') as stream:
        stream.write(enc(result))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
