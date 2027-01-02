"""Frozen validation decision and immutable parent inputs; no Torch import."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re

CURVE_PIN = {"bytes": 286956, "sha256": "9ffc2534b347472c5ea64eb648d3577a837249ad1dbb1a27d1e115417ff07925"}
PARENT_PINS = {
    "final100": {"bytes": 12159, "sha256": "e7bf99021c81d002f0afeab0f29ea730056981a33bb72142189cd28b8f7e8fe1"},
    "original_result": {"bytes": 148892, "sha256": "a9dcacb9b482413627c49876c176b8974b7199621da25e7069ae6d8996cb3dba"},
    "data_manifest": {"bytes": 99552, "sha256": "3abe4c6121a1b641047ee147781bd21213d1ef06a1fe7e48f1d682c098ca8497"},
}
SUBSET_PIN = {"bytes": 528164, "sha256": "411fb60aefa6047801adea783b5a24bdb56980abf57eb8b4e32898b04c2e1cdb"}
ROLES = ("final100", "original_result", "data_manifest", "validation_decision")
MIXING = {"endpoint_dtype": "torch.float32", "weight_conversion": "Python float(Fraction(p,q))",
          "arithmetic_dtype": "torch.float64",
          "operations": ["D64=F32.double()-C32.double()", "S64=D64*w64",
                         "M64=C32.double()+S64", "DELIVERED32=M64.float()"],
          "fused_or_compiled": False, "clipping": False,
          "feedback": "FINAL100 raw endpoint feedback only; mix after all four horizons"}
OBJECTIVE = {"beta": {"numerator": "1", "denominator": "4"},
             "delta": {"numerator": "1", "denominator": "1"},
             "objective_family": "global_terminal_empirical_quality",
             "payoff": "offset_minus_per_window_MSE",
             "offset": {"numerator": "-1", "denominator": "4"},
             "law": "uniform_34_validation_windows_boat17_hockey17"}


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON key")
        value[key] = item
    return value


def parse(raw):
    def refuse(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=refuse)


def valid_pin(value, cap):
    return (type(value) is dict and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and 0 < value["bytes"] <= cap
            and type(value["sha256"]) is str
            and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None)


def read_bound_inputs(config, reader):
    items = config["bound_inputs"]
    if type(items) is not list or any(type(r) is not dict for r in items) or [r.get("role") for r in items] != list(ROLES):
        raise ValueError("exact ordered four bound input roles")
    raws, identities, paths = {}, [], set()
    for row in items:
        if set(row) != {"role", "path", "bytes", "sha256"} or type(row["path"]) is not str:
            raise ValueError("explicit bound input path and pin")
        path = Path(row["path"])
        if not path.is_absolute() or ".." in path.parts or str(path) in paths:
            raise ValueError("unique absolute input paths")
        paths.add(str(path))
        expected = {k: row[k] for k in ("bytes", "sha256")}
        cap = 65536 if row["role"] == "validation_decision" else 262144
        if not valid_pin(expected, cap):
            raise ValueError("bounded input pin")
        if row["role"] in PARENT_PINS and expected != PARENT_PINS[row["role"]]:
            raise ValueError("original parent input pin changed")
        raw = reader(path, cap)
        if pin(raw) != expected:
            raise ValueError("bound input bytes changed: " + row["role"])
        raws[row["role"]] = raw
        identities.append(dict(row))
    decision, weight = validate_decision(raws["validation_decision"])
    return raws, identities, decision, weight


def validate_decision(raw):
    decision = parse(raw)
    keys = {"schema", "status", "selection_scope", "objective", "curve_result",
            "solver_result", "solver_source", "root_review", "weight", "endpoint_checkpoint",
            "original_experiment_result", "subset", "validation_captures", "validation_windows",
            "no_test_based_choice", "mixing", "scope"}
    if type(decision) is not dict or set(decision) != keys:
        raise ValueError("exact validation policy schema fields")
    if (decision["schema"] != "hepta.video-copy-step100-validation-policy.v1"
            or decision["status"] != "ROOT_REVIEWED_FROZEN_BEFORE_NEW_TEST"
            or decision["selection_scope"] != "validation_only"
            or decision["objective"] != OBJECTIVE
            or decision["curve_result"] != CURVE_PIN
            or decision["endpoint_checkpoint"] != PARENT_PINS["final100"]
            or decision["original_experiment_result"] != PARENT_PINS["original_result"]
            or decision["subset"] != SUBSET_PIN
            or decision["validation_captures"] != ["boat", "hockey"]
            or type(decision["validation_windows"]) is not int or decision["validation_windows"] != 34
            or decision["no_test_based_choice"] is not True
            or decision["mixing"] != MIXING
            or decision["scope"] != "saved validation finite law; no test or production guarantee"):
        raise ValueError("frozen validation provenance and output contract")
    for name in ("solver_result", "solver_source", "root_review"):
        cap = (8 if name == "solver_result" else 4) * 1024**2
        if not valid_pin(decision[name], cap):
            raise ValueError("complete upstream decision evidence pin")
    value = decision["weight"]
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("exact rational weight")
    for name in ("numerator", "denominator"):
        if type(value[name]) is not str or not re.fullmatch("[1-9][0-9]{0,1233}", value[name]):
            raise ValueError("positive canonical integer weight words")
    numerator, denominator = int(value["numerator"]), int(value["denominator"])
    if max(numerator.bit_length(), denominator.bit_length()) > 4096:
        raise ValueError("4096-bit admitted weight operands")
    weight = Fraction(numerator, denominator)
    if (weight.numerator != numerator or weight.denominator != denominator
            or not 0 < weight <= 1):
        raise ValueError("reduced positive weight at most one; zero means no new test")
    converted = float(weight)
    if not 0 < converted <= 1:
        raise ValueError("positive finite binary64 weight required")
    return decision, weight


def input_commitment(identities):
    """Pin identities already verified from bytes; not a proof of optimizer validity."""
    raw = (json.dumps(identities, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    return pin(raw)
