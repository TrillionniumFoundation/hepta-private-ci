"""Fixed seven public WSP edits, prompt wording ablations and exact rollback."""
import ast
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

WORK = Path.cwd()
COUNTS = Counter()
RECORD = {'schema': 'hepta-icl-retained-seven-replay-v1', 'completed': False,
          'new_editor_calls': 0, 'gradient_updates': 0, 'private_Hepta_inputs': 0}
GENERATIONS = []
START_CPU, START_WALL = time.process_time(), time.monotonic()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(name, value):
    body = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    target = WORK / name
    temporary = WORK / (name + '.writing')
    temporary.write_text(body)
    os.replace(temporary, target)


def checkpoint():
    RECORD['counts'] = dict(COUNTS)
    RECORD['CPU_seconds_so_far'] = time.process_time() - START_CPU
    RECORD['wall_seconds_so_far'] = time.monotonic() - START_WALL
    dump('PARTIAL_RESULT.json', RECORD)


def start_operation(kind, label, bounds):
    RECORD['active_operation'] = {'kind': kind, 'label': label, 'bounds': bounds,
                                  'counters_before': dict(COUNTS), 'completed': False}
    checkpoint()


def finish_operation(details):
    operation = RECORD.pop('active_operation')
    operation.update(completed=True, details=details, counters_after=dict(COUNTS))
    RECORD['last_completed_operation'] = operation
    checkpoint()


def terminate(signum, frame):
    raise TimeoutError('ISOLATED_SCIENCE_SUPERVISOR_TERMINATION')


def tensor_digest(tensor):
    digest = hashlib.sha256()
    flat = tensor.detach().reshape(-1)
    for offset in range(0, flat.numel(), 1 << 20):
        digest.update(flat[offset:offset + (1 << 20)].to('cpu').contiguous().numpy().tobytes())
    return digest.hexdigest()


def model_digest(model):
    started = time.process_time()
    digest = hashlib.sha256()
    for name, tensor in model.named_parameters():
        header = json.dumps([name, list(tensor.shape), str(tensor.dtype)], separators=(',', ':')).encode()
        digest.update(len(header).to_bytes(8, 'little'))
        digest.update(header)
        digest.update(bytes.fromhex(tensor_digest(tensor)))
    COUNTS['full_parameter_digest_passes'] += 1
    RECORD.setdefault('parameter_digest_CPU_seconds', []).append(time.process_time() - started)
    return digest.hexdigest()


def extract_functions(path, names, namespace):
    tree = ast.parse(path.read_text(), filename=str(path))
    selected = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names]
    assert {node.name for node in selected} == set(names)
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(path), 'exec'), namespace)
    return {node.name: sha(ast.dump(node, include_attributes=False).encode()) for node in selected}


def main(root):
    import importlib.metadata
    import numpy as np
    import pyarrow.parquet as pq
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    protocol = json.loads((root / 'PROTOCOL.json').read_text())
    pins = json.loads((root / 'INPUT_PINS.json').read_text())
    assert sha(Path(__file__).read_bytes()) == protocol['driver_sha256']
    assert sha((root / 'INPUT_PINS.json').read_bytes()) == protocol['input_pins_sha256']
    assert torch.cuda.is_available(), 'FROZEN_GPU_CONTRACT_REQUIRES_CUDA'
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    device = 'cuda:0'
    assert 'T4' in torch.cuda.get_device_name(0), torch.cuda.get_device_name(0)
    RECORD.update(protocol_sha256=sha((root / 'PROTOCOL.json').read_bytes()),
                  input_pins_sha256=sha((root / 'INPUT_PINS.json').read_bytes()),
                  model_revision=pins['model_revision'], model_safetensors_sha256=pins['model_safetensors_sha256'],
                  environment={key: importlib.metadata.version(key) for key in
                               ['torch', 'transformers', 'tokenizers', 'numpy', 'safetensors', 'pyarrow']},
                  accelerator={'requested': 'T4', 'actual': torch.cuda.get_device_name(0),
                               'CUDA_version': torch.version.cuda, 'float32': True, 'TF32_enabled': False},
                  runs=[], ablations=[], baselines=[], mismatches=[])
    sys.path.insert(0, str(root / 'upstream'))
    from wsp import common
    from wsp.tasks import get_split
    tokenizer = AutoTokenizer.from_pretrained(str(root / 'model'), local_files_only=True)
    tokenizer.padding_side = 'left'
    start_operation('model_load', 'baseline', {'model_initializations': [0, 1], 'forward_calls': [0, 0]})
    model = AutoModelForCausalLM.from_pretrained(str(root / 'model'), torch_dtype=torch.float32,
                                                local_files_only=True).to(device).eval()
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    assert sum(p.numel() for p in model.parameters()) == 494032768
    assert len(model.model.layers) == 24 and model.config.hidden_size == 896
    assert not any(p.requires_grad for p in model.parameters())
    finish_operation({'parameters': 494032768, 'dtype': 'float32'})
    start_operation('full_parameter_digest', 'baseline', {'digest_passes': [0, 1], 'forward_calls': [0, 0]})
    RECORD['baseline_parameter_sha256'] = model_digest(model)
    finish_operation({'sha256': RECORD['baseline_parameter_sha256']})
    weights = dict(model.named_parameters())

    def before_forward(module, args, kwargs):
        assert not torch.is_grad_enabled()
        if COUNTS['forward_attempts'] >= protocol['maximum_forward_calls']:
            raise RuntimeError('DECLARED_FORWARD_LIMIT')
        COUNTS['forward_attempts'] += 1
        value = kwargs.get('input_ids', args[0] if args else None)
        if value is not None:
            COUNTS['forward_sequence_rows'] += int(value.shape[0])
            COUNTS['forward_input_token_slots'] += int(value.numel())

    def after_forward(module, args, kwargs, result):
        COUNTS['forward_completions'] += 1
        if COUNTS['forward_completions'] % 32 == 0:
            dump('FORWARD_COUNTER.json', {'counts': dict(COUNTS),
                 'active_operation': RECORD.get('active_operation'),
                 'definition': 'model forward function returns; final CUDA synchronization not implied',
                 'unpersisted_completions_upper_bound_if_hard_killed': 31})

    model.register_forward_pre_hook(before_forward, with_kwargs=True)
    model.register_forward_hook(after_forward, with_kwargs=True)
    wiki = pq.read_table(root / 'wikitext_test.parquet', columns=['text'])['text'].to_pylist()
    namespace = {'torch': torch, 'ROOT': root / 'upstream', 'model': model,
                 'tok': tokenizer, 'wiki': wiki, 'device': device}
    RECORD['unchanged_author_function_AST_sha256'] = extract_functions(
        root / 'upstream/edit_demo.py', ['load_edit', 'perplexity'], namespace)

    def perplexity(label):
        start_operation('perplexity', label, {'forward_calls': [0, 24], 'windows': 24, 'window_tokens': 512})
        value = namespace['perplexity']()
        COUNTS['perplexity_evaluations'] += 1
        finish_operation({'perplexity': value})
        return value

    RECORD['baseline_perplexity'] = perplexity('baseline')
    bases = {}
    splits = {}

    def evaluate(label, items, demos=None):
        start_operation('generation_evaluation', label, {'scored_rows': [0, len(items)],
             'forward_calls': [0, ((len(items) + 31) // 32) * common.MAX_NEW_TOKENS],
             'batch_size': 32, 'max_new_tokens': common.MAX_NEW_TOKENS})
        COUNTS['generation_evaluation_attempts'] += 1
        output = common.evaluate(model, tokenizer, items, demos)
        COUNTS['generation_evaluation_completions'] += 1
        strict = [g in {common.normalize(y) for y in answers}
                  for g, (_, answers) in zip(output['generations'], items)]
        assert len(strict) == output['n'] == len(items)
        COUNTS['generation_scored_rows'] += len(items)
        GENERATIONS.append({'label': label, 'normalized_generations': output['generations'],
                            'raw_generations': output['raw_generations'],
                            'author_correct': output['correct'], 'strict_correct': strict})
        result = {'label': label, 'n': output['n'], 'author_accuracy': output['accuracy'],
                'strict_normalized_exact_accuracy': sum(strict) / len(strict),
                'prefix_only_acceptances': sum(a and not b for a, b in zip(output['correct'], strict)),
                'generation_record_sha256': sha(json.dumps(GENERATIONS[-1], sort_keys=True, separators=(',', ':')).encode())}
        dump('GENERATIONS.json', GENERATIONS)
        finish_operation(result)
        return result

    def prepare_edit(run, mode='full'):
        edit = namespace['load_edit'](run)
        if mode == 'key_only':
            edit = {name: value for name, value in edit.items() if '.gate_proj.' in name or '.up_proj.' in name}
        elif mode == 'value_only':
            edit = {name: value for name, value in edit.items() if '.down_proj.' in name}
        assert edit, 'EMPTY_DECLARED_EDIT_COMPONENT'
        saved = {}
        for name, (indices, amounts, shape) in edit.items():
            assert name in weights and tuple(weights[name].shape) == shape
            assert indices.dtype == torch.int64 and indices.ndim == amounts.ndim == 1
            assert indices.numel() == amounts.numel() and torch.isfinite(amounts).all()
            assert indices.numel() and int(indices.min()) >= 0 and int(indices.max()) < weights[name].numel()
            assert torch.unique(indices).numel() == indices.numel()
            index = indices.to(device)
            original = weights[name].data.view(-1)[index].clone()
            saved[name] = (index, original, tensor_digest(original))
        return edit, saved

    def apply(edit):
        start_operation('parameter_apply', RECORD['active_edit']['run'],
            {'tensor_writes': [0, len(edit)], 'word_writes': [0, sum(x[0].numel() for x in edit.values())]})
        for name, (indices, values, _) in edit.items():
            COUNTS['parameter_write_tensor_attempts'] += 1
            COUNTS['parameter_write_word_attempts'] += indices.numel()
            weights[name].data.view(-1)[indices.to(device)] += values.to(device)
            COUNTS['parameter_write_tensors'] += 1
            COUNTS['parameter_write_words'] += indices.numel()
        finish_operation({'all_declared_tensors_written': True})

    def restore(saved):
        if 'active_operation' in RECORD:
            RECORD.setdefault('interrupted_operations', []).append(RECORD.pop('active_operation'))
        start_operation('parameter_restore', RECORD['active_edit']['run'],
             {'tensor_writes': [0, len(saved)], 'word_writes': [0, sum(x[0].numel() for x in saved.values())]})
        for name, (indices, original, _) in saved.items():
            weights[name].data.view(-1)[indices] = original
            COUNTS['restored_parameter_words'] += indices.numel()
        equal = all(torch.equal(weights[name].data.view(-1)[indices], original)
                    and tensor_digest(weights[name].data.view(-1)[indices]) == old_hash
                    for name, (indices, original, old_hash) in saved.items())
        assert equal, 'ROLLBACK_WORD_MISMATCH'
        COUNTS['bitwise_edit_rollbacks'] += 1
        result = {'tensors': len(saved), 'words': sum(x[0].numel() for x in saved.values()),
                  'all_edited_words_identical': True}
        finish_operation(result)
        return result

    # All seven retained labels and all wording conditions were fixed before execution.
    for run in protocol['runs']:
        stored = json.loads((root / 'upstream/results/v2' / (run + '.json')).read_text())
        key = (stored['task'], stored['seed'])
        train, development, test = get_split(*key)
        common.set_decoding_length(train + development + test, tokenizer)
        splits[key] = (train, development, test)
        if key not in bases:
            base = {'task': key[0], 'seed': key[1], 'conditions': [], 'test_rows': len(test),
                    'decoding_length': common.MAX_NEW_TOKENS}
            for wording in protocol['wordings']:
                common.set_template(wording)
                base['conditions'].append(evaluate('base/' + str(key) + '/' + wording, test))
            common.set_template('train')
            base['icl_first_author_order'] = evaluate('icl/' + str(key), test, [(x, ys[0]) for x, ys in train])
            bases[key] = base
            RECORD['baselines'].append(base)
            checkpoint()
        common.set_template('train')
        edit, saved = prepare_edit(run)
        changed = sum(indices.numel() for indices, _, _ in edit.values())
        assert changed == stored['edit_stats']['n_changed']
        item = {'run': run, 'task': key[0], 'seed': key[1], 'changed_words': changed, 'conditions': []}
        RECORD['active_edit'] = item
        try:
            apply(edit)
            for wording in protocol['wordings']:
                common.set_template(wording)
                item['conditions'].append(evaluate(run + '/' + wording, test))
            item['perplexity'] = perplexity(run)
        finally:
            item['rollback'] = restore(saved)
        common.set_template('train')
        observed = item['conditions'][0]['author_accuracy']
        comparison = {'base_accuracy': bases[key]['conditions'][0]['author_accuracy'] - stored['acc_zero_shot_base'],
                      'edited_accuracy': observed - stored['acc_zero_shot_edited'],
                      'ICL_first_order_accuracy': bases[key]['icl_first_author_order']['author_accuracy'] - stored['acc_icl_base_perms'][0],
                      'baseline_perplexity': RECORD['baseline_perplexity'] - stored['wikitext_ppl']['base'],
                      'perplexity': item['perplexity'] - stored['wikitext_ppl']['edited']}
        item['author_comparison_differences'] = comparison
        for metric, difference in comparison.items():
            tolerance = protocol['perplexity_tolerance'] if 'perplexity' in metric else protocol['accuracy_tolerance']
            if abs(difference) > tolerance:
                RECORD['mismatches'].append({'run': run, 'metric': metric, 'difference': difference, 'tolerance': tolerance})
        RECORD['runs'].append(item)
        RECORD.pop('active_edit')
        checkpoint()
        print(json.dumps({'completed_retained_runs': len(RECORD['runs']), 'run': run,
                          'author_accuracy': observed, 'perplexity': item['perplexity'],
                          'bitwise_rollback': True}), flush=True)

    antonym = protocol['runs'][0]
    train, development, test = splits[('antonym', 0)]
    common.set_decoding_length(train + development + test, tokenizer)
    for mode in protocol['antonym_component_ablations']:
        edit, saved = prepare_edit(antonym, mode)
        item = {'run': antonym, 'mode': mode, 'conditions': [],
                'changed_words': sum(indices.numel() for indices, _, _ in edit.values())}
        RECORD['active_edit'] = item
        try:
            apply(edit)
            for wording in protocol['wordings']:
                common.set_template(wording)
                item['conditions'].append(evaluate(antonym + '/' + mode + '/' + wording, test))
            item['perplexity'] = perplexity(antonym + '/' + mode)
        finally:
            item['rollback'] = restore(saved)
        RECORD['ablations'].append(item)
        RECORD.pop('active_edit')
        checkpoint()
    common.set_template('train')
    start_operation('full_parameter_digest', 'final', {'digest_passes': [0, 1], 'forward_calls': [0, 0]})
    RECORD['final_parameter_sha256'] = model_digest(model)
    assert RECORD['final_parameter_sha256'] == RECORD['baseline_parameter_sha256']
    finish_operation({'sha256': RECORD['final_parameter_sha256'], 'equals_baseline': True})
    assert len(RECORD['runs']) == 7 and len(RECORD['ablations']) == 2 and len(RECORD['baselines']) == 6
    assert COUNTS['forward_attempts'] == COUNTS['forward_completions']
    assert COUNTS['generation_evaluation_completions'] == protocol['expected_generation_evaluations']
    assert COUNTS['generation_scored_rows'] == protocol['expected_generation_rows']
    assert COUNTS['perplexity_evaluations'] == protocol['expected_perplexity_evaluations']
    assert COUNTS['bitwise_edit_rollbacks'] == 9
    RECORD.update(completed=True, full_parameter_rollback=True, source_only_edits=True,
                  peak_GPU_allocated_bytes=torch.cuda.max_memory_allocated(),
                  peak_GPU_reserved_bytes=torch.cuda.max_memory_reserved(),
                  scope='fixed retained public edits and predeclared component/wording ablations; no new editor or training replication')


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, terminate)
    try:
        main(Path(sys.argv[1]).resolve())
    except BaseException as exc:
        RECORD.update(error_type=type(exc).__name__, error=str(exc), traceback=traceback.format_exc())
    finally:
        RECORD.update(counts=dict(COUNTS), CPU_seconds=time.process_time() - START_CPU,
                      wall_seconds=time.monotonic() - START_WALL,
                      peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        dump('RESULT.json', RECORD)
        dump('GENERATIONS.json', GENERATIONS)
        dump('SUMMARY.json', {key: RECORD.get(key) for key in ['schema', 'completed', 'counts', 'CPU_seconds',
             'wall_seconds', 'peak_RSS_KiB', 'error_type', 'error', 'mismatches', 'full_parameter_rollback']}
             | {'result_sha256': sha((WORK / 'RESULT.json').read_bytes()), 'new_editor_calls': 0,
                'gradient_updates': 0, 'completed_runs': len(RECORD.get('runs', []))})
