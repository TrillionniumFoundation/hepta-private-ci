"""Saved finite 64-dimensional reference diagnostics, never an LP/model/gradient solve."""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import stat
import struct
import sys
import time

BITS = 16384
CHECKS = 40000
SECONDS = 50


class Arithmetic:
    def __init__(self):
        self.started = time.monotonic()
        self.cpu = time.process_time_ns()
        self.checks = self.maximum_bits = 0

    def guard(self):
        if time.monotonic()-self.started >= SECONDS:
            raise ValueError("diagnostic_wall_limit")

    def value(self, x):
        self.guard()
        self.checks += 1
        if self.checks > CHECKS or type(x) is not F:
            raise ValueError("checked_fraction_limit_or_type")
        bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
        self.maximum_bits = max(self.maximum_bits, bits)
        if bits > BITS:
            raise ValueError("fraction_bit_limit")
        return x

    def add(self, x, y):
        return self.value(x+y)

    def mul(self, x, y):
        return self.value(x*y)

    def div(self, x, y):
        need(y != 0, "nonzero_divisor")
        return self.value(x/y)

    def total(self, xs):
        out = self.value(F(0))
        for x in xs:
            out = self.add(out, x)
        return out

    def dot(self, x, y):
        need(len(x) == len(y) == 64, "fixed_dimension")
        return self.total(self.mul(a, b) for a, b in zip(x, y))

    def norm(self, x):
        return self.total(self.value(abs(v)) for v in x)

    def parse(self, p):
        need(type(p) is dict and set(p) == {"numerator_hex", "denominator_hex"}, "fraction_record")
        need(all(type(v) is str and len(v) <= 4100 for v in p.values()), "fraction_text_cap")
        n, d = int(p["numerator_hex"], 16), int(p["denominator_hex"], 16)
        need(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= BITS, "fraction_input_cap")
        return self.value(F(n, d))


def need(ok, name):
    if not ok:
        raise ValueError(name)


def record(x):
    return dict(numerator_hex=hex(x.numerator), denominator_hex=hex(x.denominator))


def unique(items):
    answer = {}
    for k, v in items:
        need(k not in answer, "unique_JSON_keys")
        answer[k] = v
    return answer


def read(path, expected, work, reads):
    work.guard()
    p = Path(path)
    before = p.lstat()
    need(p.is_absolute() and p.resolve(strict=True) == p and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1 and 0 <= before.st_size <= 65536, "bounded_original_file")
    with p.open("rb") as stream:
        raw = stream.read(65537)
    pin = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    after = p.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(pin == expected and len(raw) == before.st_size
         and all(getattr(before, k) == getattr(after, k) for k in fields), "original_full_pin")
    reads.append(dict(path=str(p), **pin))
    return raw


def point(name, x, radius, bound, a, v, lam, work):
    products = [work.dot(row, x) for row in a]
    need(max(abs(t) for t in x) <= radius and all(p >= 0 for p in products[1:]),
         "point_same_reference_box_and_weak_constraints")
    support = work.mul(radius, work.norm(v))
    terms = [work.mul(work.value(abs(c)), work.add(radius,
             -work.mul(F((c > 0)-(c < 0)), z))) for c, z in zip(v, x)]
    box = work.total(terms)
    charges = [work.mul(w, p) for w, p in zip(lam, products[1:])]
    margin = work.total(charges)
    gap = work.add(bound, -products[0])
    residuals = dict(bound_matches_box_dual=work.add(bound, -support),
        box_support_identity=work.add(work.add(support, -work.dot(v, x)), -box),
        root_gap_decomposition=work.add(work.add(gap, -box), -margin))
    need(all(z == 0 for z in residuals.values()) and all(z >= 0 for z in terms+charges),
         "exact_nonnegative_dual_gap_decomposition")
    return dict(name=name, radius=record(radius), root_upper=record(bound),
        signed_products=[record(p) for p in products], box_support_loss=record(box),
        margin_charges=[record(p) for p in charges], total_margin_charge=record(margin),
        root_reference_gap=record(gap), root_fraction_of_bound=record(work.div(products[0], bound)),
        box_loss_fraction=record(work.div(box, bound)), margin_charge_fraction=record(work.div(margin, bound)),
        residuals={k: record(z) for k, z in residuals.items()})

def one(old, saved, weak_pin, work):
    need(old["schema"] == "hepta.hard-mac.direction-certificate.v1", "bound_reference_schema")
    need(type(old["seed"]) is int and old["seed"] in (7103, 8207, 9301)
         and saved["seed"] == old["seed"], "same_seed")
    lp, slot = old["LP"], saved["slot"]
    need(lp["complete"] is True and lp["profile"] == "weak_quality_pixel_cost"
         and all(work.parse(p) == 0 for p in lp["margins"]), "saved_weak_profile")
    need(len(old["gradients"]) == 3 and all(len(row) == 64 for row in old["gradients"])
         and len(old["cost_gradient"]) == len(lp["primal"]) == 64 and len(lp["dual"]) == 3,
         "fixed_saved_dimensions")
    a = [[work.parse(p) for p in row] for row in old["gradients"]]
    a.append([work.value(-work.parse(p)) for p in old["cost_gradient"]])
    lam = [work.parse(p) for p in lp["dual"]]
    need(all(z >= 0 for z in lam), "nonnegative_saved_dual")
    radius = work.parse(lp["radius"])
    need(radius == F(1, 16), "original_full_radius")
    norms = [work.norm(row) for row in a]
    v = [work.add(a[0][i], work.total(work.mul(lam[j], a[j+1][i]) for j in range(3))) for i in range(64)]
    residual_norm = work.norm(v)
    value = work.parse(lp["certificate"]["optimal_value"])
    need(value > 0 and value == work.parse(lp["certificate"]["dual_upper"])
         and value == work.mul(radius, residual_norm), "saved_weak_exact_primal_dual_value")
    weak = [work.parse(p) for p in lp["primal"]]
    weak_products = [work.dot(row, weak) for row in a]
    need(weak_products[0] == value and weak_products[1:] ==
         [work.parse(p) for p in lp["certificate"]["primal_products"]], "saved_primal_values")
    need(saved["qualified"] is slot["qualified"] is True and saved["status"] == "formed"
         and saved["endpoint_evaluated"] is slot["endpoint_evaluated"] is False
         and slot["actual_qplus_gradient_claimed"] is False
         and {k: saved["reference_input"][k] for k in ("bytes", "sha256")} == weak_pin,
         "original_reference_slot_scope_and_identity")
    need(slot["original_bias_hex"] == old["original_bias_hex"]
         and len(slot["proposed_bias_hex"]) == len(slot["actual_steps"]) == 64, "same_baseline_words")
    k = slot["k"]
    need(type(k) is int and 0 <= k < 8 and saved["k"] == k, "fixed_slot_k")
    t = work.parse(slot["scale"])
    need(t == F(1, 1 << k), "original_slot_scale")
    words, steps = [], []
    for b, q in zip(slot["original_bias_hex"], slot["proposed_bias_hex"]):
        need(type(b) is type(q) is str and len(b) <= 80 and len(q) <= 80, "finite_word_text")
        x, y = float.fromhex(b), float.fromhex(q)
        need(math.isfinite(x) and math.isfinite(y) and x.hex() == b and y.hex() == q, "exact_word_parse")
        words.append(y)
        steps.append(work.add(work.value(F.from_float(y)), -work.value(F.from_float(x))))
    need(hashlib.sha256(struct.pack("<64d", *words)).hexdigest() == slot["candidate_bias_sha256"]
         and steps == [work.parse(p) for p in slot["actual_steps"]], "actual_saved_step_words")

    products = [work.dot(row, steps) for row in a]
    raw_products = products[:3]+[work.value(-products[3])]
    required = [work.parse(p) for p in slot["required_signed_margins"]]
    need(len(required) == 4 and all(z > 0 for z in required)
         and all(p >= m for p, m in zip(products, required))
         and products == [work.parse(p) for p in slot["actual_signed_products"]]
         and raw_products == [work.parse(p) for p in slot["actual_directional_products"]],
         "actual_four_saved_reference_margins")
    effective = [work.div(s, t) for s in steps]
    rho, upper = work.mul(t, radius), work.mul(t, value)
    analyses = [point("old_weak_primal_at_r", weak, radius, value, a, v, lam, work),
                point("actual_binary64_step_at_t_r", steps, rho, upper, a, v, lam, work),
                point("effective_rational_direction_s_over_t_at_r", effective, radius, value, a, v, lam, work)]
    scaling = [work.add(work.mul(t, work.dot(row, effective)), -p) for row, p in zip(a, products)]
    need(all(x == 0 for x in scaling), "exact_actual_effective_scaling")
    unconstrained = work.mul(radius, norms[0])
    need(unconstrained >= value > 0, "unconstrained_reference_upper")
    weighted = [work.mul(w, n) for w, n in zip(lam, norms[1:])]
    triangle = work.add(norms[0], work.total(weighted))
    retention = work.div(work.dot(a[0], effective), value)
    factors = work.mul(work.mul(work.mul(unconstrained, work.div(value, unconstrained)), retention), t)
    factor_residual = work.add(products[0], -factors)
    need(factor_residual == 0, "exact_reference_factorization")
    return dict(seed=old["seed"], k=k, t=record(t), radius=record(radius),
        signed_row_order=["root", "quality", "negative_pixel", "negative_physical_MAC"],
        row_l1_norms=[record(n) for n in norms], unconstrained_box_root_upper=record(unconstrained),
        weak_box_root_optimum=record(value), dual_combined_l1=record(residual_norm),
        retained_reference_fraction=record(work.div(value, unconstrained)),
        dual_combined_fraction_of_root_l1=record(work.div(residual_norm, norms[0])),
        saved_dual=[record(z) for z in lam], weighted_constraint_l1=[record(z) for z in weighted],
        dual_triangle_cancellation_fraction=record(work.div(residual_norm, triangle)),
        actual_required_signed_margins=[record(z) for z in required], points=analyses,
        scaling_residuals=[record(z) for z in scaling],
        reference_factorization_residual=record(factor_residual),
        domains="Actual s is the exact difference of saved binary64 words; s/t is rational and is not claimed to be a realizable model update.",
        scope="Saved smooth reference linear geometry only; no actual q+ upper bound or new endpoint claim.")

INPUTS = [{"seed":7103,"k":4,"weak":{"path":"/home/qian-qi/.cache/ndu-hard-mac-s3-runtime-282018167c22-v1/frozen_v1/fixed_directions/CERTIFICATE_7103.json","bytes":63771,"sha256":"d52706813dbaa7eda8a399ba200421b64bb8828bb5a03f39084d6285d6ece3e0"},"slot":{"path":"/home/qian-qi/.cache/ndu-hard-mac-strict-endpoint-runtime-282018167c22-v2/frozen_v1/fixed_directions/CANDIDATE_7103_4.json","bytes":26102,"sha256":"f77a0037ff0411644f669463a60529618f6195e99f06948e715f5e6857e735bc"}},{"seed":8207,"k":5,"weak":{"path":"/home/qian-qi/.cache/ndu-hard-mac-s3-runtime-282018167c22-v1/frozen_v1/fixed_directions/CERTIFICATE_8207.json","bytes":62059,"sha256":"04a8f424a86934dbadd2e03d205da543b46f9b60c20283264a3ca1f39b77cbf5"},"slot":{"path":"/home/qian-qi/.cache/ndu-hard-mac-strict-endpoint-runtime-282018167c22-v2/frozen_v1/fixed_directions/CANDIDATE_8207_5.json","bytes":35092,"sha256":"7e06f280f77d293b402c1692b4f00fd1559a7a662753d1ccd83ed6ee59ee949d"}},{"seed":9301,"k":4,"weak":{"path":"/home/qian-qi/.cache/ndu-hard-mac-s3-runtime-282018167c22-v1/frozen_v1/fixed_directions/CERTIFICATE_9301.json","bytes":63808,"sha256":"13e2f0664e322c295cc4987e7d8bd721c31e1e85d1dfddd2c4d4dd6a4a05e2e7"},"slot":{"path":"/home/qian-qi/.cache/ndu-hard-mac-strict-endpoint-runtime-282018167c22-v2/frozen_v1/fixed_directions/CANDIDATE_9301_4.json","bytes":26033,"sha256":"ca49cbec57640db62c51e8aee5554b7aef5325924183a1e4bf15c6d0d3b38609"}}]

def run():
    work, reads, complete, failure = Arithmetic(), [], False, None
    originals, results = {}, []
    try:
        need(__debug__ and len(INPUTS) == 3, "fixed_nonoptimized_three_seed_diagnostic")
        for row in INPUTS:
            raw = {}
            for role in ("weak", "slot"):
                binding = row[role]
                expected = {k: binding[k] for k in ("bytes", "sha256")}
                raw[role] = read(binding["path"], expected, work, reads)
                originals[binding["path"]] = (raw[role], expected)
            old, slot = (json.loads(raw[role], object_pairs_hook=unique) for role in ("weak", "slot"))
            need(old["seed"] == slot["seed"] == row["seed"] and slot["k"] == row["k"], "fixed_input_pair")
            results.append(one(old, slot, {k: row["weak"][k] for k in ("bytes", "sha256")}, work))
        for path, (raw, expected) in originals.items():
            need(read(path, expected, work, reads) == raw, "original_bytes_unchanged")
        work.guard()
        complete = True
    except BaseException as error:
        failure = dict(type=type(error).__name__, message=str(error)[:2000])
    return dict(schema="hepta.root-reference.dual-budget-diagnostic.v1", complete=complete,
        failure=failure, seeds=results, original_reads=reads, expected_seeds=[7103,8207,9301],
        all_original_bytes_unchanged=complete, checked_fraction_results=work.checks,
        maximum_returned_fraction_bits=work.maximum_bits, fraction_bit_cap=BITS,
        checked_fraction_result_cap=CHECKS, work_wall_cap_seconds=SECONDS,
        cpu_ns=time.process_time_ns()-work.cpu, wall_ns=int((time.monotonic()-work.started)*1e9),
        arithmetic_scope="Counts explicitly checked Fraction results, not comparisons, GCDs, every Python operation, or CPU instructions.",
        new_LP_solves=0, new_gradients=0, new_model_calls=0, new_exp_log_calls=0,
        original_solver_or_slot_verifier_imports=0, actual_endpoint_selection_reexecuted=False,
        actual_qplus_optimality_or_global_NDU_improvement_claimed=False)


if __name__ == "__main__":
    final_started = time.monotonic()
    result = run()
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    need(len(raw) <= 1048576, "diagnostic_output_cap")
    need(sys.stdout.buffer.write(raw) == len(raw), "complete_diagnostic_stdout")
    sys.stdout.buffer.flush()
    raise SystemExit(0 if result["complete"] and time.monotonic()-final_started < 55 else 1)
