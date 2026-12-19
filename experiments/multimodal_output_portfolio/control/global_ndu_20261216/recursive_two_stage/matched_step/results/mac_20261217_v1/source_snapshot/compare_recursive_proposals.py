"""One exact matched step and a separately declared shared-parameter mechanism.

The old core/verifier are identity-only bytes. No old candidate or gate is run.
"""
import argparse
from fractions import Fraction as Q
import hashlib
import json
from math import isfinite, isqrt
from pathlib import Path
import sys
import time
import traceback

START = time.monotonic()
RATE, LOW, HIGH, L = Q(1, 64), Q(1, 4), Q(3, 4), Q(1, 8)
INPUTS = {
    "recursive_control_reference.py": ("abaa899a0e42b568e3c0e8c27669eb43ce17fae5", 6196),
    "verify_recursive_control.py": ("dd0176f4c01bcfa42ea6a0451959406af169eb00", 16251),
    "verification.part01.txt": ("78dcedcdf40f322d0c8cdae302869ed0b8c98ac3", 49152),
    "verification.part02.txt": ("25a115e29e20bb6980798edbd5134875f7e13dc9", 49152),
    "verification.part03.txt": ("4c5c819cfddcf974ffb8201b1108c8395681c83d", 49152),
    "verification.part04.txt": ("60d80f90a6434833ac39f694090c7353d7214ffe", 40003),
}
ORIGINAL = {"git_blob": "956eed9e36111e8cb6d0049d864b7b205dc55405", "bytes": 187459,
            "sha256": "e5874c872d0b3ae224740ab1014c7ed4d8a9667d690fbf084e6c3ed8f4281e46"}
OLD_GROUPS = ["exact_tree_and_adjoint", "independent_differences",
              "wrong_adjoint_and_one_proposal", "global_ce_comparator", "domain_and_extension"]
NEW_GROUPS = ["original_artifact_admission", "matched_original_probability_step",
              "declared_shared_parameter_step"]


def need(value, message):
    if not value:
        raise RuntimeError(message)


def rational(value):
    need(type(value) in (int, Q), "exact rational required")
    value = Q(value)
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 2048,
         "retained rational exceeds2048bits")
    return value


class Quad:
    """Exact a+b*sqrt(s), with s>0; no float or approximate square root."""
    __slots__ = ("a", "b", "s")

    def __init__(self, a, b, s):
        self.a, self.b, self.s = map(rational, (a, b, s))
        need(self.s > 0, "positive fixed radicand required")
        n, d = isqrt(self.s.numerator), isqrt(self.s.denominator)
        if n*n == self.s.numerator and d*d == self.s.denominator:
            self.a, self.b = rational(self.a+self.b*Q(n, d)), Q(0)

    def other(self, value):
        if isinstance(value, Quad):
            need(value.s == self.s, "different quadratic fields")
            return value
        return Quad(value, 0, self.s)

    def __add__(self, value):
        other = self.other(value)
        return Quad(self.a+other.a, self.b+other.b, self.s)

    __radd__ = __add__

    def __neg__(self):
        return Quad(-self.a, -self.b, self.s)

    def __sub__(self, value):
        return self+-self.other(value)

    def __rsub__(self, value):
        return self.other(value)+-self

    def __mul__(self, value):
        other = self.other(value)
        return Quad(self.a*other.a+self.b*other.b*self.s,
                    self.a*other.b+self.b*other.a, self.s)

    __rmul__ = __mul__

    def sign(self):
        a, b = self.a, self.b
        if not a:
            return (b > 0)-(b < 0)
        if not b or (a > 0) == (b > 0):
            return (a > 0)-(a < 0)
        difference = a*a-b*b*self.s
        if not difference:
            return 0
        winner = a if difference > 0 else b
        return (winner > 0)-(winner < 0)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
        git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())


def read(path, pin=None):
    need(path.is_file() and not path.is_symlink(), "ordinary fixed input required")
    raw = path.read_bytes()
    need(len(raw) <= 65536, "input exceeds original64KiB member cap")
    if pin:
        got = identity(raw)
        need((got["git_blob"], got["bytes"]) == pin, "input pin differs")
    return raw


def load_json(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            need(key not in out, "duplicate original JSON key")
            out[key] = value
        return out
    def reject(value):
        raise ValueError("nonfinite JSON constant: "+value)
    return json.loads(raw, object_pairs_hook=unique, parse_float=str, parse_constant=reject)


def fraction(record):
    need(type(record) is dict and set(record) == {"numerator", "denominator"}, "fraction schema")
    values = [record[k] for k in ("numerator", "denominator")]
    need(all(type(x) is str and 1 <= len(x) <= 1024 for x in values), "fraction strings")
    n, d = map(int, values)
    need(str(n) == values[0] and str(d) == values[1] and d > 0, "canonical fraction words")
    result = rational(Q(n, d))
    need((result.numerator, result.denominator) == (n, d), "reduced fraction required")
    return result


def encode(value):
    if isinstance(value, Q):
        value = rational(value)
        return dict(numerator=str(value.numerator), denominator=str(value.denominator))
    if isinstance(value, Quad):
        return dict(a=encode(value.a), b=encode(value.b), radicand=encode(value.s))
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    return value


def dot(x, y):
    return sum(a*b for a, b in zip(x, y))


def value(policy, work, kind):
    need(kind in ("matched_quadratic_field", "shared_rational"), "new evaluation kind")
    work[kind] += 1
    p0, p1, p2 = policy
    v0, v1 = Q(31, 128)+Q(9, 64)*p1, Q(233, 512)-Q(23, 128)*p2
    f0, f1 = Q(3, 4)*v0-Q(1, 8)*v0*v0, Q(3, 4)*v1-Q(1, 8)*v1*v1
    return -Q(1, 64)-p0*Q(1, 32)+(Q(3, 4)-p0*Q(1, 2))*f0+(Q(1, 4)+p0*Q(1, 2))*f1


def original(raw, report):
    joined = b"".join(raw["verification.part0%d.txt" % i] for i in (1, 2, 3, 4))
    need(identity(joined) == ORIGINAL, "lossless exact original verification reconstruction")
    old = load_json(joined)
    need(old["schema"] == "hepta.recursive-two-stage-verification.v1" and old["complete"] is True
         and old["stochastic_samples"] == 0 and old["model_training"] is False, "old scope")
    expected = dict(core=identity(raw["recursive_control_reference.py"]),
                    verifier=identity(raw["verify_recursive_control.py"]))
    need(old["source_before"] == old["source_after"] == expected, "old executed source identity")
    need([g["name"] for g in old["groups"]] == OLD_GROUPS
         and all(g["passed"] is True for g in old["groups"]), "original five results required")
    pair = old["groups"][2]["result"]
    correct, omitted = pair["correct"], pair["omitted"]
    need(pair["selected_between_proposals"] is False and pair["adopted"] is False
         and correct["before"] == omitted["before"], "preserve both original proposals")
    before = correct["before"]
    p = tuple(map(fraction, before["policy"]))
    g, d = (tuple(map(fraction, before[k])) for k in ("gradient", "missing_gy_gradient"))
    base = fraction(before["value"])
    need(p == (Q(1, 2), Q(1, 3), Q(2, 3)) and base == Q(7196135, 37748736), "original point")
    need(g == (Q(-593401, 37748736), Q(3123, 65536), Q(-94139, 1572864))
         and d == (g[0], Q(9, 128), Q(-23, 256)), "frozen recorded gradients")
    originals, returns = {}, []
    for name, item, direction in (("correct", correct, g), ("omitted", omitted, d)):
        point = tuple(map(fraction, item["candidate_policy"]))
        after, change = fraction(item["after"]["value"]), fraction(item["value_change"])
        need(fraction(item["rate"]) == RATE and point == tuple(p[i]+RATE*direction[i] for i in range(3))
             and item["adopted"] is False and item["model_training"] is False
             and after-base == change > 0, "original arithmetic proposal differs")
        originals[name] = dict(policy=point, value=after, value_change=change, adopted=False)
        returns.append(after)
    need(returns[1] > returns[0], "retain original larger unnormalized omitted gain")
    report["original"] = dict(identity=ORIGINAL, policy=p, value=base, gradient=g, omitted_direction=d,
                              proposals=originals, original_groups_replayed=0, adopted=False)
    return p, g, d, base, returns[0]


def compare(p, g, d, base, old_correct, report, emit, checkpoint):
    a, b, cross = dot(g, g), dot(d, d), dot(g, d)
    need(a > 0 and b > a and cross > 0 and a*b > cross*cross, "nonparallel ascent directions")
    s = a/b
    matched = tuple(Quad(p[i], RATE*d[i], s) for i in range(3))
    need(all((x-LOW).sign() >= 0 and (HIGH-x).sign() >= 0 for x in matched), "matched policy domain")
    displacement = tuple(x-y for x, y in zip(matched, p))
    norm2 = dot(displacement, displacement)
    need((norm2-RATE*RATE*a).sign() == 0, "exact equal original-p L2 displacement")
    report["matched_partial"] = dict(radicand=s, policy=matched, displacement_squared=norm2)
    checkpoint()
    after = value(matched, report["work"], "matched_quadratic_field")
    gap = old_correct-after
    direction_cos = Quad(0, cross/a, s)
    lower = RATE*a*(1-direction_cos-L*RATE)
    need((1-direction_cos-Q(1, 512)).sign() > 0 and lower.sign() > 0,
         "strict frozen Hessian/angle margin")
    need(gap.sign() > 0 and (gap-lower).sign() >= 0 and (after-base).sign() > 0,
         "true finite matched-step comparison")
    emit(NEW_GROUPS[1], dict(radicand=s, policy=matched, displacement_squared=norm2,
        value=after, value_change=after-base, correct_minus_matched=gap,
        rigorous_difference_lower=lower, original_correct_unchanged=True, adopted=False))

    coefficient = (cross/b+a/cross)/2
    w = tuple(g[i]-coefficient*d[i] for i in range(3))
    true_derivative, omitted_derivative, w2 = dot(g, w), dot(d, w), dot(w, w)
    need(true_derivative > 0 > omitted_derivative and w2 > 0, "declared shared Jacobian signs")
    records = []
    for label, sign in (("correct", 1), ("omitted", -1)):
        point = tuple(p[i]+sign*RATE*w[i] for i in range(3))
        need(all(LOW <= x <= HIGH for x in point), "shared policy domain")
        step2 = dot(tuple(x-y for x, y in zip(point, p)), tuple(x-y for x, y in zip(point, p)))
        need(step2 == RATE*RATE*w2, "fixed shared-step norm")
        partial = dict(direction=label, parameter_step=sign*RATE, policy=point, displacement_squared=step2)
        records.append(partial)
        report["shared_partial"] = records
        checkpoint()
        evaluated = value(point, report["work"], "shared_rational")
        partial.update(value=evaluated, value_change=evaluated-base)
    margin = RATE*true_derivative-L*RATE*RATE*w2/2
    need(margin > 0 and records[0]["value_change"] >= margin
         and records[1]["value_change"] <= -margin, "fixed shared finite ascent/descent")
    emit(NEW_GROUPS[2], dict(coefficient=coefficient, Jacobian=w,
        true_parameter_derivative=true_derivative, omitted_parameter_derivative=omitted_derivative,
        parameter_trust_radius=RATE, comparison_metric="same original-p L2 displacement",
        rigorous_signed_margin=margin, proposals=records, policy_class_changed=True,
        constructed_from_known_exact_gradient=True, adopted=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--remaining-seconds", type=float, required=True)
    args = parser.parse_args()
    need(sys.flags.isolated == 1 and sys.flags.optimize == 0 and sys.dont_write_bytecode, "require-I-B")
    need(isfinite(args.remaining_seconds) and 0 < args.remaining_seconds <= 8, "fixed local duration")
    deadline = START+args.remaining_seconds
    args.output.mkdir(parents=False, exist_ok=False)
    report = dict(schema="hepta.recursive-matched-step.v1", complete=False, groups=[],
        source_before={}, source_after={}, stochastic_samples=0, model_training=False,
        accepted=False, adopted=False, old_core_or_verifier_imported=False,
        work=dict(matched_quadratic_field=0, shared_rational=0, old_proposals_reevaluated=0,
                  original_groups_replayed=0, rate_searches=0))
    originals = {}
    def checkpoint():
        need(time.monotonic() <= deadline, "child relative deadline exceeded")
    def write():
        raw = (json.dumps(encode(report), sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
        need(len(raw) <= 1024*1024, "original1MiB child report cap")
        (args.output/"verification.json").write_bytes(raw)
    def emit(name, result):
        checkpoint()
        report["groups"].append(dict(name=name, passed=True, result=result))
        write()
    try:
        originals = {name: read(args.input_root/name, pin) for name, pin in INPUTS.items()}
        for name in ("compare_recursive_proposals.py", "PROTOCOL_ZH.md"):
            originals[name] = read(args.input_root/name)
        report["source_before"] = {name: identity(raw) for name, raw in originals.items()}
        checkpoint()
        point = original(originals, report)
        emit(NEW_GROUPS[0], dict(original_identity=ORIGINAL, original_groups=OLD_GROUPS,
            retained_original_proposals=2, old_core_or_verifier_imported=False))
        compare(*point, report, emit, checkpoint)
        need([x["name"] for x in report["groups"]] == NEW_GROUPS
             and report["work"] == dict(matched_quadratic_field=1, shared_rational=2,
                 old_proposals_reevaluated=0, original_groups_replayed=0, rate_searches=0), "fixed work count")
        report["complete"] = True
    except Exception:
        report.update(complete=False, failure=traceback.format_exc())
    finally:
        try:
            need(originals and all(read(args.input_root/name) == raw for name, raw in originals.items()),
                 "input/source changed or not admitted")
            report["source_after"] = {name: identity(read(args.input_root/name)) for name in originals}
        except Exception:
            report.update(complete=False, finalization_failure=traceback.format_exc())
        report["elapsed_before_publication"] = time.monotonic()-START
        if time.monotonic() > deadline:
            report.update(complete=False, deadline_exceeded=True)
        write()
        if time.monotonic() > deadline:
            report.update(complete=False, deadline_exceeded=True)
            write()
    print(json.dumps(dict(complete=report["complete"], groups=len(report["groups"])), sort_keys=True), flush=True)
    if time.monotonic() > deadline:
        report.update(complete=False, deadline_exceeded=True)
        write()
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
