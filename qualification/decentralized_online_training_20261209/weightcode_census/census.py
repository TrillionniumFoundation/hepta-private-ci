#!/usr/bin/env python3
"""Census of the fixed public SCAN grammar; no updates, selection or new Hepta80."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback

HELPER_SHA = '05a1f0e88ed701ea322b05c5bd7ef6d71b62a56817baf671bd918869f1314478'
CHILD_SHA = '6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0'
TASKS_SHA = 'd824c7d9e9149ba497e25f701981dac79954e04bf670d22e5c209f076ac6c89f'
FORWARD_SHA = 'ea46799a4674ee314adccd652eb8417604347d4ec8fd4f4ca55ba70113a897f0'
sys.dont_write_bytecode = True


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def metrics(y, before, after, selected, np):
    gold, a, b = y[selected], before[selected], after[selected]
    mask = gold != -1
    ar = np.all((a == gold) | ~mask, axis=1)
    br = np.all((b == gold) | ~mask, axis=1)
    changed = (a != b) & mask
    return {'n': int(len(gold)), 'base_exact': int(ar.sum()), 'child_exact': int(br.sum()),
            'fixed': int((~ar & br).sum()), 'broken': int((ar & ~br).sum()),
            'changed_response_rows': int(np.any(changed, axis=1).sum()),
            'changed_output_tokens': int(changed.sum()), 'output_tokens': int(mask.sum())}


def run_census(args, helper, pins, source_rows, tasks_raw, record):
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ[key] = '4'
    resources = helper.cgroup_snapshot()
    need(resources['cpu.max'] == '400000 100000' and resources['memory.max'] == '8589934592',
         'Four CPU quota and 8 GiB memory')
    record['cgroup_before'] = resources
    source = args.out / 'verified_source'
    helper.verify_source(args.source_root, pins, source)
    need(not any(k == 'weightcode' or k.startswith('weightcode.') for k in sys.modules), 'Fresh source imports')
    sys.path.insert(0, str(source))
    import numpy as np
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import load_params, params_sha256
    from weightcode.data import scan as S
    need(np.__version__ == '2.3.5', 'Same NumPy as original replay')
    instance = load_instance(args.hf_root / 'weights/instances/ncc5c260f')
    need(instance.forward_sha256 == FORWARD_SHA, 'Same forward implementation')
    child = load_params(args.child)
    need(params_sha256(child) == CHILD_SHA, 'Exact already-qualified complete child')
    parent_sha = params_sha256(instance.params)
    parsed = S.parse_tasks(tasks_raw.decode('utf-8'))
    official = dict(parsed)
    commands = S.grammar_commands()
    need(len(parsed) == len(official) == len(commands) == 20910 and commands == sorted(official),
         'Exact 20,910 unique official commands')
    x, y = S.encode(commands)
    need(S.actions_of(y) == [list(official[c]) for c in commands], 'Every encoded label equals official raw target')
    has_jump = np.array(['jump' in c.split() for c in commands], dtype=bool)
    primitive = np.array([c == 'jump' for c in commands], dtype=bool)
    groups = {'all': np.ones(len(commands), dtype=bool), 'old_without_jump': ~has_jump,
              'new_jump_compositions': has_jump & ~primitive, 'jump_primitive': primitive}
    need([int(groups[k].sum()) for k in ('old_without_jump', 'new_jump_compositions', 'jump_primitive')]
         == [13203, 7706, 1], 'Frozen finite populations')
    text = ('\n'.join(commands) + '\n').encode()
    helper.write_new(args.out / 'COMMANDS.txt', text)
    before = np.empty(y.shape, dtype=np.int8)
    after = np.empty(y.shape, dtype=np.int8)
    with (args.out / 'PROGRESS.jsonl').open('x') as progress:
        for first in range(0, len(x), 512):
            stop = min(first + 512, len(x))
            for label, params, result in (('base', instance.params, before), ('child', child, after)):
                record['model_forward_calls_attempted'] += 1
                logits = np.asarray(instance.forward(params, x[first:stop]))
                need(logits.shape == (stop-first, 59, 7) and np.all(np.isfinite(logits)), 'Finite fixed-shape logits')
                result[first:stop] = np.argmax(logits, axis=-1).astype(np.int8)
            path = args.out / 'chunks' / ('%05d.npz' % first)
            path.parent.mkdir(exist_ok=True)
            with path.open('xb') as f:
                np.savez_compressed(f, start=np.array([first], dtype=np.int64),
                                    base=before[first:stop], child=after[first:stop], gold=y[first:stop].astype(np.int8))
            progress.write(json.dumps({'rows_completed': stop, 'chunk_sha256': sha(path.read_bytes())}) + '\n')
            progress.flush()
            os.fsync(progress.fileno())
    record['metrics'] = {key: metrics(y, before, after, selected, np) for key, selected in groups.items()}
    record['new_construction_breakdowns'] = {key: metrics(y, before, after,
        groups['new_jump_compositions'] & np.array([word in c.split() for c in commands]), np)
        for key, word in [('and', 'and'), ('after', 'after'), ('around', 'around'), ('opposite', 'opposite'),
                          ('twice', 'twice'), ('thrice', 'thrice')]}
    record['command_order_sha256'] = sha(text)
    record['raw_array_identities'] = helper.tensors_identity({'base': before, 'child': after, 'gold': y.astype(np.int8)})
    record['parent_params_sha256'] = parent_sha
    record['child_params_sha256'] = CHILD_SHA
    need(params_sha256(instance.params) == parent_sha and params_sha256(child) == CHILD_SHA, 'Parameters unchanged')
    need(helper.verify_source(source, pins) == source_rows, 'Execution source unchanged')
    record['cgroup_after'] = helper.cgroup_snapshot()
    record['cgroup_cpu_seconds'] = helper.cgroup_cpu_seconds(resources, record['cgroup_after'])
    record['execution_complete'] = True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('helper', 'pins', 'source-root', 'hf-root', 'program', 'child', 'raw-tasks', 'out'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--expected-self-sha256', required=True)
    p.add_argument('--execute', action='store_true')
    args = p.parse_args()
    for key, value in vars(args).items():
        if isinstance(value, Path):
            setattr(args, key, value.absolute())
    for root in (args.source_root, args.hf_root):
        need(not args.out.is_relative_to(root) and not root.is_relative_to(args.out), 'Isolated census output')
    need(args.out.resolve() == args.out, 'Canonical output path')
    args.out.mkdir(parents=True, exist_ok=False)
    record = {'schema': 'weightcode-fixed-grammar-census-v1', 'execution_complete': False,
              'execute_requested': args.execute, 'model_forward_calls_attempted': 0,
              'training_calls': 0, 'native_hepta_calls': 0, 'new_hepta80_calls': 0,
              'candidate_selection': False, 'automatic_retry': False, 'failure': None,
              'scope': 'Exhaustive finite public grammar, not independently sampled generalization'}
    began = time.monotonic()
    source_rows = input_rows = pins = child_raw = tasks_raw = helper = None
    this_raw = Path(__file__).read_bytes()
    try:
        need(sha(this_raw) == args.expected_self_sha256, 'Exact reviewed census launcher')
        helper_raw = args.helper.read_bytes()
        need(sha(helper_raw) == HELPER_SHA, 'Exact reviewed identity helper')
        spec = importlib.util.spec_from_file_location('fixed_candidate_identity', args.helper)
        helper = importlib.util.module_from_spec(spec)
        # Execute exactly the bytes whose digest was checked above.
        exec(compile(helper_raw, str(args.helper), 'exec'), helper.__dict__)
        pins_raw = helper.raw_read(args.pins)
        need(sha(pins_raw) == helper.PINS_SHA, 'Original source/HF pins')
        pins = helper.decode(pins_raw)
        source_rows = helper.verify_source(args.source_root, pins)
        input_rows = helper.verify_inputs(args, pins)
        child_raw = helper.raw_read(args.child)
        tasks_raw = helper.raw_read(args.raw_tasks)
        need(sha(tasks_raw) == TASKS_SHA, 'Exact original official tasks.txt')
        record.update(self_sha256=sha(this_raw), helper_sha256=HELPER_SHA,
                      pins_sha256=helper.PINS_SHA, child_file_sha256=sha(child_raw),
                      tasks_file_sha256=TASKS_SHA, preflight_complete=True)
        if args.execute:
            run_census(args, helper, pins, source_rows, tasks_raw, record)
    except BaseException as exc:
        record['failure'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
        record['execution_complete'] = False
    finally:
        def guard(ok, why):
            if not ok:
                record['execution_complete'] = False
                record.setdefault('post_guard_failures', []).append(why)
        try:
            guard(Path(__file__).read_bytes() == this_raw, 'Self changed')
            if helper:
                guard(sha(helper.raw_read(args.helper)) == HELPER_SHA, 'Helper changed')
                guard(sha(helper.raw_read(args.pins)) == helper.PINS_SHA, 'Pins changed')
            if source_rows is not None:
                guard(helper.verify_source(args.source_root, pins) == source_rows, 'Original source changed')
            if input_rows is not None:
                guard(helper.verify_inputs(args, pins) == input_rows, 'Original HF/program changed')
            if child_raw is not None:
                guard(helper.raw_read(args.child) == child_raw, 'Qualified child file changed')
            if tasks_raw is not None:
                guard(helper.raw_read(args.raw_tasks) == tasks_raw, 'Official raw labels changed')
        except BaseException as exc:
            guard(False, 'Guard error: ' + repr(exc))
        record['whole_census_wall_seconds'] = time.monotonic() - began
        (args.out / 'CENSUS_RESULT.json').write_text(json.dumps(record, indent=2, allow_nan=False) + '\n')
        print(json.dumps({'execution_complete': record['execution_complete'], 'failure': record['failure'],
                          'calls': record['model_forward_calls_attempted'], 'metrics': record.get('metrics')}, allow_nan=False))
    passed = record['failure'] is None and not record.get('post_guard_failures')
    return 0 if passed and (record['execution_complete'] or not args.execute and record.get('preflight_complete')) else 2


if __name__ == '__main__':
    raise SystemExit(main())
