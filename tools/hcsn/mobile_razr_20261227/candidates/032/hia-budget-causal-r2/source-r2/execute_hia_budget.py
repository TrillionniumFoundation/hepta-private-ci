#!/usr/bin/env python3
"""Execute real verified scalar HIA, then select one already-authorized initial budget.

The result mapping is a separate application ABI, not a new HIA opcode. It never
infers OWNER text, a target, a tool grant, a model backend, or an active lease.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DEPENDENCY_SHA = 'ee66af7168cc27bc91bbf239107812dd9ecee9f22b454fb115f54d3f0203912a'
DEPENDENCY = ROOT / 'deps-r1/prepare_hia_owner.py'
assert hashlib.sha256(DEPENDENCY.read_bytes()).hexdigest() == DEPENDENCY_SHA
spec = importlib.util.spec_from_file_location('hia_owner_r1', DEPENDENCY)
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
require, Rejected = base.require, base.Rejected
REQUEST_SCHEMA = 'hepta.android.hia-budget-request.v1'
RESULT_ABI = 'hepta.android.hia-authorized-initial-budget-index.v1'


def request(raw):
    d = base.json_document(raw)
    require(type(d) is dict and set(d) == {'schema', 'result_abi', 'consumer', 'owner',
            'selected_target_sha256', 'budget_ceiling_id', 'authorized_budget_ids', 'arguments'},
            'exact scalar-budget request fields required')
    require(d['schema'] == REQUEST_SCHEMA and d['result_abi'] == RESULT_ABI, 'explicit result ABI required')
    ids = d['authorized_budget_ids']
    require(type(ids) is list and 1 <= len(ids) <= 2 and all(type(x) is str for x in ids)
            and len(set(ids)) == len(ids), 'one or two distinct explicit budget candidates required')
    ceiling = d['budget_ceiling_id']
    require(type(ceiling) is str and ceiling in base.BUDGETS, 'existing owner budget ceiling required')
    upper_ms, upper_rounds = base.BUDGETS[ceiling]
    for candidate in ids:
        require(candidate in base.BUDGETS, 'unknown original budget candidate')
        ms, rounds = base.BUDGETS[candidate]
        require(ms <= upper_ms and rounds <= upper_rounds, 'candidate exceeds owner initial ceiling')
    require(type(d['arguments']) is list and len(d['arguments']) <= 6, 'bounded explicit scalar arguments required')
    # Exact scalar type/range/arity validation stays in the original interpreter.
    # This early primitive check excludes JSON composites; bool is not an integer.
    require(all(type(x) is int for x in d['arguments']), 'integer scalar arguments required')
    original = {'schema': base.REQUEST_SCHEMA, 'consumer': d['consumer'], 'owner': d['owner'],
                'selected_target_sha256': d['selected_target_sha256'], 'budget_id': ceiling}
    base.checked_request(json.dumps(original, ensure_ascii=False).encode())
    return d


def evaluate(source, request_raw, formal_root):
    d = request(request_raw)
    root, manifest = base.verify_source_closure(formal_root)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import verify_program, execute_program
    from hepta.hia_android_arm64_scalar import emit_android_arm64_scalar_object
    for name in ('hepta.hia_agent_assembly', 'hepta.hia_program', 'hepta.hia_android_arm64_scalar'):
        require(Path(sys.modules[name].__file__).resolve().is_relative_to(root), 'formal module origin differs')
    admitted = assemble_program(source, source_name='program.hia')
    core = verify_program(admitted.canonical_bytes)
    # Reject effects/non-scalar/multi-function profiles BEFORE executing anything.
    image = emit_android_arm64_scalar_object(core, target=base.TARGET)
    fn = json.loads(core.canonical_bytes)['functions'][0]
    execution = execute_program(core.canonical_bytes, fn['name'], tuple(d['arguments']),
                                max_steps=128, max_heap_bytes=0, max_call_depth=1)
    require(Path(sys.modules['hepta.hia_program_runtime'].__file__).resolve().is_relative_to(root),
            'original Core interpreter origin differs')
    base.verify_source_closure(root)
    require(execution['schema'] == 'hepta.hia.program-execution.v1' and
            execution['status'] == 'returned' and execution['program_sha256'] == core.sha256 and
            execution['function'] == fn['name'] and type(execution['values']) is list and
            len(execution['values']) == 1, 'same actual scalar invocation required')
    value = execution['values'][0]
    require(type(value) is int and 0 <= value < len(d['authorized_budget_ids']),
            'HIA scalar result is outside the explicitly authorized budget candidates')
    chosen = d['authorized_budget_ids'][value]
    original = {'schema': base.REQUEST_SCHEMA, 'consumer': d['consumer'], 'owner': d['owner'],
                'selected_target_sha256': d['selected_target_sha256'], 'budget_id': chosen}
    original_raw = (json.dumps(original, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    # The original r1 admission rechecks exact Core and Android profile, then
    # renders only the original typed owner fields. No receipt bypasses verification.
    binding, verified_core, verified_object = base.verified_parts(source, original_raw, root)
    require(verified_core == core.canonical_bytes and verified_object == image.object_bytes,
            'execution and typed binding refer to different formal programs')
    binding.pop('hia_program_executed')
    binding.update(schema='hepta.android.hia-budget-bridge-build.v1', result_abi=RESULT_ABI,
                   mapping='actual_formal_scalar_return_to_explicit_original_budget_candidate',
                   hia_program_executed_on_host=True, hia_program_executed_in_app=False,
                   android_object_executed=False, scalar_result=value,
                   authorized_budget_ids=d['authorized_budget_ids'], budget_ceiling_id=d['budget_ceiling_id'],
                   selected_budget_id=chosen, execution_kind='original_hepta.hia_program_runtime.execute_program',
                   current_or_active_lease_modified=False,
                   original_request_sha256=base.sha(request_raw))
    return d, original_raw, binding, execution, verified_core, verified_object


def build(source, request_raw, formal_root, destination):
    d, original_raw, binding, execution, core, obj = evaluate(source, request_raw, formal_root)
    out = Path(destination).absolute()
    require(not out.exists() and not out.is_symlink(), 'new causal output directory required')
    out.mkdir(parents=True, exist_ok=False)
    files = {'program.hia': source, 'core.json': core, 'program.o': obj,
             'BUDGET-REQUEST.json': request_raw, 'OWNER-REQUEST.json': original_raw,
             'OWNER.txt': d['owner'].encode('utf-8'),
             'HiaCompiledOwnerBinding.java': base.java_binding(binding).encode(),
             'BINDING.json': (json.dumps(binding, ensure_ascii=False, indent=2) + '\n').encode(),
             'CORE-EXECUTION.json': (json.dumps(execution, ensure_ascii=False, indent=2) + '\n').encode()}
    for name, raw in files.items():
        with (out / name).open('xb') as stream:
            stream.write(raw)
    return binding


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--formal-root', required=True, type=Path)
    p.add_argument('--source', required=True, type=Path)
    p.add_argument('--request', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    d = build(a.source.read_bytes(), a.request.read_bytes(), a.formal_root, a.output)
    print(json.dumps({'passed': True, 'result_abi': RESULT_ABI, 'scalar_result': d['scalar_result'],
                      'selected_budget_id': d['selected_budget_id'], 'hia_program_executed_on_host': True,
                      'hia_program_executed_in_app': False, 'task_started': False}))

if __name__ == '__main__':
    main()
