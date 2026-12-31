"""Read-only exact comparison of two completed fixed-target field constructions."""
from fractions import Fraction as F
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct


def integer(text):
    if len(text) > 65536 or re.fullmatch(r"[-+]?\d+", text) is None:
        raise ValueError("bounded integer text required")
    sign = -1 if text.startswith("-") else 1
    text = text.lstrip("+-")
    value = 0
    for start in range(0, len(text), 900):
        part = text[start:start + 900]
        value = value * 10**len(part) + int(part)
    return sign * value


def q(text):
    pieces = text.split("/")
    if len(pieces) not in (1, 2):
        raise ValueError("rational text required")
    return F(integer(pieces[0]), integer(pieces[1]) if len(pieces) == 2 else 1)


def pair(value):
    result = tuple(q(x) for x in value)
    if len(result) != 2 or result[0] > result[1]:
        raise ValueError("ordered interval required")
    return result


def contains(outer, inner):
    return outer[0] <= inner[0] <= inner[1] <= outer[1]


def load(path, expected):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("frozen input identity mismatch")
    return json.loads(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--direct", required=True)
    parser.add_argument("--saved", required=True)
    args = parser.parse_args()
    direct = load(args.direct, "00b0fec50ead5a2893e64253624091b10e27567921aa8883718cf19a1b12b2b6")
    saved = load(args.saved, "5576011c9f705d2ffc8853da3b61955b5c0ec81b7eaebd849f62ac660786a13b")
    checks = []
    def check(name, passed):
        checks.append(dict(name=name, passed=bool(passed)))
    check("both_original_executions_accepted", direct["accepted"] and saved["accepted"])
    check("neither_claims_runtime_adoption", not direct["runtime_adopted"] and not saved["runtime_adopted"])
    for name in ("rate", "normalized", "fano"):
        check("same_exact_target_" + name, q(direct["edit"]["targets"][name]) == q(saved["target"][name]))
    h = q(saved["target"]["physical_refractory"])
    check("same_physical_refractory", all(q(x["observation"]["physical_refractory"]) == h for x in direct["edit"]["formats"]))
    if len(saved["formats"]) != 2 or len(direct["edit"]["formats"]) != 2:
        raise ValueError("exactly two formats required")
    rows = []
    for candidate in saved["formats"]:
        name = candidate["format"]
        d = next(x for x in direct["edit"]["formats"] if x["format"] == name)
        v = next(x for x in direct["edit"]["independent_proposal_verification"] if x["format"] == name)
        m, variance = pair(v["mean_interval"]), pair(v["variance_interval"])
        c, s = q(candidate["actual_c"]), q(candidate["actual_clock"])
        check(name + "_same_actual_drift", c == q(d["actual_c"]) == q(v["actual_c"]))
        check(name + "_same_actual_drift_bytes", candidate["actual_c_bytes_hex"] == d["c_bytes_hex"])
        check(name + "_positive_m_v_s", min(m[0], variance[0], s) > 0)
        encoded = bytes.fromhex(candidate["actual_field_bytes_hex"])
        decoded_c, decoded_s = struct.unpack("<dd" if name == "F64" else "<ff", encoded)
        check(name + "_exact_c_encoding", F.from_float(decoded_c) == c)
        check(name + "_exact_s_encoding", F.from_float(decoded_s) == s)
        expected_blob = {"F64": "bc0c2c7b44140ab0b7fe4cad22e95a773e3cd174", "F32": "c05f167d919753143775fa278645e5fcc292ddf3"}[name]
        blob = hashlib.sha1(b"blob " + str(len(encoded)).encode() + b"\0" + encoded).hexdigest()
        check(name + "_declared_bytes_match_committed_git_object", blob == expected_blob)
        denominator = (h + s * m[0], h + s * m[1])
        if denominator[0] <= 0:
            raise ValueError("nonpositive cycle time")
        rate = (1 / denominator[1], 1 / denominator[0])
        fano = (s * s * variance[0] / denominator[1]**2, s * s * variance[1] / denominator[0]**2)
        check(name + "_saved_mean_contains_direct_interval", contains(pair(candidate["mean_interval"]), m))
        check(name + "_saved_C_contains_direct_interval", contains(pair(candidate["normalized_interval"]), pair(v["normalized_interval"])))
        check(name + "_saved_rate_contains_recalculation", contains(pair(candidate["rate_interval"]), rate))
        check(name + "_saved_fano_contains_recalculation", contains(pair(candidate["fano_interval"]), fano))
        rate_error = max(abs(x - q(saved["target"]["rate"])) for x in rate)
        fano_error = max(abs(x - q(saved["target"]["fano"])) for x in fano)
        tolerance = q(candidate["tolerance"])
        check(name + "_original_rate_gate", rate_error <= tolerance)
        check(name + "_original_fano_gate", fano_error <= tolerance)
        rows.append(dict(format=name, actual_c=str(c), saved_clock=str(s),
                         direct_clock=v["actual_s"], clock_difference=str(s - q(v["actual_s"])),
                         same_clock=s == q(v["actual_s"]), field_hex=encoded.hex(),
                         git_blob=blob, sha256=hashlib.sha256(encoded).hexdigest(),
                         rate_error_display=float(rate_error), fano_error_display=float(fano_error),
                         tolerance=candidate["tolerance"]))
    print(json.dumps(dict(
        schema="hepta.saved-vs-direct-field-consistency.v1",
        accepted=all(x["passed"] for x in checks), checks=checks,
        checks_passed=sum(x["passed"] for x in checks), checks_total=len(checks),
        rows=rows, new_ODE_solves=0, new_fits=0, new_observations=0, parameter_writes=0,
        scope="Post-hoc read-only exact consistency, not new held-out confirmation",
        binary_scope="JSON hex reconstructed and matched to the exact committed Git object; transcoded connector bytes rejected."
    ), indent=2))


if __name__ == "__main__":
    main()
