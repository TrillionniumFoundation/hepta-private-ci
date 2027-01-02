"""Pure per-modality gates; caller measurements are not authenticated here."""
import math

KINDS = ("image", "speech")
ATOL, RTOL = 2e-12, 2e-10


def scores(value):
    if type(value) is not dict or set(value) != set(KINDS):
        raise ValueError("exact image/speech MSE fields required")
    result = {}
    for kind, number in value.items():
        if type(number) not in (int, float) or not math.isfinite(number) or number < 0:
            raise ValueError("finite nonnegative per-modality MSE required")
        result[kind] = float(number)
    return result


def measured(content):
    return scores({kind: content[kind]["mean_mse"] for kind in KINDS})


def compare(candidate, references):
    candidate = scores(candidate)
    if type(references) is not dict or not references or len(references) > 8:
        raise ValueError("one to eight named frozen references required")
    refs = {name: scores(value) for name, value in references.items()}
    if any(type(name) is not str or not name for name in refs):
        raise ValueError("named reference identity required")
    rows = {}
    for kind in KINDS:
        floor = min(value[kind] for value in refs.values())
        limit = floor + ATOL + RTOL * abs(floor)
        rows[kind] = dict(candidate=candidate[kind], reference_floor=floor,
                          limit=limit, passed=candidate[kind] <= limit)
    return dict(schema="hepta.per-modality-retention.v1", passed=all(
        row["passed"] for row in rows.values()), modalities=rows,
        references=refs, atol=ATOL, rtol=RTOL, authority="DENY_ALL",
        authenticated_measurements=False)


def training_gate(candidate, current, initial):
    # Fixed initial floor prevents successive tolerances from resetting the floor.
    return compare(candidate, {"current_train": current, "initial_train": initial})


def validation_gate(candidate, current, initial):
    return compare(candidate, {"current_validation": current,
                               "initial_validation": initial})


def initial_training_preservation(arm, continuation, cache):
    if len(continuation) != 128 or any(not math.isfinite(x) for x in continuation):
        raise ValueError("complete finite initial training law required")
    if arm == "original_mean":
        cache["original_initial_training_law"] = tuple(continuation)
    reference = cache.get("original_initial_training_law")
    if reference is None:
        raise ValueError("original initial training law must precede candidate arms")
    maximum = max(abs(left - right) for left, right in zip(continuation, reference))
    if any(abs(left - right) > ATOL + RTOL * abs(right)
           for left, right in zip(continuation, reference)):
        raise ValueError("zero-context initial training law preservation failed")
    return dict(passed=True, compared_atoms=128, maximum_absolute_error=maximum,
        reference="original_mean.initial_train", atol=ATOL, rtol=RTOL,
        scope="per_example_terminal_continuation_only", test_used=False)


def initial_preservation(record, cache):
    if record["arm"] == "original_mean":
        cache["original_initial_outputs"] = {"validation": record["initial"]["validation"]}
    reference = cache.get("original_initial_outputs")
    if reference is None:
        raise ValueError("original baseline must precede residual-context arms")
    maximum = 0.0
    for split in ("validation",):
        actual = record["initial"][split]["content"]["continuation"]
        expected = reference[split]["content"]["continuation"]
        if len(actual) != 128 or len(expected) != 128:
            raise ValueError("complete initial 128-atom output comparison")
        for left, right in zip(actual, expected):
            if not math.isfinite(left) or not math.isfinite(right):
                raise ValueError("finite initial values required")
            difference = abs(left - right)
            maximum = max(maximum, difference)
            if difference > ATOL + RTOL * abs(right):
                raise ValueError("zero-context initial function preservation failed")
    return dict(passed=True, maximum_absolute_error=maximum,
                reference="original_mean.initial.validation", compared_atoms=128,
                scope="per_example_terminal_continuation_only",
                atol=ATOL, rtol=RTOL, gradient_preservation_not_measured_here=True)


def adoption_records(arms, baselines):
    by_name = {arm["arm"]: arm for arm in arms}
    if len(by_name) != len(arms):
        raise ValueError("duplicate arm identity")
    results = {}
    for name, arm in by_name.items():
        if not arm.get("completed") or not by_name.get("original_mean", {}).get("completed"):
            results[name] = dict(passed=False, reason="incomplete execution")
            continue
        prefix = name.rsplit("_", 1)[0]
        if prefix not in ("original", "structured", "context"):
            raise ValueError("unknown architecture identity")
        own_mean = prefix + "_mean"
        if not by_name.get(own_mean, {}).get("completed"):
            results[name] = dict(passed=False, reason="paired mean arm incomplete")
            continue
        splits = {}
        for split in ("validation", "test"):
            refs = {"initial": measured(arm["initial"][split]["content"]),
                    "original_mean": measured(by_name["original_mean"]["final"][split]["content"]),
                    "paired_mean": measured(by_name[own_mean]["final"][split]["content"])}
            for row in baselines["rows"]:
                if row["split"] == split:
                    refs[row["name"]] = measured(row["content"])
            splits[split] = compare(measured(arm["final"][split]["content"]), refs)
        results[name] = dict(passed=all(row["passed"] for row in splits.values()),
                             splits=splits, scope="selected_validation_and_exposed_final_test_only",
                             production_adoption_authorized=False)
    return results
