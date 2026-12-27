"""Read saved fixed Git objects only. No project imports or candidate execution.

The arithmetic below checks retained words, costs, identities and aggregates.
It never generates a field, a control command, a trajectory or a model output.
"""
import ast
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import statistics
import struct
import traceback
import zipfile

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "canonical"
OLD = ROOT.parent / "runtime_hia_latest_hia_main_f62e010_v1" / "canonical"
OUT = ROOT / "saved_readback_v1"
RESEARCH = "research/hcsn_foundation_20261227/"
CHECKS = []
JSON_INDEX = []
NPY_INDEX = []
ARCHIVE_INDEX = []
OBJECTS = {}
ARRAYS = {}
ZIP_BYTES = {}
MAX_EXPANDED = 64 << 20
EXPANDED = 0


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(data):
    return {"bytes": len(data), "sha256": sha(data)}


def check(name, okay, **detail):
    row = {"name": name, "passed": bool(okay)}
    if detail:
        row["detail"] = detail
    CHECKS.append(row)
    if not okay:
        raise ValueError("Saved-evidence check failed: " + name)


def near(name, actual, expected, tolerance=2e-13):
    check(name, math.isfinite(actual) and math.isfinite(expected)
          and abs(actual - expected) <= tolerance,
          actual=actual, expected=expected, tolerance=tolerance)


def write(name, value):
    data = (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False,
                       allow_nan=False) + "\n").encode()
    with (OUT / name).open("xb") as f:
        f.write(data)
    return identity(data)


def pairs(items):
    out = {}
    for key, val in items:
        if key in out:
            raise ValueError("Duplicate JSON key " + key)
        out[key] = val
    return out


def json_summary(value):
    counts = {"objects": 0, "lists": 0, "scalars": 0, "max_depth": 0}
    flags = []
    def visit(v, path, depth):
        counts["max_depth"] = max(counts["max_depth"], depth)
        if isinstance(v, dict):
            counts["objects"] += 1
            for key, child in v.items():
                visit(child, path + "/" + key, depth + 1)
        elif isinstance(v, list):
            counts["lists"] += 1
            for i, child in enumerate(v):
                visit(child, path + "/" + str(i), depth + 1)
        else:
            counts["scalars"] += 1
            if isinstance(v, float) and not math.isfinite(v):
                raise ValueError("Nonfinite JSON number")
            tail = path.rsplit("/", 1)[-1]
            if tail in {"passed", "all_passed", "status", "execution_qualified",
                        "all_measured_error_gates_passed", "error_type"}:
                flags.append({"path": path, "value": v})
    visit(value, "", 0)
    counts["outcome_fields"] = flags
    return counts


def load_json(name, data):
    obj = json.loads(data, object_pairs_hook=pairs,
                     parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    OBJECTS[name] = obj
    JSON_INDEX.append({"path": name, **identity(data), **json_summary(obj)})
    return obj


def npy(name, data):
    check(name + ": NPY magic", data[:6] == b"\x93NUMPY")
    version = tuple(data[6:8])
    check(name + ": NPY version", version in ((1, 0), (2, 0), (3, 0)))
    start = 10 if version == (1, 0) else 12
    size = struct.unpack("<H" if start == 10 else "<I", data[8:start])[0]
    check(name + ": bounded NPY header", 0 < size <= 65536 and start + size <= len(data))
    header = ast.literal_eval(data[start:start + size].decode("utf-8" if version == (3, 0) else "latin1"))
    check(name + ": exact NPY header fields", set(header) == {"descr", "fortran_order", "shape"})
    shape, descr = header["shape"], header["descr"]
    check(name + ": scalar dtype and bounded shape", isinstance(descr, str)
          and isinstance(shape, tuple) and len(shape) <= 8
          and all(type(n) is int and 0 <= n <= 1000000 for n in shape))
    check(name + ": C order", header["fortran_order"] is False)
    count = math.prod(shape)
    check(name + ": no object dtype", len(descr) >= 3 and descr[1] in "fiu bUS".replace(" ", ""))
    width = int(descr[2:]) * (4 if descr[1] == "U" else 1)
    payload = data[start + size:]
    check(name + ": exact payload EOF", len(payload) == count * width)
    endian, kind = descr[0], descr[1]
    check(name + ": explicit endian", endian in ("<", "|", ">"))
    if kind == "U":
        codec = "utf-32-le" if endian == "<" else "utf-32-be"
        values = [payload[i:i + width].decode(codec).rstrip("\0") for i in range(0, len(payload), width)]
    elif kind == "S":
        values = [payload[i:i + width].rstrip(b"\0").decode("utf8") for i in range(0, len(payload), width)]
    else:
        formats = {("f", 4): "f", ("f", 8): "d", ("i", 1): "b", ("i", 2): "h",
                   ("i", 4): "i", ("i", 8): "q", ("u", 1): "B", ("u", 2): "H",
                   ("u", 4): "I", ("u", 8): "Q", ("b", 1): "?"}
        check(name + ": supported retained dtype", (kind, width) in formats)
        fmt = ("<" if endian == "|" else endian) + formats[(kind, width)]
        values = [v[0] for v in struct.iter_unpack(fmt, payload)]
    check(name + ": decoded count", len(values) == count)
    if kind == "f":
        check(name + ": finite saved words", all(math.isfinite(x) for x in values))
    result = {"shape": shape, "descr": descr, "payload": payload, "values": values}
    ARRAYS[name] = result
    info = {"path": name, **identity(data), "version": list(version), "shape": list(shape),
            "descr": descr, "fortran_order": False, "words": count,
            "payload_bytes": len(payload), "payload_sha256": sha(payload)}
    if kind in "fiub":
        info.update(nonzero=sum(x != 0 for x in values), minimum=min(values) if values else None,
                    maximum=max(values) if values else None)
    NPY_INDEX.append(info)
    return result


def archive(name, data, depth=0):
    global EXPANDED
    check(name + ": bounded archive nesting", depth <= 2)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos = z.infolist()
        check(name + ": bounded unique members", len(infos) <= 4096
              and len({i.filename for i in infos}) == len(infos))
        entries = []
        for item in infos:
            path = PurePosixPath(item.filename)
            check(name + "!" + item.filename + ": relative regular member",
                  not path.is_absolute() and ".." not in path.parts and not item.is_dir()
                  and not (item.flag_bits & 1) and item.file_size <= 8 << 20)
            EXPANDED += item.file_size
            check("global archive expansion bound", EXPANDED <= MAX_EXPANDED)
            # ZipFile.read consumes all member bytes and checks the stored CRC.
            raw = z.read(item)
            check(name + "!" + item.filename + ": complete length and CRC", len(raw) == item.file_size)
            member = name + "!" + item.filename
            ZIP_BYTES[member] = raw
            entries.append({"name": item.filename, **identity(raw), "crc32": "%08x" % item.CRC})
            if item.filename.endswith(".npy"):
                npy(member, raw)
            elif item.filename.endswith(".npz"):
                archive(member, raw, depth + 1)
            elif item.filename.endswith(".json"):
                load_json(member, raw)
            elif item.filename.endswith((".txt", ".stderr")):
                raw.decode("utf8")
        ARCHIVE_INDEX.append({"path": name, **identity(data), "members": len(entries),
                              "expanded_bytes": sum(x["bytes"] for x in entries), "entries": entries,
                              "all_CRC_and_EOF_read": True})


def j(path):
    return OBJECTS[RESEARCH + path]


def a(path):
    return ARRAYS[RESEARCH + path]


def words(path):
    return a(path)["values"]


def rows(array):
    check("matrix has rank two", len(array["shape"]) == 2)
    width = array["shape"][1]
    return [array["values"][i:i + width] for i in range(0, len(array["values"]), width)]


def local_file(path):
    path = Path(path)
    for base in (BASE, OLD):
        candidate = base / path
        if candidate.is_file():
            return candidate
    return None


def check_manifest(relative):
    m = j(relative + "/manifest.json")
    counts = {"parameter_scalars": 0, "buffer_scalars": 0, "nonzero_parameter_scalars": 0,
              "nonzero_buffer_scalars": 0, "chunks": 0, "materialized_scalars": 0, "physical_bytes": 0}
    for tensor in m["tensors"]:
        payload = []
        offset = 0
        nonzero = 0
        check(relative + ": tensor layout " + tensor["name"], math.prod(tensor["shape"]) == tensor["numel"]
              and tensor["dtype"] == "<f4" and tensor["category"] in ("parameter", "buffer"))
        for chunk in tensor["chunks"]:
            path = RESEARCH + relative + "/" + chunk["file"]
            raw = (BASE / path).read_bytes()
            value = ARRAYS[path]
            check(path + ": manifest full identity", identity(raw) == {"bytes": chunk["file_bytes"], "sha256": chunk["sha256"]})
            check(path + ": routing and count", chunk["offset"] == offset and len(value["values"]) == chunk["count"])
            nz = sum(v != 0 for v in value["values"])
            check(path + ": nonzero count", nz == chunk["nonzero"])
            offset += chunk["count"]
            nonzero += nz
            payload.append(value["payload"])
            counts["chunks"] += 1
            counts["physical_bytes"] += len(raw)
        check(relative + ": payload " + tensor["name"], offset == tensor["numel"]
              and nonzero == tensor["nonzero"] and sha(b"".join(payload)) == tensor["payload_sha256"])
        counts[tensor["category"] + "_scalars"] += offset
        counts["nonzero_" + tensor["category"] + "_scalars"] += nonzero
        counts["materialized_scalars"] += offset
    check(relative + ": all count fields", counts == m["counts"], counts=counts)
    return counts


def finite_saved_comparisons():
    result = {}
    for scale in ("0.1B", "0.5B", "1B"):
        q = j("results/" + scale + "/qualification.json")
        pre = "results/" + scale + "/"
        for filename, pin in q["artifacts"].items():
            check(pre + filename + ": qualification artifact pin", identity((BASE / (RESEARCH + pre + filename)).read_bytes()) == pin)
        field = pre + "field_outputs.npz!"
        actual, reference = a(field + "actual.npy"), a(field + "reference.npy")
        check(scale + ": saved field shape", actual["shape"] == reference["shape"] == (1694, 14))
        diffs = [abs(x - y) for x, y in zip(actual["values"], reference["values"])]
        near(scale + ": saved field maximum", max(diffs), q["field_evaluation"]["absolute_error"]["maximum"], 1e-16)
        check(scale + ": all saved field coordinate gates", all(d <= .002 + .002 * abs(y)
              for d, y in zip(diffs, reference["values"])))
        for index, channel in enumerate(words(field + "channels.npy")):
            near(scale + ": channel maximum " + channel, max(diffs[index::14]),
                 q["field_evaluation"]["channel_absolute_errors"][channel]["maximum"], 1e-16)
        edit = pre + "edit_behavior_outputs.npz!"
        eq = j(pre + "edit_qualification.json")
        before, after = a(edit + "before_learn.npy"), a(edit + "after_learn.npy")
        check(scale + ": edit shapes", before["shape"] == after["shape"] == (128, 14))
        check(scale + ": CTRL saved raw unchanged", a(edit + "before_control.npy")["payload"] == a(edit + "after_control.npy")["payload"])
        check(scale + ": other LEARN saved columns unchanged", all(x == y for index, (x, y) in
              enumerate(zip(before["values"], after["values"])) if index % 14 != 0))
        expected, actual_delta = words(edit + "expected_drive_delta.npy"), words(edit + "actual_drive_delta.npy")
        coordinates = rows(a(edit + "coordinates.npy"))
        check(scale + ": expected saved edit identity", all(e == .0625 * x[2] for e, x in zip(expected, coordinates)))
        check(scale + ": actual delta binds saved heads", all(d == y - x for d, x, y in
              zip(actual_delta, before["values"][::14], after["values"][::14])))
        near(scale + ": edit error from saved deltas", max(abs(x - y) for x, y in zip(expected, actual_delta)),
             eq["drive_delta_absolute_error"], 1e-16)
        state_diff = max(abs(x - y) for x, y in zip(words(edit + "original_states.npy"), words(edit + "edited_states.npy")))
        near(scale + ": edited saved state change", state_diff, eq["maximum_phase_state_change"], 1e-16)
        manifest = j("manifests/" + scale + ".json")
        check(scale + ": old-grid manifest pin", sha((BASE / (RESEARCH + "manifests/" + scale + ".json")).read_bytes())
              == q["checkpoint_manifest_sha256"])
        check(scale + ": old-grid inventory count", manifest["counts"] == q["actual_manifest_counts"])
        result[scale] = {"field_saved_max": max(diffs), "edit_saved_state_change": state_diff,
                         "field_pairs": len(diffs), "manifest_counts": manifest["counts"],
                         "trajectory_claim_only": q["trajectory_evaluation"]["state_absolute_error"]["maximum"],
                         "full_56_trajectory_arrays_not_in_pinned_delta": True}
    sp = "sparse_qualification/sparse_outputs.npz!"
    sq = j("sparse_qualification/qualification.json")
    base, value, expected = (a(sp + x + ".npy") for x in ("base_outputs", "sparse_outputs", "expected_residual"))
    check("sparse saved output shapes", base["shape"] == value["shape"] == expected["shape"] == (1974, 14))
    differences = [abs((y - x) - z) for x, y, z in zip(base["values"], value["values"], expected["values"])]
    near("sparse saved maximum error", max(differences), sq["maximum_absolute_error"], 1e-16)
    untouched = [i for i, row in enumerate(rows(expected)) if all(x == 0 for x in row)]
    check("sparse exact zero-support rows", len(untouched) == sq["outside_support_or_unrelated_role_cases"] == 1846)
    check("sparse exact zero-support raw bytes", all(base["payload"][i*112:(i+1)*112]
          == value["payload"][i*112:(i+1)*112] for i in untouched))
    state_max = max(abs(x - y) for x, y in zip(words(sp + "baseline_states.npy"), words(sp + "sparse_states.npy")))
    near("sparse saved state change", state_max, sq["maximum_actual_state_change"], 1e-16)
    result["sparse"] = {"saved_pairs": len(differences), "saved_max_error": max(differences),
                         "exact_untouched_rows": len(untouched), "saved_state_change": state_max,
                         "new_rule_evaluations": 0}
    return result


def budget_saved():
    name = "results/budget_controller_raw_traces.zip!"
    result = j("results/budget_controller_result.json")
    freeze = j("budget_controller_freeze.json")
    protocol = j("budget_controller_protocol.json")
    for field, path in [("assignment_json_sha256", "budget_controller_assignment.json"),
                        ("assignment_manifest_sha256", "budget_controller_checkpoint/manifest.json"),
                        ("base_manifest_sha256", "compact_checkpoint/manifest.json"),
                        ("derivation_sha256", "BUDGET_CONTROLLER_DERIVATION.md"),
                        ("protocol_sha256", "budget_controller_protocol.json"),
                        ("original_protocol_preserved_sha256", "cell_task_protocol.json")]:
        check("budget freeze " + field, sha((BASE / (RESEARCH + path)).read_bytes()) == freeze[field])
    check("budget saved freeze exact object", result["freeze"] == freeze and result["protocol"] == protocol)
    check("budget prefreeze and distinct cohort", freeze["candidate_count"] == 1
          and freeze["candidate_policy_calls_at_freeze"] == freeze["cohort_evaluations_at_freeze"] == 0
          and not (set(protocol["seeds"]) & set(j("cell_task_protocol.json")["seeds"])))
    check("budget complete saved status", result["execution_qualified"] is True
          and result["all_fixed_arms_completed"] is True and result["source_unchanged"] is True)
    source_pins = []
    for source, digest in result["source_sha256"].items():
        p = local_file("tools/hcsn/foundation_20261227/" + source)
        if p:
            check("budget source " + source, sha(p.read_bytes()) == digest)
        source_pins.append({"source": source, "sha256": digest, "body_available_in_two_reviews": p is not None})
    all_costs, input_bytes = {}, {}
    matrices = 0
    for arm in protocol["arms"]:
        prefix = name + arm + "/"
        report = j(prefix + "report.json")
        status = result["arm_statuses"][arm]
        check(arm + ": saved report identity", sha(ZIP_BYTES[RESEARCH + prefix + "report.json"]) == status["report_sha256"])
        check(arm + ": actual status and complete population", status["exit_code"] == 0 and status["timeout"] is False
              and report["status"] == "completed" and report["error"] is None
              and report["completed_scenarios"] == report["requested_scenarios"] == 16
              and len(report["scenarios"]) == len(report["artifacts"]) == len(report["independent_trace_audits"]) == 16)
        check(arm + ": input/source/summary joins", report["source_sha256"] == result["source_sha256"]
              and report["summary"] == result["arm_summaries"][arm]
              and report["aggregate_input_sha256"] == freeze["aggregate_input_sha256"])
        for stream in ("stdout", "stderr"):
            check(arm + ": complete saved " + stream, sha(ZIP_BYTES[RESEARCH + prefix + stream + ".txt"]) == status[stream + "_sha256"])
        all_costs[arm] = {}
        for ix, (metric, artifact, audit) in enumerate(zip(report["scenarios"], report["artifacts"], report["independent_trace_audits"])):
            seed = protocol["seeds"][ix]
            key = prefix + artifact["file"]
            check(arm + ": scenario artifact " + str(seed), identity(ZIP_BYTES[RESEARCH + key])
                  == {"bytes": artifact["bytes"], "sha256": artifact["sha256"]})
            check(arm + ": ordered saved seed " + str(seed), metric["seed"] == seed
                  and metric["input_sha256"] == freeze["scenarios"][ix]["input_sha256"]
                  and metric["completed_steps"] == 64 and audit["all_passed"] is True and audit["checked_steps"] == 64)
            np = key + "!"
            trace = rows(a(np + "trace.npy"))
            check(arm + ": complete trace shape " + str(seed), a(np + "trace.npy")["shape"] == (64, 16)
                  and [row[0] for row in trace] == list(range(64)))
            input_parts = tuple(a(np + x + ".npy")["payload"] for x in
                                ("targets", "standardized_noise", "forces", "initial_state", "sensor"))
            if seed not in input_bytes:
                input_bytes[seed] = input_parts
            check(arm + ": same exogenous bytes across arms " + str(seed), input_bytes[seed] == input_parts)
            initial, sensor = words(np + "initial_state.npy"), words(np + "sensor.npy")
            meta = dict(seed=seed, family=metric["family"], initial_position=initial[0], initial_velocity=initial[1],
                        noise_sigma=sensor[0], delay_ticks=int(sensor[1]))
            digest = hashlib.sha256(json.dumps(meta, sort_keys=True, allow_nan=False).encode())
            for part in input_parts[:3]:
                digest.update(part)
            check(arm + ": frozen input raw words " + str(seed), digest.hexdigest() == metric["input_sha256"])
            targets, forces = words(np + "targets.npy"), words(np + "forces.npy")
            check(arm + ": target/force retained coordinates " + str(seed), all(r[2] == t and r[7] == f
                  for r, t, f in zip(trace, targets, forces)))
            check(arm + ": raw continuity " + str(seed), trace[0][8:10] == initial
                  and all(trace[i][8:10] == trace[i-1][10:12] for i in range(1, 64)))
            used = math.fsum(protocol["plant"]["dt"] * abs(row[6]) for row in trace)
            tracking, safety = math.fsum(row[13] for row in trace) / 64, math.fsum(row[14] for row in trace) / 64
            cost = tracking + protocol["objective"]["effort_weight"] * used / protocol["actuation"]["initial_impulse_budget"]
            cost += protocol["objective"]["safety_weight"] * safety
            near(arm + ": saved tracking mean " + str(seed), tracking, metric["tracking_mse"])
            near(arm + ": saved safety mean " + str(seed), safety, metric["safety_cost"])
            near(arm + ": saved impulse " + str(seed), used, metric["impulse_used"])
            near(arm + ": saved task cost " + str(seed), cost, metric["total_task_cost"])
            near(arm + ": conserved saved impulse " + str(seed), used + trace[-1][12], protocol["actuation"]["initial_impulse_budget"])
            check(arm + ": bounded saved commands and budget " + str(seed), all(abs(row[6]) <= 1 and row[12] >= 0 for row in trace))
            if arm in ("budget_constant_horizon", "parent_compact"):
                feature = rows(a(np + "features.npy"))
                check(arm + ": actual drive field consumption " + str(seed), all(f[0] == r[5] for f, r in zip(feature, trace)))
            if arm == "budget_constant_horizon":
                diag = rows(a(np + "readout_diagnostics.npy"))
                check(arm + ": saved diagnostics order and command " + str(seed),
                      a(np + "readout_diagnostics.npy")["shape"] == (64, 8)
                      and all(d[0] == i and d[1] == 64-i and d[7] == trace[i][5]
                              and abs(d[7]) <= d[6] for i, d in enumerate(diag)))
            all_costs[arm][str(seed)] = metric["total_task_cost"]
            matrices += 1
        near(arm + ": aggregate mean from saved scenarios", statistics.mean(all_costs[arm].values()),
             result["arm_summaries"][arm]["total_task_cost"]["mean"])
    comparisons = []
    for pair in result["paired_comparisons"]:
        expected = {s: all_costs[pair["candidate"]][s] - all_costs[pair["reference"]][s] for s in all_costs[pair["candidate"]]}
        check(pair["candidate"] + " versus " + pair["reference"] + ": every paired saved difference",
              expected == pair["cost_difference_by_seed"])
        vals = list(expected.values())
        near("paired mean " + pair["reference"] + "/" + pair["candidate"], statistics.mean(vals), pair["mean_cost_difference"])
        near("paired median " + pair["reference"] + "/" + pair["candidate"], statistics.median(vals), pair["median_cost_difference"])
        check("paired finite wins/losses " + pair["reference"] + "/" + pair["candidate"],
              sum(x < -1e-12 for x in vals) == pair["wins"] and sum(x > 1e-12 for x in vals) == pair["losses"]
              and sum(abs(x) <= 1e-12 for x in vals) == pair["ties"])
        comparisons.append({k: v for k, v in pair.items() if k != "cost_difference_by_seed"})
    return {"complete_saved_trajectories": matrices, "saved_steps": matrices*64, "source_pins": source_pins,
            "mean_costs": {arm: x["total_task_cost"]["mean"] for arm, x in result["arm_summaries"].items()},
            "comparisons": comparisons, "new_control_or_plant_calls": 0,
            "physical_equation_recomputed": False, "all_input_words_and_outcome_aggregates_read": True,
            "actual_wall_seconds": result["orchestration_to_report_wall_seconds"],
            "actual_child_cpu_seconds": result["total_worker_cpu_seconds"]}


def run():
    plan = json.loads((ROOT / "PLAN.json").read_text())
    before = {}
    for item in plan["selected"]:
        path = item["path"]
        data = (BASE / path).read_bytes()
        before[path] = identity(data)
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        check(path + ": fixed full Git object", len(data) == item["bytes"] and blob == item["blob_sha"])
        if path.endswith(".json"):
            load_json(path, data)
        elif path.endswith(".npy"):
            npy(path, data)
        elif path.endswith((".zip", ".npz")):
            archive(path, data)
        elif path.endswith((".py", ".md", ".patch", ".stderr", ".svg")):
            data.decode("utf8")
    check("all 118 exact objects", len(before) == 118 and sum(x["bytes"] for x in before.values()) == 3694248)
    inventories = {p: check_manifest(p) for p in ("compact_checkpoint", "budget_controller_checkpoint", "sparse_qualification/sparse_program")}
    finite = finite_saved_comparisons()
    budget = budget_saved()
    after = {p: identity((BASE / p).read_bytes()) for p in before}
    check("all fixed sources and evidence unchanged", before == after)
    return {"schema": "runtime-hia.saved-main-evidence-review.v1", "passed": True,
            "fixed_main": plan["fixed_main"], "body_count": len(before), "body_bytes": sum(x["bytes"] for x in before.values()),
            "json_documents_parsed": len(JSON_INDEX), "npy_arrays_fully_decoded": len(NPY_INDEX),
            "archive_containers": len(ARCHIVE_INDEX), "expanded_member_bytes": EXPANDED,
            "inventory_checks": inventories, "finite_saved_output_checks": finite, "budget_saved_output_checks": budget,
            "scope": "Original byte/CRC/type and saved scalar/aggregate readback only; no numerical candidate, reference trajectory or generator rerun.",
            "new_candidate_imports": 0, "H_calls": 0, "Git_writes": 0, "native_model_or_CI_calls": 0,
            "checks": len(CHECKS), "failed_checks": sum(not x["passed"] for x in CHECKS)}


if __name__ == "__main__":
    OUT.mkdir(exist_ok=False)
    try:
        result = run()
    except BaseException as exc:
        result = {"passed": False, "error_type": type(exc).__name__, "error": str(exc), "traceback": traceback.format_exc(),
                  "checks": len(CHECKS), "failed_checks": sum(not x["passed"] for x in CHECKS),
                  "new_candidate_imports": 0, "H_calls": 0, "Git_writes": 0}
    pins = {}
    for name, value in [("CHECKS.json", CHECKS), ("JSON_INDEX.json", JSON_INDEX),
                        ("NPY_INDEX.json", NPY_INDEX), ("ARCHIVE_INDEX.json", ARCHIVE_INDEX)]:
        pins[name] = write(name, value)
    result["output_pins"] = pins
    write("RESULT.json", result)
    print(json.dumps({k: v for k, v in result.items() if k not in ("output_pins", "inventory_checks", "finite_saved_output_checks", "budget_saved_output_checks", "traceback")}, sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)
