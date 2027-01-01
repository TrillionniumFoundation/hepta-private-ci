"""Fixed synthetic specifications; construction occurs only inside the admitted run."""
from copy import deepcopy


def _base(k=1, m=1, c=1, d=1, mass="uniform", mu=(0, 1)):
    modalities = []
    for j in range(m):
        rows = []
        for i in range(k):
            if mass == "opposed":
                row = [1.0, 0.0] if i == 0 else [0.0, 1.0]
            elif mass == "moderate":
                row = [0.75, 0.25] if i == 0 else [0.25, 0.75]
            else:
                row = [0.5, 0.5]
            rows.append([list(row) for unused in range(c)])
        modalities.append(dict(modality_id="m" + str(j), label_ids=["a", "b"],
            context_ids=["c" + str(i) for i in range(c)],
            features=[[[1.0] * d for unused in range(c)] for i in range(k)],
            baseline_mass=rows))
    return dict(model_ids=["model" + str(i) for i in range(k)], modalities=modalities,
        eta=[(1, 1)] if m == 1 else [(1, m)] * m,
        nodes=[dict(kind="leaf", contexts=[0] * m, outcomes=[0] * m),
               dict(kind="chance", children=[0], probabilities=[(1, 1)])],
        fees=[(0, 1), (0, 1)], epsilon=(1, 16), root_edit_rate=mu,
        theta=[[[[0.0] * d for y in range(2)] for i in range(k)] for j in range(m)],
        weights=[1.0 / k] * k)


def _case(case_id, data, api, cap, entries, completed, *, mode="single_head",
          step=0.25, status=None, accepted=None, error=None, fault=None,
          retention=False, secondary=None):
    item = deepcopy(data)
    item.update(case_id=case_id, group=case_id[:3], api=api, mode=mode,
        steps=1, step_size=step, cap=cap, expected_entries=entries,
        expected_completed=completed, expected_status=status,
        expected_accepted=accepted, expected_error=error, fault=fault,
        expected_retention_failure=retention, expected_secondary=secondary)
    item["task_id"] = "direct13:" + case_id
    item["law_id"] = "fixed-law:" + case_id
    item["utility_id"] = "paired-log-output-and-root-edit-v1"
    return item


def specifications():
    cases = []
    single = _base(mu=(1, 2))
    cases.append(_case("C01", single, "optimize", 13, 2, 2,
        status="UPDATE_LIMIT", accepted=1))
    pure_fee = _base(mu=(1, 2))
    pure_fee["eta"] = [(0, 1)]
    pure_fee["theta"][0][0] = [[0.125], [-0.125]]
    cases.append(_case("C02", pure_fee, "evaluate", 1, 1, 1))
    mixture = _base(k=2, mass="moderate")
    cases.append(_case("C03", mixture, "optimize", 26, 4, 4,
        mode="joint_minorizer", status="UPDATE_LIMIT", accepted=1))
    fixed = deepcopy(mixture)
    fixed["weights"] = [0.75, 0.25]
    cases.append(_case("C04", fixed, "optimize", 26, 4, 4,
        mode="fixed_mixture_minorizer", status="UPDATE_LIMIT", accepted=1))
    shared = _base(c=2, d=2, mu=(1, 4))
    shared["modalities"][0]["features"] = [[[3.0, 4.0], [-4.0, 3.0]]]
    shared["theta"][0][0] = [[0.03125, 0.03125], [-0.03125, -0.03125]]
    shared["nodes"] = [
        dict(kind="leaf", contexts=[0], outcomes=[0]),
        dict(kind="leaf", contexts=[1], outcomes=[1]),
        dict(kind="chance", children=[0, 1], probabilities=[(1, 3), (2, 3)]),
        dict(kind="chance", children=[0, 1], probabilities=[(2, 3), (1, 3)]),
        dict(kind="chance", children=[2, 3], probabilities=[(1, 2), (1, 2)])]
    shared["fees"] = [(0, 1)] * 4 + [(1, 128)]
    cases.append(_case("C05", shared, "evaluate", 1, 1, 1))
    paired = _base(k=2, m=2, mass="opposed")
    paired["weights"] = [0.75, 0.25]
    for suffix, outcomes in (("A", ([0, 0], [1, 1])),
                              ("B", ([0, 1], [1, 0]))):
        data = deepcopy(paired)
        data["nodes"] = [
            dict(kind="leaf", contexts=[0, 0], outcomes=list(outcomes[0])),
            dict(kind="leaf", contexts=[0, 0], outcomes=list(outcomes[1])),
            dict(kind="chance", children=[0, 1], probabilities=[(1, 2), (1, 2)])]
        data["fees"] = [(0, 1)] * 3
        cases.append(_case("C06" + suffix, data, "evaluate", 1, 1, 1))
    domain = _base(k=2, mass="opposed")
    domain["epsilon"] = (1, 1 << 24)
    domain["nodes"] = [
        dict(kind="leaf", contexts=[0], outcomes=[0]),
        dict(kind="leaf", contexts=[0], outcomes=[1]),
        dict(kind="chance", children=[0, 1], probabilities=[(1, 100), (99, 100)])]
    domain["fees"] = [(0, 1)] * 3
    cases.append(_case("C07", domain, "optimize", 3, 3, 2,
        mode="joint_minorizer", step=4.0, status="EVALUATION_LIMIT", accepted=0))
    cases.append(_case("C08", single, "optimize", 0, 0, 0, error="BudgetStop"))
    cases.append(_case("C09", single, "optimize", 2, 2, 2,
        error="DomainViolation", fault="DOMAIN_AT_RETURN_1", retention=True))
    cases.append(_case("C10", single, "optimize", 1, 1, 1,
        error="BudgetStop", fault="BUDGET_AT_ITERATION", retention=True))
    cases.append(_case("C11", domain, "optimize", 3, 3, 2,
        mode="joint_minorizer", step=4.0, error="DomainViolation",
        fault="BUDGET_AT_FAILURE_2", retention=True, secondary="BudgetStop"))
    cases.append(_case("C12", mixture, "optimize", 0, 0, 0, error="ValueError"))
    outside = deepcopy(single)
    outside["theta"][0][0] = [[0.25], [-0.25]]
    cases.append(_case("C13", outside, "evaluate", 1, 1, 0, error="ValueError"))
    if (len(cases) != 14 or len({x["group"] for x in cases}) != 13
            or sum(x["cap"] for x in cases) != 79
            or sum(x["expected_entries"] for x in cases) != 24
            or sum(x["expected_completed"] for x in cases) != 21):
        raise AssertionError("fixed cohort construction changed")
    return tuple(cases)


REFERENCE_TARGETS = (
    ("Q01", "C01", "evaluation_return", 0, "TRUE", None),
    ("Q02", "C01", "evaluation_return", 1, "TRUE", None),
    ("Q03", "C02", "direct_return", None, "TRUE", None),
    ("Q04", "C03", "evaluation_return", 1, "SURROGATE", 0),
    ("Q05", "C03", "evaluation_return", 2, "SURROGATE", 0),
    ("Q06", "C03", "evaluation_return", 3, "TRUE", None),
    ("Q07", "C04", "evaluation_return", 2, "SURROGATE", 0),
    ("Q08", "C04", "evaluation_return", 3, "TRUE", None),
    ("Q09", "C05", "direct_return", None, "TRUE", None),
    ("Q10", "C06A", "direct_return", None, "TRUE", None),
    ("Q11", "C06B", "direct_return", None, "TRUE", None),
    ("Q12", "C07", "evaluation_intent", 2, "TRUE", None),
    ("Q13", "C01", "evaluation_return", 0, "STOP_AFTER_17", None),
)
