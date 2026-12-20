"""Read-only exact diagnostic of one saved finite proxy model and first dual.
No producer import, optimizer, VJP, model, NDU inverse or codec execution.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
from fractions import Fraction as F

BASE = "/workspace/library-files/.scratch/hepta-private-ci-722d298732ac"
DIRECTORY = BASE + "/full_theta_phase1_projection_diagnostic_v1"
PROPOSAL_SHA = "89d15b74cd0de4dbd34f3164c68090063bca950422dd7423064bfc4f3b27c4de"
PROPOSAL_BYTES = 804612
PRODUCER_SHA = "d7906e41f7392871688d0410bcb5a3d97f0fc95c6f53c6c141bd883f381888f6"
PRODUCER_BYTES = 19234
BUDGET = {"work_cpu_seconds": 6, "work_wall_seconds": 10,
          "publication_cpu_seconds": 8, "publication_wall_seconds": 14,
          "rlimit_cpu_soft": 8, "rlimit_cpu_hard": 9,
          "address_space_bytes": 268435456, "single_output_bytes": 1048576,
          "total_output_bytes": 4194304, "stdin_bytes": 16384,
          "source_read_cap": 2097152, "integer_sqrt_grid_bits": 80,
          "maximum_checks": 500000}
START = time.monotonic()
CPU0 = resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime
COUNTS = {"checks": 0, "stored_f64_words": 0, "rne_neighbor_words": 0,
          "rational_dot_products": 0, "row_max_comparisons": 0,
          "integer_sqrt_calls": 0, "producer_imports": 0, "solver_calls": 0,
          "models": 0, "VJP": 0, "codec": 0, "NDU_inverse": 0}
PROGRESS = {"stage": "prepared"}
READS = []


class Limited(Exception):
    pass


def cpu():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime + r.ru_stime - CPU0


def check():
    if cpu() > BUDGET["work_cpu_seconds"] or time.monotonic() - START > BUDGET["work_wall_seconds"]:
        raise Limited("work budget")


def need(value, why):
    COUNTS["checks"] += 1
    if COUNTS["checks"] > BUDGET["maximum_checks"]:
        raise Limited("check count")
    if not value:
        raise ValueError(why)


def alarm(_number, _frame):
    raise Limited("publication deadline")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pair(v):
    v = F(v)
    return [str(v.numerator), str(v.denominator)]


def rat(v):
    need(type(v) is list and len(v) == 2 and all(type(x) is str for x in v), "rational pair")
    need(all(str(int(x)) == x for x in v) and int(v[1]) > 0, "canonical rational integers")
    return F(int(v[0]), int(v[1]))


def parse(raw):
    def unique(items):
        out = {}
        for k, v in items:
            need(k not in out, "duplicate JSON key")
            out[k] = v
        return out
    def bad(value):
        raise ValueError("nonfinite JSON " + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=bad)


def read_pin(pin):
    p = Path(pin["path"])
    need(p.is_absolute() and p.resolve() == p and stat.S_ISREG(p.lstat().st_mode), "regular exact source path")
    st = p.stat()
    need(st.st_size == pin["bytes"] <= BUDGET["source_read_cap"], "pinned bounded file")
    raw = p.read_bytes()
    after = p.stat()
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "complete source bytes")
    need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), "stable source")
    READS.append(pin)
    return raw


def value_of_bits(bits):
    sign = -1 if bits >> 63 else 1
    exponent, mantissa = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    need(exponent != 2047, "finite binary64")
    if exponent:
        mantissa += 1 << 52
        power = exponent - 1023 - 52
    else:
        power = -1074
    return F(sign * mantissa * (1 << power), 1) if power >= 0 else F(sign * mantissa, 1 << -power)


def words(encoded, length):
    need(type(encoded) is str and len(encoded) == 16 * length, "complete F64 hex")
    raw = bytes.fromhex(encoded)
    need(raw.hex() == encoded, "canonical little endian hex")
    COUNTS["stored_f64_words"] += length
    return [value_of_bits(int.from_bytes(raw[i:i + 8], "little")) for i in range(0, len(raw), 8)]


def deficit_rne(exact, encoded, represented):
    bits = int.from_bytes(bytes.fromhex(encoded), "little")
    if exact == 0:
        need(bits == 0 and represented == 0, "exact zero deficit")
        return
    need(0 < exact <= 1 and 0 < represented <= 1 and bits >> 63 == 0, "positive retained deficit")
    before, after = value_of_bits(bits - 1), value_of_bits(bits + 1)
    COUNTS["rne_neighbor_words"] += 2
    low, high = (before + represented) / 2, (represented + after) / 2
    even = bits % 2 == 0
    need((low < exact < high) or (even and exact in (low, high)), "independent exact ties-even deficit")


def dot(a, b):
    need(len(a) == len(b), "dot dimensions")
    COUNTS["rational_dot_products"] += len(a)
    return sum((x * y for x, y in zip(a, b)), F(0))

def rebuild(proposal):
    need(proposal["schema"] == "bounded-shared-quality-restoration-proposal.v1"
         and proposal["one_round_only"] is True, "original fixed proposal identity")
    basis, model, solver = proposal["basis"], proposal["model"], proposal["solver"]
    need(basis["rows"] == 48 and basis["parameter_words"] == 827123
         and basis["blocks"] == 202 and basis["last_block_words"] == 3827,
         "unchanged saved numerical matrix provenance")
    unique_flat = words(basis["unique_coefficient_matrix_f64_hex"], 2304)
    unique = [unique_flat[i * 48:(i + 1) * 48] for i in range(48)]
    stored_flat = words(model["rows_f64_hex"], 291 * 97)
    stored = [stored_flat[i * 97:(i + 1) * 97] for i in range(291)]
    rhs = words(model["rhs_f64_hex"], 291)
    start = words(model["start_f64_hex"], 97)
    need(len(model["scientific_quality_rows"]) == 96 and len(model["row_labels"]) == 291,
         "all saved rows retained")
    quality, deficits, evidence = [], [], []
    laws = ("continuous_q", "fine64_q", "legacy_hamilton16")
    for j, row in enumerate(model["scientific_quality_rows"]):
        check()
        law, within = divmod(j, 32)
        context, mode = divmod(within, 4)
        index = None if mode == 0 else 6 * context + 2 * (mode - 1) + int(law == 2)
        need((row["ordinal"], row["law"], row["context"], row["modality"], row["unique_gradient_row"]) ==
             (j, laws[law], context, mode, index), "complete original matrix row mapping")
        q0, kappa = rat(row["baseline_quality"]), rat(row["kappa"])
        need(0 <= q0 <= 1 and 0 <= kappa <= 1, "saved calibration range")
        target = max(q0, kappa)
        exact = target - q0
        need(rat(row["joint_target"]) == target and rat(row["exact_target_deficit"]) == exact,
             "unchanged saved calibration formula")
        value = words(row["represented_deficit_f64_hex"], 1)[0]
        deficit_rne(exact, row["represented_deficit_f64_hex"], value)
        if mode == 0:
            need(q0 == kappa == 1, "original text equality")
        a = [F(0)] * 48 if index is None else list(unique[index])
        quality.append(a)
        deficits.append(value)
        radius = max(abs(x) for x in a)
        COUNTS["row_max_comparisons"] += 48
        evidence.append({"ordinal": j, "law": laws[law], "context": context, "modality": mode,
                         "deficit": pair(value), "row_linf": pair(radius),
                         "single_row_lower": pair(value - radius)})
    rows, right, labels = [], [], []
    for j, a in enumerate(quality):
        rows.append(a + [-v for v in a] + [F(1)])
        right.append(deficits[j])
        labels.append(["quality_elastic", j])
    for j, a in enumerate(quality):
        rows.append(a + [-v for v in a] + [F(0)])
        right.append(F(0))
        labels.append(["baseline_nonregression", j])
    for j in range(96):
        row = [F(0)] * 97
        row[j] = F(1)
        rows.append(row)
        right.append(F(0))
        labels.append(["nonnegative_coefficient_part", j])
    rows.append([F(-1)] * 96 + [F(0)])
    right.append(F(-1))
    labels.append(["coefficient_l1", 0])
    t0 = max(deficits)
    for sign, bound, label in ((1, F(0), "t_nonnegative"), (-1, -t0, "t_upper")):
        rows.append([F(0)] * 96 + [F(sign)])
        right.append(bound)
        labels.append([label, 0])
    need(rows == stored and right == rhs and labels == model["row_labels"],
         "every original 291 by 97 constraint exactly reconstructed")
    need(start == [F(0)] * 96 + [t0] and 0 < t0 <= 1, "exact feasible elastic anchor")
    need(sum(x > 0 for x in deficits) == 32, "original fixed positive deficit count")
    need(solver["outer_steps"] == solver["sweeps_each"] == 16
         and solver["row_visits"] == 74496 and len(solver["steps"]) == 16, "original finite menu retained")
    first = solver["steps"][0]
    need(first["outer"] == 0 and first["global_solution_claimed"] is False, "first dual only, no menu selection")
    dual = words(first["dual_f64_hex"], 291)
    iterate = words(first["iterate_f64_hex"], 97)
    need(all(x >= 0 for x in dual), "all original dual coordinates exactly nonnegative")
    return rows, rhs, start, dual, iterate, evidence


def sqrt_upper(value):
    need(value >= 0, "nonnegative squared distance bound")
    scaled_numerator = value.numerator << 160
    integer = (scaled_numerator + value.denominator - 1) // value.denominator
    root = math.isqrt(integer)
    COUNTS["integer_sqrt_calls"] += 1
    if root * root < integer:
        root += 1
    upper = F(root, 1 << 80)
    need(upper * upper >= value, "exact rational square upper")
    need((root == 0 and value == 0) or
         (root > 0 and F(root - 1, 1 << 80) ** 2 < value), "least Q80 grid upper")
    return upper

def diagnose(spec):
    need(spec["schema"] == "saved-proxy-first-dual-diagnostic.v1" and spec["budget"] == BUDGET,
         "frozen diagnostic and resource menu")
    need(spec["output_directory"] == DIRECTORY + "/actual_one", "new unique output namespace")
    need(spec["source"]["path"] == str(Path(__file__).resolve()), "exact checker source")
    need(spec["proposal"]["path"] == BASE + "/full_theta_phase1_restoration_v1/actual_one/FINITE_PROPOSAL.json"
         and spec["proposal"]["sha256"] == PROPOSAL_SHA
         and spec["proposal"]["bytes"] == PROPOSAL_BYTES, "exact original saved proposal")
    need(spec["producer_source"]["path"] == BASE + "/full_theta_phase1_restoration_v1/finite_restoration.py"
         and spec["producer_source"]["sha256"] == PRODUCER_SHA
         and spec["producer_source"]["bytes"] == PRODUCER_BYTES, "original producer source identity only")
    read_pin(spec["source"])
    read_pin(spec["producer_source"])
    raw = read_pin(spec["proposal"])
    PROGRESS["stage"] = "full_saved_model_reconstruction"
    rows, rhs, anchor, dual, first, evidence = rebuild(parse(raw))
    eta, t0 = F(1, 8), anchor[-1]
    y = list(anchor)
    y[-1] -= eta
    transpose = []
    for j in range(97):
        check()
        transpose.append(dot([row[j] for row in rows], dual))
    PROGRESS["stage"] = "exact_projection_dual"
    gy, ga, gf = [], [], []
    for row in rows:
        check()
        gy.append(dot(row, y))
        ga.append(dot(row, anchor))
        gf.append(dot(row, first))
    need(all(a >= b for a, b in zip(ga, rhs)), "exact feasible anchor for dual bound")
    residual = [a - b for a, b in zip(gf, rhs)]
    linear = dot(dual, [rhs_i - gy_i for rhs_i, gy_i in zip(rhs, gy)])
    square = dot(transpose, transpose)
    dual_lower = linear - square / 2
    delta = [a - b for a, b in zip(anchor, y)]
    primal_upper = dot(delta, delta) / 2
    need(primal_upper == eta * eta / 2, "projection objective at fixed anchor")
    gap = primal_upper - dual_lower
    need(gap >= 0, "weak duality with genuinely feasible primal point")
    distance_upper = sqrt_upper(2 * gap)
    row_lower = max([F(0)] + [rat(row["single_row_lower"]) for row in evidence])
    dual_model_lower = t0 - 17 * distance_upper
    lower = max(F(0), row_lower, dual_model_lower)
    need(lower <= t0, "saved linear-model objective bracket")
    need(COUNTS["stored_f64_words"] == 31403 and COUNTS["rne_neighbor_words"] == 64
         and COUNTS["rational_dot_products"] == 113393
         and COUNTS["row_max_comparisons"] == 4608 and COUNTS["integer_sqrt_calls"] == 1,
         "whole fixed arithmetic menu without search")
    for pin in (spec["source"], spec["producer_source"], spec["proposal"]):
        check()
        read_pin(pin)
    admission = {"schema": spec["schema"], "source": spec["source"], "proposal": spec["proposal"],
                 "producer_source": spec["producer_source"], "read_receipts": list(READS),
                 "source_code_imported": False, "original_source_bytes_preserved": True,
                 "matrix_is_serialized_F64_rationals_not_recomputed_neural_GtB": True}
    summary = {"rows": 291, "variables": 97, "quality_coordinates": 96, "basis_directions": 48,
               "exact_original_unit_t0": pair(t0), "row_bounds": evidence,
               "single_row_lower": pair(row_lower),
               "original_first_iterate_feasible": all(x >= 0 for x in residual),
               "original_first_iterate_minimum_residual": pair(min(residual)),
               "original_first_iterate_t": pair(first[-1])}

    certificate = {"schema": "exact-first-saved-projection-dual-bound.v1",
                   "dual_index": 0, "eta": pair(eta), "anchor": [pair(v) for v in anchor],
                   "mathematical_y": [pair(v) for v in y], "nonnegative_dual": [pair(v) for v in dual],
                   "Gt_lambda": [pair(v) for v in transpose], "linear_term": pair(linear),
                   "square_term": pair(square), "dual_lower": pair(dual_lower),
                   "primal_upper": pair(primal_upper), "projection_gap": pair(gap),
                   "distance_squared_upper": pair(2 * gap), "distance_Q80_upper": pair(distance_upper),
                   "diameter_bound": pair(F(2)), "linear_objective_gap_factor": pair(F(17)),
                   "dual_derived_model_lower": pair(dual_model_lower),
                   "full_saved_model_minimum_t_interval": [pair(lower), pair(t0)],
                   "projection_point_computed": False, "optimizer_or_model_executed": False}
    result = {"schema": "saved-proxy-first-dual-diagnostic-result.v1",
              "status": "COMPLETE_SAVED_MODEL_FIRST_DUAL_DIAGNOSTIC", "normal": True,
              "saved_model_minimum_t_interval": [pair(lower), pair(t0)],
              "saved_model_zero_restoration_excluded": lower > 0,
              "counts": dict(COUNTS), "counts_are_pre_publication": True,
              "true_neural_model_infeasibility_proved": False,
              "full_2304_gradient_contractions_independently_verified": False,
              "actual_endpoint_or_NDU_bound_changed": False, "new_candidate_produced": False,
              "all_original_results_preserved": True}
    return {"ADMISSION.json": admission, "MODEL_SUMMARY.json": summary,
            "CERTIFICATE.json": certificate, "RESULT.json": result}


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def write_outputs(output, objects, normal):
    records, total = [], 0
    for name, obj in objects.items():
        raw = encoded(obj)
        need("/" not in name and len(raw) <= BUDGET["single_output_bytes"], "output name and cap")
        need(total + len(raw) <= BUDGET["total_output_bytes"] - 65536, "publication reserve")
        with (output / name).open("xb") as handle:
            handle.write(raw)
        records.append({"name": name, "bytes": len(raw), "sha256": sha(raw)})
        total += len(raw)
    manifest = {"schema": "bounded-first-dual-diagnostic-artifacts.v1", "files": records,
                "payload_bytes": total, "normal": normal, "publication_complete": True}
    raw = encoded(manifest)
    need(len(raw) <= 65536 and total + len(raw) <= BUDGET["total_output_bytes"], "manifest budget")
    with (output / "ARTIFACT_MANIFEST.json").open("xb") as handle:
        handle.write(raw)
    return len(records) + 1, total + len(raw)


def main():
    output, normal = None, False
    objects = {}
    try:
        raw_input = sys.stdin.buffer.read(BUDGET["stdin_bytes"] + 1)
        need(len(raw_input) <= BUDGET["stdin_bytes"], "input cap")
        spec = parse(raw_input)
        need(sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 12),
             "declared CPython 3.12 standard-library environment")
        need(spec["output_directory"] == DIRECTORY + "/actual_one", "exclusive output scope")
        prepared_output = Path(spec["output_directory"])
        prepared_output.mkdir(mode=0o700, exist_ok=False)
        output = prepared_output
        resource.setrlimit(resource.RLIMIT_AS, (BUDGET["address_space_bytes"], BUDGET["address_space_bytes"]))
        resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
        allowed = os.sched_getaffinity(0)
        os.sched_setaffinity(0, {min(allowed)})
        current_nice = os.getpriority(os.PRIO_PROCESS, 0)
        if current_nice < 15:
            os.nice(15 - current_nice)
        signal.signal(signal.SIGALRM, alarm)
        signal.signal(signal.SIGXCPU, alarm)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, 14 - (time.monotonic() - START)))
        sys.dont_write_bytecode = True
        objects = diagnose(spec)
        normal = True
    except Exception as error:
        objects = {"RESULT.json": {"schema": "saved-proxy-first-dual-diagnostic-result.v1",
                   "status": "UNKNOWN_INCOMPLETE_DIAGNOSTIC", "normal": False,
                   "exception_type": type(error).__name__, "exception": str(error),
                   "progress": dict(PROGRESS), "counts": dict(COUNTS),
                   "no_model_infeasibility_or_new_candidate_claim": True}}
    objects["RESOURCE.json"] = {"budget": BUDGET, "cpu_seconds": cpu(),
          "wall_seconds": time.monotonic() - START,
          "maxrss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
          "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
          "counts": dict(COUNTS), "counts_are_pre_publication": True, "ROOT_ONLY_EXECUTION": True}
    try:
        need(output is not None and output.is_dir(), "output directory exists")
        count, total = write_outputs(output, objects, normal)
        print(json.dumps({"normal": normal, "status": objects["RESULT.json"]["status"],
                          "files": count, "bytes": total, "publication_complete": True,
                          "counts": COUNTS}, sort_keys=True))
        return 0 if normal else 1
    except Exception as error:
        print(json.dumps({"normal": False, "status": "UNKNOWN_PUBLICATION_PREFIX",
                          "error": type(error).__name__ + ": " + str(error)}, sort_keys=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())




