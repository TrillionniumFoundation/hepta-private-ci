for r in C.PRIMARY:
    changes = {name: values[r] for name, values in summaries.items()}
    gates = {}
    for name, value in changes.items():
        comparison = result['summaries'][name]['comparisons'][C.PRIMARY[r] + '__vs__' + C.PARENTS[r]]
        difference = comparison['repairs'] - comparison['regressions']
        required = 13 if name in ('static_iid', 'static_long_shift') else -5
        gates[name] = difference >= required
        assert value == difference / (2 * C.PAIRS)
        assert gates[name] == (value >= (0.05 if required == 13 else -0.02))
    claim = result['task_admission'][r]
    assert claim['changes'] == changes and claim['gates'] == gates
    assert claim['finite_panel_budget_pass'] == all(gates.values())
    assert claim['equal_family_weighted_change'] == sum(changes.values()) / 6
    assert not claim['deployment_adopted'] and (not claim['population_noninferiority_claimed'])
assert C.fingerprint() == result['source_sha256']
assert A.load_admission(fields_path)[2] == admission_identity
assert A.verify_source_freeze(result['source_freeze_sha256'], fields_path) == result['source_identity']
report.update(status='completed', mechanical_checks_pass=True, q_reference_tolerance_pass=compatible, field_qualification={r: dict(finite_panel_budget_pass=result['task_admission'][r]['finite_panel_budget_pass'], ideal_q_decision_stability_pass=report['ideal_q_decision_ambiguous'][r] == 0, combined_finite_panel_and_numeric_pass=bool(compatible and report['ideal_q_decision_ambiguous'][r] == 0 and result['task_admission'][r]['finite_panel_budget_pass'])) for r in C.PRIMARY})
