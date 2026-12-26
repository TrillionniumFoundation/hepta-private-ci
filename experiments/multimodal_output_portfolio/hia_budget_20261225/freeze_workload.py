"""Prepare the independent integer specification and finite native workload."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
U32_MAX = 2**32-1
DEPTHS = (0, 16, 32, 64)


def reference(budget, stage, remaining, action):
    if not (4 <= budget <= 71 and 0 <= stage <= 3 and action in (0, 1)):
        return U32_MAX
    already_spent = 1+DEPTHS[stage]+stage
    if remaining != budget-already_spent or remaining < 3:
        return U32_MAX
    if action == 0:
        return 128+remaining-3
    if stage == 3:
        return U32_MAX
    charge = 1+DEPTHS[stage+1]-DEPTHS[stage]
    if remaining < charge+3:
        return U32_MAX
    return remaining-charge


def main():
    vectors, seen = [], set()

    def add(values, category):
        values = tuple(values)
        assert len(values) == 4 and all(0 <= value <= U32_MAX for value in values)
        if values in seen:
            return
        seen.add(values)
        vectors.append({'arguments': list(values), 'category': category,
                        'expected_value': reference(*values)})

    for budget in range(4, 72):
        for stage, depth in enumerate(DEPTHS):
            remaining = budget-(1+depth+stage)
            if remaining >= 3:
                for action in (0, 1):
                    add((budget, stage, remaining, action), 'all_feasible_current_ledgers')
        for perturbation in (-1, 1):
            add((budget, 0, budget-1+perturbation, 0), 'wrong_remaining_ledger')
    for budget in (0, 1, 2, 3, 72, 255, U32_MAX):
        for action in (0, 1):
            add((budget, 0, 0, action), 'budget_outside_profile')
    for stage in (4, 7, U32_MAX):
        for action in (0, 1):
            add((71, stage, 70, action), 'invalid_stage')
    for action in (2, 3, U32_MAX):
        add((71, 0, 70, action), 'invalid_action')
    for stage, spent in enumerate((1, 18, 35, 68)):
        for extra in (0, 1, 2):
            if 4 <= spent+extra <= 71:
                add((spent+extra, stage, extra, 0), 'missing_terminal_reserve')
        add((71, stage, U32_MAX, 1), 'extreme_remaining_mismatch')
    assert len(vectors) <= 512
    workload = {'schema': 'hepta.hia.agent.workload.v1', 'warmup_iterations': 0,
                'repetitions': 1, 'cases': [
                    {'function': 'qvi_budget_transition', 'arguments': v['arguments'],
                     'expected': {'status': 'returned', 'values': [v['expected_value']]}}
                    for v in vectors]}
    objective = {'schema': 'hepta.hia.agent.objective.v1', 'metric': 'artifact_bytes',
                 'required_claims': ['core_admission', 'encoding_check', 'lowering_refinement'],
                 'allow_unchanged': True, 'min_improvement_ratio': 0., 'require_net_benefit': False}
    cost = {'schema': 'hepta.hia.agent.cost-policy.v1', 'expected_invocations': '0',
            'external_costs': {'discovery_wall_ns': None, 'model_tokens': None, 'model_wall_ns': None},
            'external_costs_complete': False}
    for name, content in (('workload.json', workload), ('objective.json', objective),
                          ('cost_policy.json', cost), ('reference_vectors.json', vectors)):
        (ROOT/name).write_text(json.dumps(content, separators=(',', ':'), sort_keys=True)+'\n')
    categories = {name: sum(v['category'] == name for v in vectors)
                  for name in sorted({v['category'] for v in vectors})}
    paths = ['qvi_budget.hia', 'freeze_workload.py', 'workload.json', 'objective.json',
             'cost_policy.json', 'reference_vectors.json']
    manifest = {'schema': 'hepta.qvi.hia-budget.freeze.v1', 'cases': len(vectors),
                'categories': categories, 'native_execution_performed': False,
                'files': {name: {'sha256': hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),
                                 'bytes': (ROOT/name).stat().st_size} for name in paths},
                'profile': 'encoder1; ticks16/16/32; controller1 per decision; final heads2; cap71',
                'outcome_encoding': 'continue=remaining; emit=128+remaining; reject=UINT32_MAX',
                'state_authority': 'pure transition only; caller owns immutable initial budget and ledger',
                'finite_cases_are_universal_proof': False}
    (ROOT/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
