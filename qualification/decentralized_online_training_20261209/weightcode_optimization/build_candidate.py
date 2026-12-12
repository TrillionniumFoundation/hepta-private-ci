#!/usr/bin/env python3
"""Freeze a derived SCAN program by removing output-dead diagnostic forwards.

This is a source transformation only: no model or update() is executed. The
published program identity and complete retained AST are fixed explicitly.
The resulting artifact remains a research candidate pending real execution.
"""
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path

UPSTREAM_SHA = 'b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320'
RETAINED = list(range(26)) + list(range(50, 61)) + [64, 65]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream', type=Path, required=True)
    parser.add_argument('--license', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    raw = args.upstream.read_bytes()
    if hashlib.sha256(raw).hexdigest() != UPSTREAM_SHA:
        raise ValueError('Exact published SCAN program required')
    original = ast.parse(raw)
    functions = [n for n in original.body if isinstance(n, ast.FunctionDef) and n.name == 'update']
    if len(functions) != 1 or len(functions[0].body) != 66:
        raise ValueError('Exact reviewed update structure required')
    candidate = copy.deepcopy(original)
    update = next(n for n in candidate.body if isinstance(n, ast.FunctionDef) and n.name == 'update')
    removed = [i for i in range(66) if i not in RETAINED]
    update.body = [update.body[i] for i in RETAINED]
    expected = ast.Module(body=[copy.deepcopy(functions[0].body[i]) for i in RETAINED], type_ignores=[])
    actual = ast.Module(body=update.body, type_ignores=[])
    if ast.dump(actual, include_attributes=False) != ast.dump(expected, include_attributes=False):
        raise AssertionError('Retained parameter-producing code differs')
    header = ('# Derived from Gen-Verse/WeightCode published SCAN program.\n'
              '# Copyright (c) 2026 Boom5426; MIT License, see LICENSE.upstream.\n'
              '# Original program SHA256: ' + UPSTREAM_SHA + '\n'
              '# Changes: remove output-dead diagnostic forwards and their unused statistics.\n'
              '# Retains original grammar enumeration, old-command margin floor, and all delta arithmetic.\n')
    generated = (header + ast.unparse(ast.fix_missing_locations(candidate)) + '\n').encode()
    compile(generated, '<candidate-source-only>', 'exec')
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / 'centroid_floor_no_diagnostics.py').write_bytes(generated)
    (args.out / 'LICENSE.upstream').write_bytes(args.license.read_bytes())
    (args.out / 'UPSTREAM_PROGRAM.py').write_bytes(raw)
    record = {'schema': 'weightcode-scan-dead-diagnostics-source-candidate-v1',
              'upstream_program_sha256': UPSTREAM_SHA,
              'candidate_program_sha256': hashlib.sha256(generated).hexdigest(),
              'retained_update_statement_indices': RETAINED,
              'removed_update_statement_indices': removed,
              'retained_update_statements_ast_identical': True,
              'grammar_enumerator_ast_unchanged': True,
              'only_original_statements_removed': True,
              'candidate_valid_for_pinned_reviewed_input_contract_only': True,
              'exception_and_diagnostic_observability_intentionally_not_equivalent': True,
              'model_calls': 0, 'program_update_calls': 0,
              'real_child_identity_verified': False, 'performance_claimed': False,
              'expected_child_sha256': '6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0'}
    (args.out / 'SOURCE_CANDIDATE.json').write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
