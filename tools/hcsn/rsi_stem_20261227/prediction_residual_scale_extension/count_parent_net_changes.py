"""Count selected-parent numeric changes against recorded exact initial tensors."""
import argparse
import gc
import json
from pathlib import Path
import sys
import time
import torch


def count_sections(parent, reference, tensor_hash):
    prefixes = ('blocks.', 'input_projection.')
    expected = parent['initial_hashes']['tensors']
    if parent['config'] != reference['config']:
        raise ValueError('parent/reference configuration mismatch')
    if parent['initial_hashes'] != reference['initial_hashes']:
        raise ValueError('parent/reference recorded initialization mismatch')
    names = sorted(name for name in parent['model'] if name.startswith(prefixes))
    reference_names = sorted(name for name in reference['model'] if name.startswith(prefixes))
    expected_names = sorted(name for name in expected if name.startswith(prefixes))
    if not names or names != reference_names or names != expected_names:
        raise ValueError('body/input tensor keyset mismatch')
    rows = []
    totals = {name: dict(tensors=0, elements=0, changed_numeric_elements=0)
              for name in ('blocks', 'input_projection', 'combined')}
    dtypes = {}
    for name in names:
        value, initial = parent['model'][name], reference['model'][name]
        recorded = expected[name]
        if value.device.type != 'cpu' or initial.device.type != 'cpu':
            raise ValueError('CPU-only counting required')
        if value.shape != initial.shape or value.dtype != initial.dtype:
            raise ValueError('parent/reference dtype or shape mismatch: ' + name)
        if list(initial.shape) != recorded['shape'] or str(initial.dtype) != recorded['dtype']:
            raise ValueError('recorded initial metadata mismatch: ' + name)
        initial_hash = tensor_hash(initial)
        if initial_hash != recorded['sha256'] or initial.numel() != recorded['elements']:
            raise ValueError('reference is not the recorded exact initialization: ' + name)
        if not torch.isfinite(value).all() or not torch.isfinite(initial).all():
            raise ValueError('nonfinite tensor makes numeric change counts invalid: ' + name)
        changed = int(torch.count_nonzero(value != initial))
        elements = value.numel()
        section = 'blocks' if name.startswith('blocks.') else 'input_projection'
        rows.append(dict(name=name, section=section, shape=list(value.shape), dtype=str(value.dtype),
                         elements=elements, changed_numeric_elements=changed,
                         changed_fraction=changed / elements,
                         reference_sha256=initial_hash, selected_parent_sha256=tensor_hash(value)))
        for total in (totals[section], totals['combined']):
            total['tensors'] += 1
            total['elements'] += elements
            total['changed_numeric_elements'] += changed
        by_dtype = dtypes.setdefault(str(value.dtype), dict(tensors=0, elements=0, changed_numeric_elements=0))
        by_dtype['tensors'] += 1
        by_dtype['elements'] += elements
        by_dtype['changed_numeric_elements'] += changed
    for total in list(totals.values()) + list(dtypes.values()):
        total['changed_fraction'] = total['changed_numeric_elements'] / total['elements']
    return dict(sections=totals, by_dtype=dtypes, tensors=rows)


def run(args):
    torch.set_num_threads(args.cpu_threads)
    sys.path.insert(0, str(Path(args.phase_source).resolve()))
    from common import pinned_checkpoint, sha_file, tensor_hash, validate_plan, write_json
    output = Path(args.output)
    if output.exists():
        raise FileExistsError(str(output))
    output.mkdir(parents=True)
    results = []
    for phase_arg in args.phases:
        started = time.perf_counter()
        phase = Path(phase_arg)
        plan = validate_plan(phase)
        parent, parent_binding = pinned_checkpoint(plan['bases']['all']['path'], plan['bases']['all']['sha256'])
        reference, reference_binding = pinned_checkpoint(plan['bases']['initial_body']['path'], plan['bases']['initial_body']['sha256'])
        if parent['trainer']['steps'] != 64:
            raise ValueError('expected frozen selected64 parent')
        if parent['config'] != plan['config'] or reference['config'] != plan['config']:
            raise ValueError('phase configuration differs from counted models')
        if parent['initial_hashes']['model_tensor_sha256'] != plan['initial_model_tensor_sha256']:
            raise ValueError('phase initial tensor digest mismatch')
        counts = count_sections(parent, reference, tensor_hash)
        label = {1024: '0.1B', 2048: '0.5B', 2560: '1B'}[plan['config']['width']]
        result = dict(schema='hepta.hcsn.stem.parent-net-changes.v1', scale=label,
                      source_sha256=sha_file(__file__), phase=str(phase.resolve()),
                      plan_sha256=sha_file(phase / 'plan.json'), parent=parent_binding,
                      reference=reference_binding, selected_parent_steps=64,
                      reference_checkpoint_steps=int(reference['trainer']['steps']),
                      reference_counted_sections_are_exact_step0=True,
                      original_initial_tensor_sha256=plan['initial_model_tensor_sha256'],
                      counting_rule='Same-dtype elementwise numerical !=; signed-zero bit changes are not numerical changes.',
                      excluded='All heads; historical last128/192; new worker-specific frontend; later role patches.',
                      no_dataset_or_labels_read=True, gpu_used=False,
                      cpu_threads=args.cpu_threads, **counts,
                      elapsed_seconds=time.perf_counter() - started)
        path = output / (label.replace('.', 'p') + '_parent_net_changes.json')
        write_json(path, result)
        results.append(dict(scale=label, path=str(path.resolve()), sha256=sha_file(path),
                            parent=parent_binding, reference=reference_binding,
                            reference_checkpoint_steps=result['reference_checkpoint_steps'],
                            sections=counts['sections'], elapsed_seconds=result['elapsed_seconds']))
        print(json.dumps(results[-1]), flush=True)
        del parent, reference, counts, result
        gc.collect()
    write_json(output / 'SUMMARY.json', dict(schema='hepta.hcsn.stem.parent-net-changes.v1',
                                            source_sha256=sha_file(__file__), results=results,
                                            no_dataset_or_labels_read=True, gpu_used=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase-source', required=True)
    parser.add_argument('--phases', nargs='+', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--cpu-threads', type=int, default=2)
    run(parser.parse_args())
