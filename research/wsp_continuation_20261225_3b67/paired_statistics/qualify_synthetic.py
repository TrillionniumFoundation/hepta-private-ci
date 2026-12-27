"""Deterministic synthetic-component qualification; never evaluates a real policy."""
import argparse
import copy
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import types

D = "teacher_occupancy_direct__budget_bias"
A = "teacher_occupancy_adam__budget_bias"
LABELS = ("e6", "zero159", D, A)
LAWS = ("learned", "independent")
COHORTS = ("iid", "ood", "pooled")
COMPARISONS = ((D, "e6"), (D, "zero159"), (A, "e6"), (A, "zero159"), (D, A))
GROUPS = tuple((law, candidate, parent) for law in LAWS for candidate, parent in COMPARISONS)
SCALE = 1 << 32


def need(value, code):
    if not value:
        raise ValueError(code)


def sha(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_bound(path, pin, maximum):
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "READ_REGULAR_SINGLE_LINK")
        need(before.st_size <= maximum, "READ_SIZE")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(maximum + 1)
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
             == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "READ_CHANGED")
    finally:
        os.close(fd)
    need(len(raw) <= maximum, "READ_LIMIT")
    if pin is not None:
        need((len(raw), hashlib.sha256(raw).hexdigest()) == tuple(pin), "READ_PIN")
    return raw


def emit(path, value, *, exclusive=True):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= 12 << 20, "OUTPUT_FILE_LIMIT")
    with path.open("xb" if exclusive else "wb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    return sha(raw)


def module_from(raw, filename):
    module = types.ModuleType("_paired_qualification_target")
    module.__file__ = str(filename)
    exec(compile(raw, str(filename), "exec"), module.__dict__)
    return module


def reject(call, expected):
    try:
        call()
    except ValueError as error:
        need(str(error) == expected, "REFUSAL_CODE:" + repr((expected, str(error))))
        return expected
    raise ValueError("EXPECTED_REFUSAL:" + expected)


def exact_pmf(record, law, label):
    return tuple((-Fraction(reward), Fraction(mass))
                 for reward, mass in record["laws"][law][label]["payoff"])


def exact_functional(pmf, thresholds):
    """Independent sorted-tail Fraction sweep over an already saved PMF."""
    atoms = sorted(pmf, reverse=True)
    requested = sorted(enumerate(thresholds), key=lambda x: x[1], reverse=True)
    result = [None] * len(thresholds)
    mass = weighted = Fraction()
    cursor = 0
    for index, threshold in requested:
        while cursor < len(atoms) and atoms[cursor][0] > threshold:
            loss, weight = atoms[cursor]
            mass += weight
            weighted += loss * weight
            cursor += 1
        result[index] = threshold + 20 * (weighted - threshold * mass)
    return tuple(result)


def exact_world(record, cohort, grids, etas):
    parents = {(law, parent): exact_functional(exact_pmf(record, law, parent), grids[cohort])
               for law in LAWS for parent in ("e6", "zero159", A)}
    candidates = {(law, candidate): exact_functional(
        exact_pmf(record, law, candidate), (etas[cohort, law, candidate],))[0]
        for law in LAWS for candidate in (D, A)}
    result = []
    for law, candidate, parent in GROUPS:
        result.extend(value - candidates[law, candidate] for value in parents[law, parent])
        result.append(Fraction(record["laws"][law][candidate]["mean"])
                      - Fraction(record["laws"][law][parent]["mean"]))
        result.append(Fraction(record["laws"][law][parent]["calls"])
                      - Fraction(record["laws"][law][candidate]["calls"]))
    return tuple(result)


def scaled_words(low, high):
    a, b = float(low).as_integer_ratio()
    c, d = float(high).as_integer_ratio()
    return a * SCALE // b, -((-c * SCALE) // d)


def root_upper(value):
    need(value >= 0, "ROOT_ARGUMENT")
    ceiling = -((-(value.numerator << 160)) // value.denominator)
    root = math.isqrt(ceiling)
    root += root * root < ceiling
    answer = Fraction(root, 1 << 80)
    need(answer * answer >= value, "ROOT_OUTWARD")
    need(root == 0 or Fraction(root - 1, 1 << 80) ** 2 < value, "ROOT_MINIMAL")
    return answer


def independent_lower(mean, variance, width, count):
    return mean - root_upper(28 * variance / count) - 98 * width / (3 * (count - 1))


def timeout(signum, frame):
    raise TimeoutError("FROZEN_RESOURCE_LIMIT")


def decode_record(raw, descriptor, pair_id, cohort):
    # Byte cap and binding precede JSON and rational parsing.
    need(len(raw) <= 262144, "RAW_RECORD_SIZE")
    need(descriptor["pair_id"] == pair_id and descriptor["cohort"] == cohort, "PAIR_SOURCE_BINDING")
    need(sha(raw) == descriptor["identity"], "RAW_RECORD_IDENTITY")
    record = json.loads(raw)
    need(record["index"] == descriptor["record_index"]
         and record["split"] == cohort
         and record["name"] == descriptor["record_name"], "RECORD_SOURCE_MAPPING")
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("protocol")
    parser.add_argument("output")
    args = parser.parse_args()
    start_wall, start_cpu = time.monotonic(), time.process_time()
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                      NUMEXPR_NUM_THREADS="1")
    resource.setrlimit(resource.RLIMIT_CPU, (60, 65))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    signal.signal(signal.SIGXCPU, timeout)
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(90)
    root = Path(__file__).resolve().parent
    output = Path(args.output)
    output.mkdir(exist_ok=False)
    result = {"schema": "hepta.paired-statistics.synthetic-component-result.v1",
              "completed": False, "phase": "source_binding", "processed_pairs": 0,
              "current_population_qualification": False, "production_adoption": False,
              "original_512_world_replay": False, "new_entropy": 0, "new_worlds": 0,
              "new_model_calls": 0, "new_model_policy_PMFS": 0, "new_training_steps": 0,
              "real_PMF_capacity_measurement": False,
              "observed_rlimits": {name: list(resource.getrlimit(which)) for name, which in
                  (("CPU", resource.RLIMIT_CPU), ("AS", resource.RLIMIT_AS), ("FSIZE", resource.RLIMIT_FSIZE))}}
    status = 1
    try:
        protocol_raw = read_bound(args.protocol, None, 65536)
        protocol = json.loads(protocol_raw)
        need(protocol["schema"] == "hepta.paired-statistics.synthetic-component-protocol.v1", "PROTOCOL_SCHEMA")
        need(protocol["pairs"] == 8 and protocol["fixture_records"] == 16
             and protocol["synthetic_distribution_descriptors"] == 128, "PROTOCOL_COUNTS")
        need(protocol["family_size"] == 15150 and protocol["confidence_failure_alpha"] == "1/20"
             and protocol["CVaR_tail_mass"] == "1/20" and protocol["log_upper"] == "14"
             and protocol["grid_penalty"] == "1/274877906944", "PROTOCOL_CONSTANTS")
        need(protocol["limits"] == {"CPU_soft_seconds": 60, "CPU_hard_seconds": 65,
             "address_space_bytes": 2 << 30, "requested_MemoryMax_bytes": 512 << 20,
             "file_size_bytes": 16 << 20, "alarm_seconds": 90, "outer_seconds": 120,
             "threads": 1, "nice": 19}, "PROTOCOL_LIMITS")
        before = {"protocol": sha(protocol_raw)}
        paths = {"protocol": Path(args.protocol)}
        for name in ("qualify_synthetic.py", "pair_gate.py"):
            entry = protocol["source_files"][name]
            raw = read_bound(root / name, (entry["bytes"], entry["sha256"]), 65536)
            before[name], paths[name] = sha(raw), root / name
            if name == "pair_gate.py":
                gate_raw = raw
        target = module_from(gate_raw, root / "pair_gate.py")
        subject = target.PairedPopulationStatistics(root, expected_pairs=8,
                                                    evidence_scope="synthetic-component-qualification")
        for name, raw in subject._raw.items():
            before[name], paths[name] = sha(raw), root / name
        need(protocol["numeric_input_pins"] == {name: sha(raw) for name, raw in subject._raw.items()},
             "PROTOCOL_NUMERIC_INPUTS")
        manifest_pin = protocol["fixture_manifest"]
        manifest_raw = read_bound(root / "fixtures/MANIFEST.json",
                                 (manifest_pin["bytes"], manifest_pin["sha256"]), 65536)
        before["fixture_manifest"], paths["fixture_manifest"] = sha(manifest_raw), root / "fixtures/MANIFEST.json"
        manifest = json.loads(manifest_raw)
        need(manifest["schema"] == "hepta.paired-statistics.synthetic-fixtures.v1"
             and manifest["real_worlds"] == 0 and manifest["independence_claim"] is False
             and len(manifest["pairs"]) == 8, "SYNTHETIC_MANIFEST")
        records, record_raw = {}, {}
        indices = []
        for pair_id, pair in enumerate(manifest["pairs"]):
            need(pair["pair_id"] == pair_id, "FROZEN_PAIR_ORDER")
            for cohort in ("iid", "ood"):
                desc = pair[cohort]
                name = desc["file"]
                relative = Path(name)
                need(not relative.is_absolute() and ".." not in relative.parts
                     and name.startswith("fixtures/"), "FIXTURE_PATH")
                raw = read_bound(root / name, (desc["identity"]["bytes"], desc["identity"]["sha256"]), 262144)
                record = decode_record(raw, desc, pair_id, cohort)
                records[pair_id, cohort], record_raw[pair_id, cohort] = record, raw
                before[name], paths[name] = sha(raw), root / name
                indices.append(record["index"])
        need(sorted(indices) == list(range(16)) and len(before) == 27, "COMPLETE_FROZEN_RECORD_MAPPING")
        result["inputs_before"] = before
        result["pair_source_mapping"] = manifest["pairs"]
        result["runtime"] = {"python": sys.version, "numpy": subject.np.__version__,
                             "byteorder": sys.byteorder, "torch_imported": "torch" in sys.modules}
        need(sys.byteorder == "little" and "torch" not in sys.modules, "NUMERIC_RUNTIME")
        emit(output / "PROGRESS.json", result)
        grids = {c: tuple(map(Fraction, json.loads(subject._raw["design_source/SOURCE_GRIDS.public.json"])[c]["thresholds"]))
                 for c in COHORTS}
        reference = json.loads(subject._raw["design_source/RESULT.public.json"])
        etas = {(x["cohort"], x["law"], x["label"]): Fraction(x["eta"]) for x in reference["thresholds"]}
        metadata = {}
        for cohort in COHORTS:
            fields = []
            for law, candidate, parent in GROUPS:
                fields.extend((law, candidate, parent, "risk_functional", g, etas[cohort, law, candidate])
                              for g in grids[cohort])
                fields.extend(((law, candidate, parent, "mean", None, None),
                               (law, candidate, parent, "calls", None, None)))
            metadata[cohort] = tuple(fields)
            need(subject.coordinate_metadata(cohort) == tuple(fields), "INDEPENDENT_COORDINATES")
        need(sum(map(len, metadata.values())) == 15150, "ALL_COORDINATES")
        first = manifest["pairs"][0]
        guards = [reject(subject.report, "COMPLETE_PAIR_IDS_REQUIRED")]
        guards.append(reject(lambda: decode_record(b"x" * 262145, first["iid"], 0, "iid"), "RAW_RECORD_SIZE"))
        guards.append(reject(lambda: decode_record(b"{}\n", first["iid"], 0, "iid"), "RAW_RECORD_IDENTITY"))
        guards.append(reject(lambda: decode_record(record_raw[0, "iid"], first["iid"], 1, "iid"), "PAIR_SOURCE_BINDING"))
        guards.append(reject(lambda: subject.pair_bounds(records[0, "ood"], records[0, "iid"]), "RECORD_SPLIT"))
        bad = copy.deepcopy(records[0, "iid"])
        bad["laws"]["learned"]["e6"]["payoff"][0][1] = "2"
        guards.append(reject(lambda: subject.pair_bounds(bad, records[0, "ood"]), "WORLD_SUPPORT"))
        detached = subject.binding
        detached["expected_pairs"] = 1
        detached["pins"]["numeric_core/alphabet.py"]["sha256"] = "0" * 64
        need(subject.binding["expected_pairs"] == 8
             and subject.binding["pins"]["numeric_core/alphabet.py"]["sha256"] != "0" * 64,
             "DETACHED_BINDING")
        guards.append("DETACHED_BINDING")
        altered = output / "altered_source.fixture"
        altered.write_bytes(b"qualification-only altered source fixture\n")
        guards.append(reject(lambda: target.checked_bytes(altered, target.PINS["numeric_core/alphabet.py"]),
                             "INPUT_IDENTITY"))
        integers = {c: {"L": [0] * len(metadata[c]), "U": [0] * len(metadata[c]),
                        "T": [0] * len(metadata[c])} for c in COHORTS}
        enclosure_checks = square_checks = 0
        cross_examples = {}
        result["phase"] = "synthetic_pair_statistics"
        for pair_id in range(8):
            pair = manifest["pairs"][pair_id]
            iid = decode_record(record_raw[pair_id, "iid"], pair["iid"], pair_id, "iid")
            ood = decode_record(record_raw[pair_id, "ood"], pair["ood"], pair_id, "ood")
            bounds = subject.accumulate_pair(pair_id, iid, ood)
            left, right = exact_world(iid, "pooled", grids, etas), exact_world(ood, "pooled", grids, etas)
            oracle = {"iid": exact_world(iid, "iid", grids, etas),
                      "ood": exact_world(ood, "ood", grids, etas),
                      "pooled": tuple((x + y) / 2 for x, y in zip(left, right, strict=True))}
            for c in COHORTS:
                low, high = bounds[c]
                for j, (lo, hi) in enumerate(zip(low, high, strict=True)):
                    value = oracle[c][j]
                    need(Fraction(float(lo)) <= value <= Fraction(float(hi)), "EXACT_FUNCTIONAL_ENCLOSURE")
                    lword, uword = scaled_words(lo, hi)
                    square = max(abs(lword), abs(uword)) ** 2
                    need(Fraction(square, SCALE ** 2) >= value ** 2, "EXACT_PAIR_SQUARE_ENCLOSURE")
                    integers[c]["L"][j] += lword
                    integers[c]["U"][j] += uword
                    integers[c]["T"][j] += square
                    enclosure_checks += 1
                    square_checks += 1
                    if c == "pooled":
                        law, candidate, parent, metric, g, eta = metadata[c][j]
                        if candidate == D and parent == A and left[j] != right[j] and metric not in cross_examples:
                            wrong_average = (left[j] ** 2 + right[j] ** 2) / 2
                            need(wrong_average - value ** 2 == (left[j] - right[j]) ** 2 / 4,
                                 "EXPLICIT_CROSS_TERM_IDENTITY")
                            cross_examples[metric] = {"pair_id": pair_id, "coordinate": j,
                                "left": str(left[j]), "right": str(right[j]), "actual_pair_square": str(value ** 2),
                                "incorrect_average_of_squares": str(wrong_average)}
            result["processed_pairs"] = pair_id + 1
            emit(output / "PROGRESS.json", result, exclusive=False)
        need(enclosure_checks == square_checks == 8 * 15150, "EXACT_CHECK_COUNTS")
        need(set(cross_examples) == {"risk_functional", "mean", "calls"}, "D_A_CROSS_TERM_WITNESSES")
        report = subject.report()
        scalar_checks = word_checks = 0
        independent_bounds = {}
        for c in COHORTS:
            moment = subject.moments[c]
            need(moment.count == 8, "PAIR_COUNT")
            maximum = Fraction(protocol["source_loss_upper"][c])
            need(maximum == subject.upper[c], "SOURCE_UPPER_BINDING")
            independent_bounds[c] = []
            for j, descriptor in enumerate(metadata[c]):
                L, U, T = (integers[c][name][j] for name in ("L", "U", "T"))
                need(int(moment.lower_sum[j]) == L and int(moment.upper_sum[j]) == U
                     and ((int(moment.square_high[j]) << 64) | int(moment.square_low[j])) == T,
                     "INDEPENDENT_MOMENT_WORDS")
                word_checks += 1
                minimum = 0 if L <= 0 <= U else min(L * L, U * U)
                mean = Fraction(L, 8 * SCALE)
                variance = Fraction(8 * T - minimum, 8 * 7 * SCALE ** 2)
                need(moment.scalar(j) == (mean, variance), "INDEPENDENT_MOMENT_SCALAR")
                scalar_checks += 1
                law, candidate, parent, metric, threshold, eta = descriptor
                if metric == "risk_functional":
                    width = 20 * (max(maximum - threshold, 0) + max(maximum - eta, 0))
                else:
                    width = 2 * (maximum + 1) if metric == "mean" else Fraction(12)
                need(width == subject.widths[c][j], "SOURCE_COORDINATE_WIDTH")
                independent_bounds[c].append(independent_lower(mean, variance, width, 8))
        expected_rows = []
        for c in COHORTS:
            block = len(grids[c]) + 2
            for group_index, (law, candidate, parent) in enumerate(GROUPS):
                values = independent_bounds[c][group_index * block:(group_index + 1) * block]
                index = min(range(block - 2), key=lambda k: values[k])
                risk = values[index] - Fraction(1, 1 << 38)
                mean, calls = values[-2:]
                objective = mean + risk / 4 + calls / 100
                expected_rows.append({
                    "cohort": c, "law": law, "candidate": candidate, "parent": parent,
                    "independent_observations": 8,
                    "candidate_fixed_eta": str(etas[c, law, candidate]),
                    "risk_bottleneck_grid_eta": str(grids[c][index]),
                    "lower_bounds": {key: str(value) for key, value in
                                    (("mean", mean), ("risk", risk), ("calls", calls), ("J", objective))},
                    "finite_sample_inequalities_pass": mean >= 0 and risk >= 0 and calls >= 0 and objective > 0})
        need(report["summaries"] == expected_rows and len(expected_rows) == 30, "ALL_30_REPORT_ROWS")
        need(scalar_checks == word_checks == 15150, "ALL_MOMENT_COORDINATES")
        guards.append(reject(lambda: subject.accumulate_pair(0, records[0, "iid"], records[0, "ood"]), "PAIR_ID"))
        guards.append(reject(subject.report, "POISONED_STATISTICS"))
        need(len(guards) == 10, "GUARD_COUNT")
        after = {}
        for name, pin in before.items():
            raw = read_bound(paths[name], (pin["bytes"], pin["sha256"]), 1 << 20)
            after[name] = sha(raw)
        need(after == before and len(after) == 27, "ALL_INPUTS_BEFORE_AFTER")
        result["moments_file"] = emit(output / "MOMENTS.json", {c: subject.moments[c].record() for c in COHORTS})
        result["numerical_report_file"] = emit(output / "SYNTHETIC_NUMERICAL_REPORT.json", report)
        result.update(completed=True, phase="complete", numerical_pairs=8, synthetic_records=16,
                      synthetic_distribution_descriptors=128, interval_coordinates=15150,
                      exact_functional_enclosure_checks=enclosure_checks,
                      exact_pair_square_enclosure_checks=square_checks,
                      independent_integer_moment_checks=word_checks,
                      independent_scalar_moment_checks=scalar_checks,
                      independent_report_rows=30, refusal_and_binding_checks=guards,
                      D_A_cross_term_witnesses=cross_examples, inputs_after=after,
                      inputs_before_after_equal=True, independence_claim=False,
                      statistical_output_interpretation="algebraic implementation fixture only; no population inference")
        status = 0
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        result["CPU_seconds"] = time.process_time() - start_cpu
        result["wall_seconds"] = time.monotonic() - start_wall
        result["maximum_RSS_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["exit_code"] = status
        result["torch_imported_at_end"] = "torch" in sys.modules
        emit(output / "RESULT.json", result)
    print(json.dumps({key: result.get(key) for key in
                      ("completed", "phase", "processed_pairs", "CPU_seconds", "wall_seconds", "error")}))
    return status


if __name__ == "__main__":
    sys.exit(main())
