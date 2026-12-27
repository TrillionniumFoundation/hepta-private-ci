#!/usr/bin/env python3
"""Check all-input arithmetic lemmas for the pinned, reviewed Q32 Core.

This is deliberately not an ELF verifier. Polynomial identities, integer
intervals and quantifier-free SMT obligations cover the arithmetic derivation.
The mapping from the pinned Core to these lemmas is an explicit review premise.
"""

import argparse
import hashlib
import json
from pathlib import Path
import time

import z3


BASE = 1 << 32
SIGN = 1 << 63
WORD = 1 << 64
PINS = {
    "kernel.hiaasm": "e18fc0e6fd7a068e556eed8a10db67a82705880eb37b2671d4d13ffc3f85fa27",
    "native/program.core.json": "735b77d8b9fb143c9866c34520674eedab8b6e2f6fd17bc23ad8c9f4f77d976b",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Obligations:
    def __init__(self, directory):
        self.directory = directory
        self.rows = []

    def record(self, name, kind, passed, **details):
        self.rows.append(dict(name=name, kind=kind, passed=bool(passed), **details))

    def identity(self, name, difference):
        reduced = z3.simplify(difference, som=True)
        self.record(name, "integer_polynomial_normalization", z3.is_int_value(reduced)
                    and reduced.as_long() == 0, normalized=str(reduced))

    def prove(self, name, assumptions, conclusion):
        solver = z3.SolverFor("QF_LIA")
        solver.set(timeout=5000, random_seed=0)
        solver.add(*assumptions, z3.Not(conclusion))
        query = solver.to_smt2().encode()
        (self.directory / (name + ".smt2")).write_bytes(query)
        started = time.perf_counter()
        status = solver.check()
        details = dict(result=str(status), seconds=time.perf_counter() - started,
                       query_sha256=sha(query), timeout_ms=5000)
        if status == z3.sat:
            details["counterexample"] = str(solver.model())
        if status == z3.unknown:
            details["reason"] = solver.reason_unknown()
        self.record(name, "QF_LIA_unsatisfiable_negation", status == z3.unsat, **details)


def normalization(proofs):
    a = z3.Int("signed_input")
    bits = a % WORD
    magnitude = z3.If(a < 0, (-bits) % WORD, bits)
    proofs.prove("signed_magnitude", [-SIGN <= a, a < SIGN],
                 z3.And(magnitude == z3.If(a < 0, -a, a),
                        0 <= magnitude, magnitude <= SIGN))
    m = z3.Int("magnitude")
    proofs.prove("limb_decomposition", [0 <= m, m <= SIGN],
                 z3.And(m == (m / BASE) * BASE + m % BASE,
                        0 <= m % BASE, m % BASE < BASE,
                        0 <= m / BASE, m / BASE <= (1 << 31)))


def multiplication_bounds(proofs):
    x, y, upper_x, upper_y = z3.Ints("x y upper_x upper_y")
    proofs.identity("nonnegative_product_bound_identity",
                    upper_x * upper_y - x * y
                    - ((upper_x - x) * upper_y + x * (upper_y - y)))
    # For 0<=x<=upper_x, 0<=y<=upper_y every factor on the right is
    # nonnegative. This supplies the monotone product interval rule.
    a0, a1, b0, b1 = z3.Ints("a0 a1 b0 b1")
    proofs.identity("two_limb_product_expansion",
                    (a1 * BASE + a0) * (b1 * BASE + b0)
                    - (a1 * b1 * BASE * BASE
                       + (a0 * b1 + a1 * b0) * BASE + a0 * b0))
    products = {
        "p00": (BASE - 1, BASE - 1),
        "p01": (BASE - 1, 1 << 31),
        "p10": (1 << 31, BASE - 1),
        "p11": (1 << 31, 1 << 31),
    }
    bounds = {}
    for name, (left, right) in products.items():
        maximum = left * right
        proofs.record(name + "_u64", "exact_nonnegative_interval",
                      0 <= maximum < WORD, operand_intervals=[[0, left], [0, right]],
                      product_interval=[0, maximum],
                      rule="nonnegative_product_bound_identity and ordered integer multiplication")
        bounds[name] = maximum
    proofs.record("rust_signed_product_fits_i128", "exact_nonnegative_interval",
                  SIGN * SIGN < (1 << 127), absolute_operand_interval=[0, SIGN],
                  absolute_product_interval=[0, SIGN * SIGN],
                  rule="same nonnegative product bound, before signed division")
    return bounds


def reconstruction(proofs, bounds):
    p00, p01, p10, p11 = z3.Ints("p00 p01 p10 p11")
    assumptions = [condition for name, value in
                   zip(("p00", "p01", "p10", "p11"), (p00, p01, p10, p11))
                   for condition in (0 <= value, value <= bounds[name])]
    pair = p01 % BASE + p10 % BASE
    total = pair + p00 / BASE
    high_one = p11 + p01 / BASE
    high_two = high_one + p10 / BASE
    high = high_two + total / BASE
    low = total % BASE
    proofs.prove("all_intermediate_additions_fit_u64", assumptions,
                 z3.And(*[z3.And(0 <= value, value < WORD)
                          for value in (pair, total, high_one, high_two, high)],
                        0 <= low, low < BASE))
    expanded_product = p11 * BASE * BASE + (p01 + p10) * BASE + p00
    proofs.prove("quotient_reconstruction", assumptions,
                 high * BASE + low == expanded_product / BASE)
    proofs.prove("discarded_low_remainder", assumptions,
                 expanded_product == (high * BASE + low) * BASE + p00 % BASE)
    proofs.prove("shift_and_divisor_defined", [],
                 z3.BoolVal(0 < BASE < WORD and 0 <= 32 < 64))


def guards_and_restoration(proofs):
    high, low = z3.Ints("guard_high guard_low")
    domain = [0 <= high, 0 <= low, low < BASE]
    quotient = high * BASE + low
    for name, cap in (("positive", SIGN - 1), ("negative", SIGN)):
        first_guard = high <= cap // BASE
        accepted = z3.And(first_guard, quotient <= cap)
        proofs.prove(name + "_guard_exact", domain,
                     accepted == (quotient <= cap))
        proofs.prove(name + "_composition_fits_u64", domain + [first_guard],
                     z3.And(0 <= high * BASE, high * BASE < WORD,
                            0 <= quotient, quotient < WORD))
    q = z3.Int("returned_magnitude")
    neg_bits = (-q) % WORD
    restored = z3.If(neg_bits < SIGN, neg_bits, neg_bits - WORD)
    proofs.prove("negative_restore_including_min_and_zero", [0 <= q, q <= SIGN],
                 z3.And(restored == -q, -SIGN <= restored, restored < SIGN))
    proofs.prove("positive_checked_cast", [0 <= q, q < SIGN],
                 z3.And(q % WORD == q, -SIGN <= q, q < SIGN))
    a, b = z3.Ints("sign_a sign_b")
    for an in (False, True):
        for bn in (False, True):
            am, bm = (-a if an else a), (-b if bn else b)
            sign = -1 if an != bn else 1
            proofs.identity(f"product_sign_{int(an)}_{int(bn)}", sign * am * bm - a * b)


def clamp_and_order(proofs, core):
    delta, lo, hi, other = z3.Ints("delta lo hi other")
    clamped = z3.If(delta < lo, lo, z3.If(delta > hi, hi, delta))
    absint = lambda value: z3.If(value >= 0, value, -value)
    proofs.prove("clamp_within_inclusive_bounds", [lo <= hi],
                 z3.And(lo <= clamped, clamped <= hi))
    proofs.prove("clamp_preserves_in_range_delta", [lo <= delta, delta <= hi],
                 clamped == delta)
    proofs.prove("clamp_nearest_interval_value", [lo <= hi, lo <= other, other <= hi],
                 absint(delta - clamped) <= absint(delta - other))
    function = next(f for f in core["functions"] if f["name"] == "plasticity_delta")
    entry = function["blocks"][0]
    actual = [(op["op"], op["args"], op["attrs"], op["out"][0]["name"])
              for op in entry["ops"]]
    expected = [("call", ["e", "m"], {"function": "q32_mul"}, "em"),
                ("call", ["em", "eta"], {"function": "q32_mul"}, "em_eta"),
                ("call", ["em_eta", "scale"], {"function": "q32_mul"}, "delta"),
                ("compare.le", ["lo", "hi"], {}, "valid_bounds")]
    term = entry["term"]
    proofs.record("delta_call_and_bounds_order", "pinned_Core_structural_check",
                  actual == expected and function["entry"] == "entry"
                  and entry["id"] == "entry" and term["op"] == "branch"
                  and term["cond"] == "valid_bounds"
                  and term["then"] == {"args": ["delta", "lo", "hi"], "target": "clamp_low"}
                  and term["else"] == {"args": [], "target": "invalid_bounds"},
                  semantics_premise="Core calls execute in order and a trap terminates the invocation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if z3.get_version_string() != "4.15.4":
        raise SystemExit("Requires z3-solver==4.15.4.0")
    observed = {name: sha((args.kernel_dir / name).read_bytes()) for name in PINS}
    if observed != PINS:
        raise SystemExit("Pinned kernel/Core bytes do not match; review the proof mapping first")
    args.out.mkdir(parents=True, exist_ok=False)
    proofs = Obligations(args.out)
    core = json.loads((args.kernel_dir / "native/program.core.json").read_text())
    normalization(proofs)
    bounds = multiplication_bounds(proofs)
    reconstruction(proofs, bounds)
    guards_and_restoration(proofs)
    clamp_and_order(proofs, core)
    passed = all(row["passed"] for row in proofs.rows)
    report = {
        "schema": "hepta.cell.q32.arithmetic-obligations.v1",
        "source_pins": observed,
        "checker_sha256": sha(Path(__file__).read_bytes()),
        "solver": {"name": "Z3", "version": z3.get_version_string()},
        "domain": "Every pair of signed i64 values; delta composes three calls in Core order",
        "premises": ["Documented HIA integer and trap semantics",
                     "Reviewed mapping from the pinned Core to the checked arithmetic lemmas",
                     "Ordered integer arithmetic and soundness of the SMT/polynomial implementation"],
        "sampled_inputs": 0,
        "native_machine_refinement_proved": False,
        "candidate_generator_integration_proved": False,
        "all_obligations_passed": passed,
        "obligations": proofs.rows,
    }
    (args.out / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"all_obligations_passed": passed, "obligations": len(proofs.rows),
                      "failed": [row["name"] for row in proofs.rows if not row["passed"]]}))
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
