#!/usr/bin/env python3
"""Portable independent review; preserves the original review script identity."""

import argparse
import copy
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np

sys.dont_write_bytecode = True
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source-script', type=Path, default=Path(__file__).with_name('replay_policy_modelcheck.py'))
parser.add_argument('--source-dir', type=Path, default=Path(__file__).with_name('upstream'))
parser.add_argument('--output', type=Path, default=Path(__file__).with_name('POLICY_REVIEW_RESULT.json'))
args = parser.parse_args()
source = args.source_script
spec = importlib.util.spec_from_file_location('reviewed_policy_replay', source)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
upstream = args.source_dir
transitions = m.parse_transitions(m.source_bytes(upstream, 'frozen_lake.prism').decode())
assert transitions == m.independent_grid_transitions()
original = json.loads(m.source_bytes(upstream, 'wsp_step1.json'))['layers']
damaged = copy.deepcopy(original)
m.add_bump(damaged, 8, 1, 20)
damaged_policy = m.policy_of(damaged)
damaged_values = m.reachability(transitions, damaged_policy)
choice_values = [m.action_value(transitions, 8, a, damaged_values) for a in range(4)]
choice = max(range(4), key=choice_values.__getitem__)
current = m.logits(damaged, 8)
amplitude = max(current) - current[choice] + 1
repaired = copy.deepcopy(damaged)
m.add_bump(repaired, 8, choice, amplitude)

float_checks, records = 0, []
for name, network in [('original', original), ('damaged', damaged), ('repaired', repaired)]:
    maximum_absolute_sum = F(0)
    for s in range(17):
        exact = [F(s)]
        fp = np.asarray([s], dtype=np.float32)
        for i, layer in enumerate(network):
            # Every product and every possible-order partial sum is a small
            # integer, so usual binary32 multiply/add/FMA rounds it exactly.
            assert all(F(str(v)).denominator == 1 for row in layer['W'] for v in row)
            assert all(F(str(v)).denominator == 1 for v in layer['b'])
            bounds = [sum(abs(F(str(w)) * x) for w, x in zip(row, exact)) + abs(F(str(b)))
                      for row, b in zip(layer['W'], layer['b'])]
            maximum_absolute_sum = max(maximum_absolute_sum, *bounds)
            assert max(bounds) < 2**24
            exact = [sum(F(str(w)) * x for w, x in zip(row, exact)) + F(str(b))
                     for row, b in zip(layer['W'], layer['b'])]
            fp = np.asarray(layer['W'], dtype=np.float32) @ fp + np.asarray(layer['b'], dtype=np.float32)
            if i + 1 != len(network):
                exact = [max(F(0), x) for x in exact]
                fp = np.maximum(fp, np.float32(0))
            assert all(F(float(a)) == b for a, b in zip(fp, exact))
        assert exact == m.logits(network, s)
        float_checks += len(fp)
    raw = m.logits(network, 8)
    ordered = sorted(raw, reverse=True)
    records.append({'model': name, 'maximum_absolute_sum_bound': str(maximum_absolute_sum),
                    'state8_logits': list(map(str, raw)), 'state8_action_margin': str(ordered[0] - ordered[1])})

original_policy, repaired_policy = m.policy_of(original), m.policy_of(repaired)
original_values = m.reachability(transitions, original_policy)
repaired_values = m.reachability(transitions, repaired_policy)
assert original_policy == repaired_policy and original_values == repaired_values
changed_relative_original = []
for layer in range(2):
    for a, (before, after) in enumerate(zip(original[layer]['W'], repaired[layer]['W'])):
        for b, (u, v) in enumerate(zip(before, after)):
            if u != v:
                changed_relative_original.append([layer, a, b, u, v])
assert len(changed_relative_original) == 6
nonlocal_value_changes = [s for s in range(17) if s != 8 and damaged_values[s] != original_values[s]]
assert nonlocal_value_changes and m.logits(original, 0) == m.logits(damaged, 0)

# A non-target closed class must get the least solution zero, not a spurious
# arbitrary fixed point of v=P v. A second case has exact reachability 1/2.
closed = {(s, a): [F(t == s) for t in range(17)] for s in range(17) for a in range(4)}
assert m.reachability(closed, [0] * 17) == [F(s == 15) for s in range(17)]
for a in range(4):
    closed[0, a] = [F(1, 2) if t in (1, 15) else F(0) for t in range(17)]
assert m.reachability(closed, [0] * 17)[0] == F(1, 2)

result = {
    'original_review_script_sha256': '140bceea55e120f3a36ec4522b391013cae40aa4480e7858469f85f1193976b9',
    'portable_review_script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'review_port_scope': 'CLI paths and review provenance added; the independent mathematical and binary32 checks are unchanged.',
    'reviewed_script_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    'transition_rows_equal': 68, 'float32_logits_checked': float_checks,
    'numpy': np.__version__, 'pytorch_or_storm_executed': False,
    'fp32_scope': 'Small integer raw-pos network. NumPy binary32 plus exact representability bound, not full upstream runtime or preprocessors.',
    'fp32_records': records, 'repair_q_values': list(map(str, choice_values)),
    'repair_choice': choice, 'repair_amplitude': str(amplitude),
    'final_policy_and_values_equal_original_all_states': True,
    'repair_only_changed_weights': 3,
    'final_changed_weights_relative_original': changed_relative_original,
    'fault_site_is_supplied_by_experiment_not_discovered': True,
    'other_states_with_changed_reachability_under_local_fault': nonlocal_value_changes,
    'closed_class_least_solution_controls': 2,
    'text_fixes': [
        'Original checkpoint only used for post-hoc comparison is literally too strong: it constructs the damaged network and establishes initial optimality. Repair choice itself does not use the original policy answer.',
        'Distinguish local logits/actions from long-horizon values and perturbation robustness: state8 action margin falls from10 to1; final edit is6 coefficients relative original,3 relative damaged.',
        'Fault localization is provided as state8; this does not establish automatic error localization.',
    ],
}
args.output.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
