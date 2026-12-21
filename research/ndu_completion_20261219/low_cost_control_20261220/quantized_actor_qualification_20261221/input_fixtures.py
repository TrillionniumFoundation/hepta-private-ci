"""Finite input encoding, strict-action boundaries and liability menus; no native."""
from fractions import Fraction
import importlib
import itertools
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback

from qualification_common import IDS, QUANTIZED, dump, identity, parser, require, verify


def exact_round(value, exponent):
    number = Fraction.from_float(value) * (1 << exponent)
    floor, remainder = divmod(number.numerator, number.denominator)
    return floor + int(2 * remainder > number.denominator or
                       (2 * remainder == number.denominator and floor % 2))


def input_cases(profile):
    base = [0.0] * 96
    if profile["arm"] != "blind":
        base[16] = 1.0
    index, exponent = (92 if profile["arm"] == "blind" else 0), profile["input_exponent"]
    tiny, normal = math.ulp(0.0), sys.float_info.min
    values = [0.0, -0.0, tiny, -tiny, math.nextafter(normal, 0.0),
              -math.nextafter(normal, 0.0), normal, -normal]
    for n in (-2.5, -1.5, -0.5, 0.5, 1.5, 2.5):
        middle = math.ldexp(n, -exponent)
        values.extend((math.nextafter(middle, -math.inf), middle, math.nextafter(middle, math.inf)))
    for i, value in enumerate(values):
        x = list(base)
        x[index] = value
        yield f"rounding_{i}", x, "quantized"
    for i, value in enumerate((-1024.0, -1.0, 0.0, 1.0, 1024.0,
                               math.nextafter(-1024.0, 0.0), math.nextafter(1024.0, 0.0))):
        x = list(base)
        x[92] = value
        yield f"remaining_inside_{i}", x, "quantized"
    for i, value in enumerate((-math.nextafter(1024.0, math.inf), math.nextafter(1024.0, math.inf),
                               -sys.float_info.max, sys.float_info.max)):
        x = list(base)
        x[92] = value
        yield f"remaining_outside_{i}", x, "outside"
    changes = [{i: value} for i in (0, 92) for value in (math.nan, math.inf, -math.inf)]
    changes += [{90: 0.5}, {91: -1.0}, {90: 1.0, 91: 1.0}, {0: -1.0000000000000002},
                {0: 1.0000000000000002}, {26: -tiny}, {26: 1.0000000000000002},
                {16: 0.5}, {93: 1.0000000000000002}]
    changes += [{16: 0.0}, {17: 1.0}] if profile["arm"] != "blind" else [{16: 1.0}]
    if profile["arm"] != "confidence":
        changes.append({93: tiny})
    for i, change in enumerate(changes):
        x = list(base)
        for key, value in change.items():
            x[key] = value
        yield f"semantic_refusal_{i}", x, "refused"


def inputs(profile, module, emit):
    count = 0
    for label, values, expected_kind in input_cases(profile):
        emit(dict(event="fixture_started", actor_id=profile["actor_id"], kind=label))
        error, result = None, None
        try:
            result = module.quantize_input(values, profile)
        except ValueError as exc:
            error = str(exc)
        expected = ([exact_round(v, profile["input_exponent"]) for v in values]
                    if expected_kind == "quantized" else None)
        emit(dict(event="input_returned", actor_id=profile["actor_id"], kind=label,
                  input_hex=[value.hex() for value in values], expected_kind=expected_kind,
                  actual=result, expected=expected, error=error))
        require((error is not None) == (expected_kind == "refused"), "Input rejection contract changed")
        require(result == expected, "Exact round-even or outside-domain fallback differs")
        count += 1
    return count


def action_boundaries(profile, module, emit):
    count, bounds = 0, profile["accumulator_abs_bounds"]
    for a, k in itertools.permutations(range(3), 2):
        threshold = profile["strict_gap_thresholds"][a][k]
        for gap in (threshold - 1, threshold):
            scores, legal = [0, 0, 0], [True, 1 in (a, k), 2 in (a, k)]
            scores[a], scores[k] = gap, 0
            third = 3 - a - k
            scores[third] = -bounds[third]
            require(gap <= bounds[a], "Boundary fixture does not fit this real profile")
            emit(dict(event="fixture_started", actor_id=profile["actor_id"], kind="gap", scores=scores, legal=legal))
            selected, passed = module.certify_integer_action(scores, legal, profile)
            expected = max((i for i, keep in enumerate(legal) if keep), key=lambda i: (scores[i], -i))
            emit(dict(event="action_returned", actor_id=profile["actor_id"], a=a, k=k, gap=gap,
                      acceptance_threshold=threshold, scores=scores, legal=legal, selected=selected, passed=passed))
            require(selected == expected and passed == (gap == threshold), "Strict integer acceptance boundary changed")
            count += 1
    for legal, expected in (([True, True, True], (0, False)), ([True, False, False], (0, True))):
        actual = module.certify_integer_action([0, 0, 0], legal, profile)
        emit(dict(event="tie_or_singleton", actor_id=profile["actor_id"], legal=legal, actual=actual))
        require(actual == expected, "First-index tie or STOP singleton changed")
        count += 1
    for j in range(3):
        for sign in (-1, 1):
            scores = [0, 0, 0]
            scores[j] = sign * (bounds[j] + 1)
            error = None
            try:
                module.certify_integer_action(scores, [True, True, True], profile)
            except ArithmeticError as exc:
                error = str(exc)
            emit(dict(event="score_range_refusal", actor_id=profile["actor_id"], scores=scores, error=error))
            require(error is not None, "Out-of-bound native score accepted")
            count += 1
    for legal in ([False, True, True], [True, 1, False], [True, False]):
        error = None
        try:
            module.certify_integer_action([0, 0, 0], legal, profile)
        except ValueError as exc:
            error = str(exc)
        emit(dict(event="menu_type_refusal", actor_id=profile["actor_id"], legal=legal, error=error))
        require(error is not None, "Invalid three-action menu accepted")
        count += 1
    return count


def menus(module, emit):
    count = 0
    states = [((False, False), 5792)] + [((a == 1, a == 2), 5792 + fee + cost)
              for a, cost in ((1, 3200), (2, 4928)) for fee in (288, 576)]
    for used, spent in states:
        boundaries = [spent + 576, spent + 576 + 3200 + (0 if used[1] else 576),
                      spent + 576 + 4928 + (0 if used[0] else 576)]
        for budget in sorted({0, 36000, *(b + d for b in boundaries for d in (-1, 0, 1))}):
            error, actual = None, None
            try:
                actual = module.liability_menu(used, spent, budget)
            except ValueError as exc:
                error = str(exc)
            expected = None if budget < spent + 576 else [True,
                not used[0] and budget >= boundaries[1], not used[1] and budget >= boundaries[2]]
            emit(dict(event="liability_menu", used=used, spent=spent, budget=budget,
                      actual=actual, expected=expected, error=error))
            require(actual == expected and (error is not None) == (expected is None), "Physical responsibility menu changed")
            count += 1
    return count


def main():
    options = parser(__doc__)
    options.add_argument("--output", type=Path, required=True)
    args = options.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    start, code = time.monotonic(), 1
    result = dict(schema="hepta.quantized-native.fixtures.v1", native_calls=0,
                  data_arrays_decoded=False, model_inference_executed=False, profile_counts={})
    with (args.output / "records.jsonl").open("x", encoding="utf-8") as journal:
        def emit(row):
            journal.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        try:
            result["identity_before"] = verify(args)
            sys.path.insert(0, str(QUANTIZED))
            quantization = importlib.import_module("quantization")
            controller = importlib.import_module("guarded_actor")
            require(Path(quantization.__file__).resolve() == QUANTIZED / "quantization.py"
                    and Path(controller.__file__).resolve() == QUANTIZED / "guarded_actor.py", "Wrong fixture modules")
            require(controller.np.__version__ == "2.3.5", "Fixed NumPy dependency required")
            for name in IDS:
                profile = json.loads((args.profiles / (name + ".json")).read_bytes())
                result["profile_counts"][name] = dict(input_cases=inputs(profile, quantization, emit),
                    action_cases=action_boundaries(profile, quantization, emit))
            result["liability_menu_cases"] = menus(controller, emit)
            require(sum(v["input_cases"] for v in result["profile_counts"].values()) == 978
                    and sum(v["action_cases"] for v in result["profile_counts"].values()) == 414
                    and result["liability_menu_cases"] == 55, "Fixed fixture inventory changed")
            code = 0
        except BaseException:
            result["failure"] = traceback.format_exc()
            print(result["failure"], file=sys.stderr, flush=True)
    try:
        result["identity_after"] = verify(args)
        require(result["identity_after"] == result["identity_before"], "Fixture identities changed")
    except BaseException:
        result["identity_failure"] = traceback.format_exc()
        code = 1
    result.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - start)
    dump(args.output / "RESULT.json", result)
    dump(args.output / "MANIFEST.json", {str(p.relative_to(args.output)): identity(p)
         for p in sorted(args.output.rglob("*")) if p.is_file()})
    return code


if __name__ == "__main__":
    raise SystemExit(main())
