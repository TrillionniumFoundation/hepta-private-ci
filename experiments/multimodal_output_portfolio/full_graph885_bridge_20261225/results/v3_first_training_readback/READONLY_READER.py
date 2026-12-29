"""Read only one completed full885 training original; never call a model."""
import base64
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import struct
import sys
import time
import traceback
import zipfile

START = time.monotonic()
CPU_START = time.process_time()
ARGS = json.load(sys.stdin)
TRAIN = Path(ARGS["training_root"]).resolve(strict=True)
SOURCE = Path(ARGS["source"]).resolve(strict=True)
ROOT = Path(ARGS["output"]).absolute()
for old in (TRAIN, SOURCE):
    if ROOT == old or ROOT.is_relative_to(old) or old.is_relative_to(ROOT):
        raise ValueError("Readback output overlaps a frozen input")
ROOT.mkdir(exist_ok=False)
ERRORS, RESULT, SEQUENCE = [], None, 0
JOB = os.environ.get("HEPTA_RUNTIME_JOB_ID")
SHAPES = {"encoder_w": (64, 5), "encoder_b": (5,), "body": (76,), "adapter": (8, 6),
          "driver_raw": (2, 5), "actor_w": (15, 3), "actor_b": (3,), "head_w": (8, 42),
          "head_b": (42,)}
CACHE, READ_RECORDS = {}, []

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def fsha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while part := stream.read(1 << 20):
            h.update(part)
    return h.hexdigest()

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def save(name, raw):
    p = ROOT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("xb", buffering=0) as out:
        view = memoryview(raw)
        while view:
            n = out.write(view)
            if type(n) is not int or not 0 < n <= len(view):
                raise OSError("Invalid or non-progressing write")
            view = view[n:]
        os.fsync(out.fileno())
    if p.read_bytes() != raw:
        raise OSError("Exact readback output differs")
    return {"path": name, "bytes": len(raw), "sha256": sha(raw)}

def jsave(name, value):
    return save(name, encoded(value))

def event(tag, data):
    global SEQUENCE
    SEQUENCE += 1
    jsave("journal/" + str(SEQUENCE).zfill(4) + ".json",
          {"sequence": SEQUENCE, "tag": tag, "data": data})

def time_gate():
    if time.monotonic() - START >= 270:
        raise TimeoutError("Readback boundary reached before another retained read")

def inventory(root):
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("Symlink in retained output")
        if p.is_file():
            out[p.relative_to(root).as_posix()] = {"bytes": p.stat().st_size, "sha256": fsha(p)}
    return out

def fword(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("Nonfinite scalar in requested policy input")
    return {"float_hex": value.hex(), "ieee754_le_hex": struct.pack("<d", value).hex(),
            "display": value}

class View:
    """A typed-data view only: no classes or physical states are instantiated."""
    def __init__(self, decoded):
        self.decoded, self.nodes = decoded, {}
        def walk(v):
            if isinstance(v, list):
                for x in v:
                    walk(x)
            elif isinstance(v, dict):
                if "object_id" in v:
                    if v["object_id"] in self.nodes:
                        raise ValueError("Duplicate expanded object id")
                    self.nodes[v["object_id"]] = v
                for x in v.values():
                    walk(x)
        walk(decoded["value"])
        self.root = decoded["value"]

    def resolve(self, v):
        if type(v) is dict and set(v) == {"object_ref"}:
            return self.nodes[v["object_ref"]]
        return v

    def sequence(self, v):
        v = self.resolve(v)
        for k in ("tuple", "list"):
            if k in v:
                return v[k]
        raise ValueError("Expected typed sequence")

    def key(self, v):
        v = self.resolve(v)
        if v is None or type(v) in (str, int, bool):
            return v
        return tuple(self.key(x) for x in self.sequence(v))

    def mapping(self, v):
        v = self.resolve(v)
        if "dict_items" not in v:
            raise ValueError("Expected typed dictionary")
        result = {}
        for k, x in v["dict_items"]:
            k = self.key(k)
            if k in result:
                raise ValueError("Duplicate decoded dictionary key")
            result[k] = x
        return result

    def field(self, v, name):
        v = self.resolve(v)
        fields = dict(v["fields"])
        if len(fields) != len(v["fields"]):
            raise ValueError("Duplicate class field")
        return fields[name]

    def plain(self, v, active=None):
        v = self.resolve(v)
        if v is None or type(v) in (str, int, bool):
            return v
        if "python_float_hex" in v:
            value = float.fromhex(v["python_float_hex"])
            if struct.pack("<d", value).hex() != v["ieee754_le_hex"]:
                raise ValueError("Float word encodings disagree")
            return value
        if "array" in v:
            return {"retained_array": v["array"]}
        if "numpy_scalar_dtype" in v or "module" in v:
            return dict(v)
        active = set() if active is None else set(active)
        token = v.get("object_id")
        if token in active:
            raise ValueError("Unexpected cycle in scalar record")
        active.add(token)
        if "dict_items" in v:
            return {self.key(k): self.plain(x, active) for k, x in v["dict_items"]}
        if "tuple" in v or "list" in v:
            return [self.plain(x, active) for x in self.sequence(v)]
        if "class" in v:
            return {"class": v["class"],
                    "fields": {k: self.plain(x, active) for k, x in v["fields"]}}
        raise ValueError("Unknown scalar record")

    def array(self, v):
        v = self.resolve(v)
        ref = v["array"]
        raw = self.decoded["array_bytes"][ref["content"]]
        if sha(raw) != ref["content"].split(":")[1] or len(raw) != ref["bytes"]:
            raise ValueError("Original array identity differs")
        a = np.load(io.BytesIO(raw), allow_pickle=False)
        if list(a.shape) != ref["shape"] or a.dtype.str != ref["dtype"]:
            raise ValueError("Original array decode shape differs")
        return a, raw, ref

    def row(self, v, context):
        a, raw, ref = self.array(v)
        if a.dtype.str != "<f8" or a.shape[0] != 2:
            raise ValueError("Expected original two-context F64 array")
        r = np.asarray(a[context])
        return {"source_content_key": ref["content"], "source_npy_sha256": sha(raw),
                "context": context, "shape": list(r.shape), "dtype": a.dtype.str,
                "words_le_hex": r.tobytes(order="C").hex(),
                "float_hex": [float(x).hex() for x in r.reshape(-1)]}

def read(name):
    if name in CACHE:
        return CACHE[name]
    time_gate()
    raw = (TRAIN / "science" / name / "RETURN.json").read_bytes()
    meta = json.loads(raw)
    event("before_frozen_reader", {"name": name, "return_sha256": sha(raw)})
    t, c = time.monotonic(), time.process_time()
    decoded = read_capture(TRAIN / "science", name)
    elapsed, cpu = time.monotonic() - t, time.process_time() - c
    view = View(decoded)
    save("capture_metadata/" + name + "/RETURN.original.json", raw)
    save("capture_metadata/" + name + "/RETURNED.original.json",
         (TRAIN / "science" / name / "RETURNED.json").read_bytes())
    row = {"name": name, "capture_sequence": meta["capture_sequence"], "graph": meta["graph"],
           "return_sha256": sha(raw), "pack": meta["pack"],
           "previous_return_sha256": meta["previous_return_sha256"],
           "reachable_unique_arrays": len(decoded["array_bytes"]),
           "reachable_array_bytes": sum(map(len, decoded["array_bytes"].values())),
           "reader_wall_seconds": elapsed, "reader_process_cpu_seconds": cpu}
    READ_RECORDS.append(row)
    event("frozen_reader_return", row)
    CACHE[name] = view
    return view

def parameter_words(view, node):
    values, digest, entries = view.mapping(node), hashlib.sha256(b"hepta.full-graph-885.parameters.v1"), {}
    if tuple(values) != tuple(SHAPES):
        raise ValueError("Nine ordered parameter blocks differ")
    for name, shape in SHAPES.items():
        a, raw, ref = view.array(values[name])
        if (a.dtype.str != "<f8" or a.shape != shape or not a.flags.c_contiguous
                or not np.isfinite(a).all() or np.any(np.abs(a) > 16)):
            raise ValueError("Retained 885-word parameter contract differs")
        digest.update(name.encode("ascii") + repr(a.shape).encode("ascii"))
        digest.update(a.tobytes(order="C"))
        entries[name] = {"raw": raw, "shape": list(shape), "dtype": a.dtype.str,
                         "content_key": ref["content"], "bytes": len(raw), "sha256": sha(raw)}
    return digest.hexdigest(), entries

def current_state_bytes(view, state, context):
    parts = []
    for name, width in (("boundary", 8), ("active", 320), ("age", 64), ("escape", 8)):
        a, _, _ = view.array(view.field(state, name))
        if a.dtype.str != "<f8" or a.shape[0] != 2 or a[context].size != width:
            raise ValueError("Full400 state layout differs")
        parts.append(a[context].tobytes(order="C"))
    raw = b"".join(parts)
    if len(raw) != 3200:
        raise ValueError("Exactly 400 original F64 state words required")
    return raw


def snapshot_input(label, first_id, expected_parameter_id):
    names = {"forward": f"call{first_id:05d}_forward",
             "target_law": f"call{first_id+1:05d}_target_law",
             "ndu": f"call{first_id+2:05d}_ndu",
             "external": f"call{first_id+3:05d}_external",
             "path_law": f"call{first_id+4:05d}_path_law",
             "independent_ce": f"call{first_id+5:05d}_independent_ce"}
    for name in names.values():
        meta = json.loads((TRAIN / "science" / name / "RETURN.json").read_bytes())
        if meta["name"] != name:
            raise ValueError("Assessment operation identity differs")
    tv, ov, ev = read(names["forward"]), read(names["ndu"]), read(names["external"])
    tree, obj, external = tv.root, ov.root, ev.root
    ident, params = parameter_words(tv, tv.field(tree, "parameters"))
    other_id, other_params = parameter_words(ov, ov.field(ov.field(obj, "tree"), "parameters"))
    ext_id, _ = parameter_words(ev, ev.field(ev.field(external, "tree"), "parameters"))
    if ident != expected_parameter_id or other_id != ident or ext_id != ident:
        raise ValueError("The saved full tree/objectives belong to different parameter words")
    if any(params[k]["sha256"] != other_params[k]["sha256"] for k in params):
        raise ValueError("Forward and objective parameter NPY words differ")
    profile = tv.plain(tv.field(tree, "profile"))
    if profile != "hepta.qvi.weighted-visible-control.v1.h1.eta4.floor1_16.cap40":
        raise ValueError("Different fixed tree/actor/floor profile")
    nodes, leaves = tv.mapping(tv.field(tree, "nodes")), ov.mapping(ov.field(obj, "leaves"))
    values = ov.mapping(ov.field(obj, "values"))
    action_values = ov.mapping(ov.field(obj, "action_values"))
    steps = ov.mapping(ov.field(obj, "implicit_steps"))
    expected_paths = {()}
    expected_paths.update(((a, s),) for a in (1, 2) for s in (-1, 1))
    expected_paths.update(((a, s), (b, t)) for a in (1, 2) for s in (-1, 1)
                          for b in (1, 2) for t in (-1, 1))
    if set(nodes) != expected_paths or set(leaves) != expected_paths or set(values) != expected_paths:
        raise ValueError("Incomplete 21 potential Emit nodes")
    internal_paths = sorted((p for p in expected_paths if len(p) < 2), key=lambda p: (len(p), p))
    if set(steps) != {(p, a) for p in internal_paths for a in (1, 2)}:
        raise ValueError("Incomplete ten batched action backups")
    law = ov.field(obj, "law")
    law_identity = {key: ov.plain(ov.field(law, key))
                    for key in ("observed_digest", "law_source_id", "contract", "content_digest")}
    contexts = []
    for c in range(2):
        node_rows, internal_rows = [], []
        for path in sorted(expected_paths, key=lambda p: (len(p), p)):
            node, leaf = nodes[path], leaves[path]
            state_bytes = current_state_bytes(tv, tv.field(node, "state"), c)
            node_rows.append({"history": [list(x) for x in path], "depth": len(path),
                "state400_row_bytes": len(state_bytes), "state400_row_sha256": sha(state_bytes),
                "state400_words_le_hex": state_bytes.hex(),
                "legal_actions": [0, 1, 2] if len(path) < 2 else [0],
                "terminal_AB_columns_are_unevaluated_zero_placeholders": len(path) == 2,
                "actor_features": tv.row(tv.field(node, "actor_features"), c),
                "actor_policy_original": tv.row(tv.field(node, "policy"), c),
                "actor_log_policy_original": tv.row(tv.field(node, "log_policy"), c),
                "readout_original": tv.row(tv.field(node, "readout"), c),
                "head_output_original": tv.row(tv.field(node, "outputs"), c),
                "gross_terminal_ce_original": ov.row(ov.field(leaf, "value"), c),
                "terminal_log_moment_original": ov.row(ov.field(leaf, "log_moment"), c),
                "component_log_moment_original": ov.row(ov.field(leaf, "component_log_moment"), c),
                "original_recursive_value": ov.row(values[path], c),
                "original_action_values": ov.row(action_values[path], c),
                "work_units": 4 + 18 * len(path),
                "terminal_moment_value_original": None,
                "moment_note": "No exponentiation in this readback; original log moment is retained."})
        for path in internal_paths:
            node = nodes[path]
            signals = tv.mapping(tv.field(node, "signals"))
            actions, same_features = [], None
            for action in (1, 2):
                step = steps[(path, action)]
                feature_row = ov.sequence(ov.sequence(ov.field(step, "features"))[c])
                feature_words = [fword(ov.plain(x)) for x in feature_row]
                feature_bytes = b"".join(bytes.fromhex(x["ieee754_le_hex"]) for x in feature_words)
                if len(feature_words) != 8 or (same_features is not None and feature_bytes != same_features):
                    raise ValueError("A/B do not share the same saved C0 state input")
                same_features = feature_bytes
                full_row = ov.sequence(ov.sequence(ov.field(step, "full_state_words"))[c])
                flat = b"".join(struct.pack("<d", ov.plain(x)) for x in full_row)
                if flat != current_state_bytes(tv, tv.field(node, "state"), c):
                    raise ValueError("Saved state-adapter words differ from this physical node")
                fee = ov.plain(ov.sequence(ov.field(step, "current_fees"))[c])
                old_step = ov.sequence(ov.field(step, "steps"))[c]
                actions.append({"action": action,
                    "probability_plus_original": tv.row(tv.field(signals[action], "probability_plus"), c),
                    "current_fee_original": fword(fee),
                    "original_actor_dependent_step": ov.plain(old_step),
                    "original_actor_dependent_step_typed": ov.resolve(old_step),
                    "saved_step_value_original": fword(ov.plain(ov.sequence(ov.field(step, "values"))[c])),
                    "new_counterfactual_backup_evaluated": False})
            internal_rows.append({"history": [list(x) for x in path],
                "C0_features_original": feature_words,
                "C0_features_row_sha256": sha(same_features),
                "C0_coefficients_original": None,
                "C0_status": "rho/cubic/amplitude/raw are not fields of the retained original Step",
                "future_new_C0_calls_for_this_row": 1, "actions": actions})
        contexts.append({"context": c, "nodes": node_rows, "internal_states": internal_rows})
    pv = read(names["path_law"])
    original_paths = pv.plain(pv.root)
    if len(original_paths) != 42:
        raise ValueError("The original two-context physical path law is incomplete")
    independent = read(names["independent_ce"])
    result = {"schema": "hepta.full885.saved-generator-policy-input.v1", "label": label,
        "parameter_id": ident, "source_profile": profile,
        "original_assessment_first_operation_id": first_id, "original_captures": names,
        "parameter_npy_identity": {k: {x: y for x, y in v.items() if x != "raw"} for k, v in params.items()},
        "law_identity": law_identity, "contexts": contexts,
        "original_ndu_loss": fword(ov.plain(ov.field(obj, "loss"))),
        "original_ndu_metrics": ov.plain(ov.field(obj, "metrics")),
        "original_external_ce": fword(ev.plain(ev.field(external, "external_ce"))),
        "original_external_log_moment": fword(ev.plain(ev.field(external, "log_moment"))),
        "original_external_loss": fword(ev.plain(ev.field(external, "loss"))),
        "original_external_paths": ev.plain(ev.field(external, "paths")),
        "original_external_log_path_mass_rows": [ev.row(ev.field(external, "log_path_mass"), c) for c in range(2)],
        "original_external_net_value_rows": [ev.row(ev.field(external, "physical_values"), c) for c in range(2)],
        "original_independent_ce": fword(independent.plain(independent.root)),
        "original_physical_path_law": original_paths,
        "G_scope": "Only retained gross CE, recursive values and metrics; no new policy value computed",
        "M_scope": "Only retained log moments; no new exp or normalization computed",
        "fixed_C0_new_calls": 0, "new_model_calls": 0, "new_counterfactual_solves": 0,
        "deterministic19_scope": "Relaxation that removes the original actor floor",
        "floor_corner_tables": 243, "floor_internal_histories": 5,
        "shared_NN_realizability_proved": False}
    jsave("policy_inputs/" + label + ".json", result)
    return result


def original_training_gate():
    original_status = ARGS["actual_normal_h_status"]
    if (original_status["job_id"] != "1a2b0d76295-d253-2c9c6"
            or original_status["state"] != "succeeded" or original_status["exit_code"] != 0
            or not original_status["output_complete"] or not original_status["output_durable"]
            or original_status["timed_out"] or original_status["cancelled"]):
        raise ValueError("Observed original normal h terminal differs")
    source_raw = (SOURCE / "SOURCE_MANIFEST.json").read_bytes()
    if sha(source_raw) != ARGS["source_manifest_sha256"]:
        raise ValueError("Frozen readback dependency manifest differs")
    sm = json.loads(source_raw)
    for name, item in sm["files"].items():
        p = SOURCE / name
        if (p.is_symlink() or not p.resolve(strict=True).is_relative_to(SOURCE)
                or p.stat().st_size != item["bytes"] or fsha(p) != item["sha256"]):
            raise ValueError("Frozen source member differs before import: " + name)
    ex_raw = (SOURCE / "execution" / "EXECUTOR_MANIFEST.json").read_bytes()
    if sha(ex_raw) != ARGS["executor_manifest_sha256"]:
        raise ValueError("Frozen executor manifest differs")
    save("SOURCE_MANIFEST.original.json", source_raw)
    save("EXECUTOR_MANIFEST.original.json", ex_raw)
    sys.path.insert(0, str(SOURCE))
    from fg_stage_io import check_members
    from fg_success_gate import verify_inner
    outer_raw = (TRAIN / "FILE_MANIFEST.json").read_bytes()
    inner_raw = (TRAIN / "science" / "FILE_MANIFEST.json").read_bytes()
    if (sha(outer_raw) != ARGS["training_outer_manifest_sha256"]
            or len(outer_raw) != ARGS["training_outer_manifest_bytes"]
            or sha(inner_raw) != ARGS["training_science_manifest_sha256"]
            or len(inner_raw) != ARGS["training_science_manifest_bytes"]):
        raise ValueError("Original manifests differ from actual normal file_info")
    save("TRAINING_OUTER_MANIFEST.original.json", outer_raw)
    save("TRAINING_SCIENCE_MANIFEST.original.json", inner_raw)
    outer, inner = json.loads(outer_raw), json.loads(inner_raw)
    if outer["errors"] or inner["finalization_errors"]:
        raise ValueError("An original finalization failure was retained")
    event("before_complete_training_manifests", {
        "outer_members": len(outer["files"]), "science_members": len(inner["files"])})
    check_members(TRAIN, outer["files"])
    check_members(TRAIN / "science", inner["files"])
    actual = {p.relative_to(TRAIN).as_posix() for p in TRAIN.rglob("*") if p.is_file()}
    if actual != set(outer["files"]) | {"FILE_MANIFEST.json"}:
        raise ValueError("Outer original complete member set differs")
    actual = {p.relative_to(TRAIN / "science").as_posix()
              for p in (TRAIN / "science").rglob("*") if p.is_file()}
    if actual != set(inner["files"]) | {"FILE_MANIFEST.json"}:
        raise ValueError("Science original complete member set differs")
    if (TRAIN / "science" / "FAILURE.json").exists():
        raise ValueError("Original science failure exists")
    small = {}
    for name in ("ADMISSION.json", "CHILD_ADMISSION.json", "CHILD_INTENT.json", "EXECUTION.json",
                 "QUALIFICATION_AUTHORIZED_RECEIPT.json", "QUALIFICATION_BINDING.json", "ENVIRONMENT_LOCK.json",
                 "science/PROCESS.json", "science/RESULT.json", "science/JOURNAL_CLOSE.json"):
        raw = (TRAIN / name).read_bytes()
        save("original_small/" + name, raw)
        small[name] = json.loads(raw)
    adm, child, exe = (small[x] for x in ("ADMISSION.json", "CHILD_ADMISSION.json", "EXECUTION.json"))
    process, summary, close = (small["science/" + x] for x in ("PROCESS.json", "RESULT.json", "JOURNAL_CLOSE.json"))
    for row in (adm, child, process):
        if (row["role"] != "train" or row["source_manifest_sha256"] != ARGS["source_manifest_sha256"]
                or row["environment_sha256"] != ARGS["environment_sha256"]):
            raise ValueError("Original training role/source/environment differs")
    limits = {str(resource.RLIMIT_CPU): [550, 560], str(resource.RLIMIT_AS): [3 << 30, 3 << 30],
              str(resource.RLIMIT_FSIZE): [64 << 20, 64 << 20], str(resource.RLIMIT_NOFILE): [64, 64]}
    if (child["requested_limits"] != limits or child["actual_limits"] != limits
            or len(child["affinity"]) != 1):
        raise ValueError("Original child resource profile differs")
    if (adm["executor_manifest_sha256"] != ARGS["executor_manifest_sha256"]
            or adm["commit"] != ARGS["commit"] or exe["role"] != "train"
            or exe["child_status"] != "exited" or exe["child_exit_code"] != 0
            or exe["errors_before_finalization"]
            or exe["captured_runtime_job"] != exe["current_runtime_job"]
            or child["runtime_job"] != adm["captured_runtime_job"]
            or process["runtime_job"] != adm["captured_runtime_job"]
            or process["status"] != "PASSED" or process["error"] is not None
            or process["finalization_errors"] or summary["passed"] is not True):
        raise ValueError("Original training success chain did not pass")
    required = {"coordinates": 885, "contexts": 2, "iterations": 16, "trials": 48,
        "accepted_updates": 16, "restoration_iterations": 16, "ndu_iterations": 0,
        "evaluated_trials": 48, "physical_rejected_trials": 0, "full_forward_attempts": 80,
        "full_forward_returns": 80, "complete_reverse_returns": 16,
        "confirmation517_reads": 0, "natural_codec_calls": 0, "native_hia_calls": 0,
        "old_16_or_32_model_replays": 0, "completed_schedule_forward_unit_quote": 63046}
    if any(summary[k] != v for k, v in required.items()):
        raise ValueError("Original completed scientific schedule differs")
    if (summary["selection"]["kind"] != "fixed_emit3"
            or summary["stop_reason"] != "sixteen_iteration_limit"
            or summary["heldout_or_generalization_claim"] is not False
            or summary["training_cost_is_deployment_cost"] is not False
            or summary["parameter_blocks"] != list(SHAPES)):
        raise ValueError("Original model selection/scope differs")
    counts = {"encoder_prepare": 81, "initial_state": 81, "qvi_step": 25600,
              "actor": 1680, "innovation_kernel": 800,
              "qvi_reverse_segment": 320, "initial_reverse": 16}
    for name, n in counts.items():
        row = summary["observed_operator_counts"][name]
        if row != {"attempted": n, "completed": n, "attempted_examples": 2*n, "completed_examples": 2*n}:
            raise ValueError("Original complete operator count differs: " + name)
    if (close["complete"] is not True or close["role"] != "train"
            or close["last_tag"] != "scientific_stage_passed"
            or close["source_manifest_sha256"] != ARGS["source_manifest_sha256"]):
        raise ValueError("Original journal terminal differs")
    events = sorted((TRAIN / "science" / "events").glob("*.json"))
    if (len(events) != close["event_files"] or not events
            or [p.name for p in events] != [f"{i:07d}.json" for i in range(1, len(events)+1)]
            or events[-1].name != close["last_event"]):
        raise ValueError("Original event sequence incomplete")
    last_raw = events[-1].read_bytes()
    if sha(last_raw) != close["last_event_sha256"] or json.loads(last_raw)["tag"] != close["last_tag"]:
        raise ValueError("Original last event identity differs")
    source_snapshot = TRAIN / "source_snapshot"
    if fsha(source_snapshot / "SOURCE_MANIFEST.json") != ARGS["source_manifest_sha256"]:
        raise ValueError("Complete original source snapshot differs")
    check_members(source_snapshot, sm["files"])
    binding = json.loads((source_snapshot / "UPSTREAM_BINDING.json").read_bytes())
    check_members(source_snapshot / "closure", {x["closure_path"]: x for x in binding["closure_members"]})
    if fsha(TRAIN / "ENVIRONMENT_LOCK.json") != ARGS["environment_sha256"]:
        raise ValueError("Original environment lock differs")
    expected = {k: ARGS[k] for k in ("source_manifest_sha256", "executor_manifest_sha256",
                                     "environment_sha256", "commit")}
    expected["qualification_manifest_sha256"] = ARGS["qualification_manifest_sha256"]
    if small["QUALIFICATION_BINDING.json"] != expected or adm["prior_qualification"] != expected:
        raise ValueError("Original training did not bind the passed same-source qualification")
    event("before_original_qualification_snapshot_gate", expected)
    qmf, qsummary = verify_inner(TRAIN / "qualification_snapshot", expected)
    if summary["baseline_ce"].hex() != float(qsummary["baseline_ce"]).hex():
        raise ValueError("The original fixed Emit3 baseline changed")
    receipt_raw = Path(ARGS["training_receipt"]).read_bytes()
    if sha(receipt_raw) != ARGS["training_receipt_sha256"]:
        raise ValueError("Actual training final receipt differs")
    save("TRAINING_RECEIPT.original.json", receipt_raw)
    receipt = json.loads(receipt_raw)
    archive = Path(ARGS["training_archive"])
    if (receipt["passed"] is not True or receipt["errors"] or receipt["role"] != "train"
            or receipt["child_status"] != "exited" or receipt["child_exit_code"] != 0
            or receipt["archive"]["bytes"] != ARGS["training_archive_bytes"]
            or receipt["archive"]["sha256"] != ARGS["training_archive_sha256"]
            or archive.is_symlink() or archive.stat().st_size != ARGS["training_archive_bytes"]
            or fsha(archive) != ARGS["training_archive_sha256"]):
        raise ValueError("Original archive or final receipt identity differs")
    event("before_original_zip_all_members", receipt["archive"])
    wanted = dict(outer["files"])
    wanted["FILE_MANIFEST.json"] = {"bytes": len(outer_raw), "sha256": sha(outer_raw)}
    with zipfile.ZipFile(archive) as bundle:
        if (len(bundle.infolist()) != len(wanted) or set(bundle.namelist()) != set(wanted)):
            raise ValueError("Original ZIP member set differs")
        for info in bundle.infolist():
            expected_item = wanted[info.filename]
            if info.file_size != expected_item["bytes"]:
                raise ValueError("Original ZIP declared member size differs")
            h, size = hashlib.sha256(), 0
            with bundle.open(info) as stream:
                while part := stream.read(1 << 20):
                    h.update(part)
                    size += len(part)
            if size != expected_item["bytes"] or h.hexdigest() != expected_item["sha256"]:
                raise ValueError("Original ZIP member bytes differ: " + info.filename)
    event("complete_training_gate_passed", {"outer_members": len(outer["files"]),
        "science_members": len(inner["files"]), "zip_members": len(wanted),
        "qualification_snapshot_passed": True, "event_count": len(events)})
    return summary, events, small, outer, inner


try:
    save("READER.py", ARGS["reader_source"].encode())
    jsave("REQUEST.json", {k: v for k, v in ARGS.items() if k != "reader_source"})
    jsave("ORIGINAL_NORMAL_H_STATUS.json", ARGS["actual_normal_h_status"])
    gate_start, gate_cpu = time.monotonic(), time.process_time()
    summary, event_paths, small, outer_manifest, science_manifest = original_training_gate()
    gate_wall, gate_cpu = time.monotonic() - gate_start, time.process_time() - gate_cpu
    import numpy as np
    from fg_return_reader import read_capture
    lock = small["ENVIRONMENT_LOCK.json"]
    if (sys.executable != lock["python_executable"] or sys.version != lock["python_version"]
            or fsha(sys.executable) != lock["python_executable_sha256"] or np.__version__ != lock["numpy"]):
        raise ValueError("Read-only array decoder environment differs from the retained environment")
    # A returned call and a committed capture are separately accounted.
    before_calls, after_calls, returned_calls, capture_rows = [], [], [], []
    trial_events, assessments, retained_events = [], [], []
    for i, path in enumerate(event_paths, 1):
        raw = path.read_bytes()
        e = json.loads(raw)
        if e["sequence"] != i:
            raise ValueError("Original journal sequence number differs")
        if e["tag"] == "before_call":
            before_calls.append(e["data"])
        elif e["tag"] == "after_call":
            after_calls.append(e["data"])
        elif e["tag"] == "trial_decision":
            trial_events.append(e["data"])
            save("original_trial_events/" + path.name, raw)
        elif e["tag"] == "assessment_validated":
            assessments.append(e["data"])
        elif e["tag"] == "return_retained":
            retained_events.append(e["data"])
    for path in (TRAIN / "science").glob("*/RETURN.json"):
        raw = path.read_bytes()
        m = json.loads(raw)
        intent_raw = (path.parent / "RETURNED.json").read_bytes()
        intent = json.loads(intent_raw)
        if (sha(intent_raw) != m["returned_intent_sha256"]
                or intent["name"] != m["name"] or intent["capture_sequence"] != m["capture_sequence"]):
            raise ValueError("Returned intent does not match the committed capture")
        capture_rows.append({"name": m["name"], "sequence": m["capture_sequence"],
            "return_sha256": sha(raw), "graph": m["graph"], "pack": m["pack"],
            "arrays": m["array_objects"], "unique_arrays": m["unique_array_contents"],
            "new_content_records": m["new_content_records"], "reused_content_records": m["reused_content_records"],
            "capture_wall": m["capture_before_manifest_wall_seconds"],
            "capture_cpu": m["capture_before_manifest_process_cpu_seconds"],
            "previous_return_sha256": m["previous_return_sha256"]})
        if intent["computation_returned"] is not None:
            returned_calls.append(intent["computation_returned"])
    capture_rows.sort(key=lambda x: x["sequence"])
    returned_calls.sort(key=lambda x: x["id"])
    if ([x["sequence"] for x in capture_rows] != list(range(1, len(capture_rows)+1))
            or [x["id"] for x in before_calls] != list(range(502))
            or [x["id"] for x in after_calls] != list(range(502))
            or [x["id"] for x in returned_calls] != list(range(502))):
        raise ValueError("Complete 502 actual call boundaries or capture chain differ")
    for before, after, returned in zip(before_calls, after_calls, returned_calls):
        if (before["name"] != after["name"] or after["name"] != returned["name"]
                or after["status"] != "returned_and_retained" or returned["status"] != "computation_returned"
                or after["counts"] != returned["counts"]):
            raise ValueError("Actual return and preservation accounting disagree")
    total_counts = {}
    for row in after_calls:
        for name, counts in row["counts"]["counts"].items():
            total = total_counts.setdefault(name, {k: 0 for k in counts})
            for key, value in counts.items():
                total[key] += value
    if total_counts != summary["observed_operator_counts"]:
        raise ValueError("All original after-call operator counters do not sum to RESULT")
    opview = read("ALL_OPERATION_RECORDS")
    original_ops = opview.plain(opview.root)
    if original_ops != after_calls:
        raise ValueError("Complete retained operation records differ from the actual journal")
    jsave("ALL_OPERATION_RECORDS.extracted.json", original_ops)
    jsave("CAPTURE_AND_CALL_INVENTORY.json", {"captures": capture_rows,
        "before_calls": before_calls, "computation_returned": returned_calls,
        "after_calls": after_calls, "operator_totals": total_counts,
        "actual_calls": len(before_calls), "returns_before_retention": len(returned_calls),
        "committed_call_returns": len(after_calls), "committed_snapshots": len(capture_rows),
        "retention_wall_sum": math.fsum(x["capture_wall"] for x in capture_rows),
        "retention_cpu_sum": math.fsum(x["capture_cpu"] for x in capture_rows),
        "exposed_call_wall_sum": math.fsum(x["exposed_call_wall_seconds"] for x in returned_calls),
        "exposed_call_cpu_sum": math.fsum(x["exposed_call_process_cpu_seconds"] for x in returned_calls),
        "scope": "Observed named-call timing and retention timing; no hardware fairness or additive total-wall claim"})
    if [x["name"] for x in retained_events] != [x["name"] for x in capture_rows]:
        raise ValueError("Committed snapshots and return-retained events differ")
    if len(trial_events) != 48 or len(assessments) != 80:
        raise ValueError("Incomplete original trial or assessment sequence")
    jsave("ASSESSMENT_VALUES.original_extraction.json", assessments)
    history, current_id, current_ce, current_ndu = [], summary["baseline_parameter_id"], summary["initial_dynamic_ce"], summary["initial_dynamic_ndu"]
    for i in range(1, 17):
        v = read(f"ITERATION_{i:02d}")
        jsave(f"iterations/ITERATION_{i:02d}.typed.json", v.root)
        row = v.plain(v.root)
        jsave(f"iterations/ITERATION_{i:02d}.json", row)
        if (row["iteration"] != i or row["before"] != current_id or row["phase"] != "restoration"
                or row["accepted"] is not True or len(row["trials"]) != 3):
            raise ValueError("Original accepted iteration chain differs")
        expected_phase = "ndu" if current_ce >= summary["baseline_ce"] else "restoration"
        if row["phase"] != expected_phase:
            raise ValueError("Original phase did not follow the fixed CE reference")
        if row["trials"] != trial_events[3*(i-1):3*i]:
            raise ValueError("Complete trial record differs from its actual event")
        eligible = []
        for j, trial in enumerate(row["trials"]):
            if (trial["index"] != j or trial["step"] != (0.5, 0.25, 0.125)[j]
                    or trial["phase"] != row["phase"] or trial["status"] != "evaluated"
                    or len(trial["operation_ids"]) != 6):
                raise ValueError("The original complete three-trial matrix differs")
            allowed = trial["ce"] > current_ce + 1e-10
            if trial["eligible"] != allowed:
                raise ValueError("Original CE acceptance does not match saved values")
            if allowed:
                eligible.append(trial)
        winner = max(eligible, key=lambda x: (x["ce"], -x["index"])) if eligible else None
        if (winner is None or winner["parameter_id"] != row["after"]
                or winner["ce"] != row["ce"] or winner["ndu"] != row["ndu"]):
            raise ValueError("Original selected trial differs from fixed CE/index rule")
        history.append(row)
        current_id, current_ce, current_ndu = row["after"], row["ce"], row["ndu"]
    if (current_id != summary["final_parameter_id"] or current_ce != summary["final_dynamic_ce"]
            or current_ndu != summary["final_dynamic_ndu"]):
        raise ValueError("Final saved iteration differs from original RESULT")
    jsave("ITERATIONS_16_COMPLETE.json", {"records": history, "trials": 48,
        "accepted": 16, "phase": "restoration", "fixed_margin": 1e-10,
        "selection_rechecked_only_from_saved_values": True, "new_trial_evaluations": 0})
    checkpoint = read("CHECKPOINT_16")
    checkpoint_fields = checkpoint.mapping(checkpoint.root)
    final_id, final_words = parameter_words(checkpoint, checkpoint_fields["parameters"])
    checkpoint_history = checkpoint.plain(checkpoint_fields["history"])
    if (checkpoint.plain(checkpoint_fields["iteration"]) != 16
            or checkpoint.plain(checkpoint_fields["parameter_id"]) != final_id
            or final_id != summary["final_parameter_id"] or checkpoint_history != history
            or checkpoint.plain(checkpoint_fields["baseline_parameter_id"]) != summary["baseline_parameter_id"]
            or checkpoint.plain(checkpoint_fields["baseline_ce"]) != summary["baseline_ce"]):
        raise ValueError("Final checkpoint ownership/history differs")
    weights = {"schema": "hepta.full885.original-checkpoint16-weights.v1",
        "commit": ARGS["commit"], "source_manifest_sha256": ARGS["source_manifest_sha256"],
        "original_training_outer_manifest_sha256": ARGS["training_outer_manifest_sha256"],
        "original_training_science_manifest_sha256": ARGS["training_science_manifest_sha256"],
        "original_checkpoint_capture": checkpoint.decoded["manifest"], "parameter_id": final_id,
        "coordinate_count": 885, "block_order": list(SHAPES), "files": {},
        "new_parameter_values_generated": 0, "extraction": "Exact original NPY bytes from the frozen typed reader"}
    weights_packet = {"metadata": weights, "files_base64": {}}
    for name, item in final_words.items():
        path = "FINAL_WEIGHTS/" + name + ".npy"
        save(path, item["raw"])
        weights["files"][name] = {k: value for k, value in item.items() if k != "raw"}
        weights["files"][name].update(path=path, parameter_id=final_id, word_count=math.prod(item["shape"]))
        weights_packet["files_base64"][path] = base64.b64encode(item["raw"]).decode("ascii")
    jsave("FINAL_WEIGHTS/MANIFEST.json", weights)
    jsave("FINAL_WEIGHTS_BASE64_PACKET.json", weights_packet)
    # Preserve the exact qualified input cohort; no fixture or initial parameter regeneration.
    cohort = TRAIN / "qualification_snapshot" / "science" / "COHORT"
    cohort_raw = (cohort / "INDEX.json").read_bytes()
    cohort_index = json.loads(cohort_raw)
    save("QUALIFIED_COHORT_INDEX.original.json", cohort_raw)
    if (cohort_index["parameter_id"] != summary["baseline_parameter_id"]
            or cohort_index["source_manifest_sha256"] != ARGS["source_manifest_sha256"]
            or len(cohort_index["files"]) != 17):
        raise ValueError("Different original 17-array qualification cohort")
    cohort_identities, initial_arrays = {}, {}
    for name, item in cohort_index["files"].items():
        raw = (cohort / item["path"]).read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("One of the seventeen original arrays changed")
        array = np.load(io.BytesIO(raw), allow_pickle=False)
        if array.dtype.str != item["dtype"] or list(array.shape) != item["shape"]:
            raise ValueError("Qualified input declared type/shape differs")
        cohort_identities[name] = dict(item)
        if name.startswith("parameter_"):
            initial_arrays[name.removeprefix("parameter_")] = array
    jsave("QUALIFIED_COHORT_17_IDENTITIES.json", cohort_identities)
    gradient_names = [x["name"] for x in capture_rows if x["name"].startswith("call")
                      and x["name"].endswith("_external_reverse")]
    if len(gradient_names) != 16 or any(x["name"].endswith("_ndu_reverse") for x in capture_rows):
        raise ValueError("Original restoration-only reverse matrix differs")
    gradient_rows = []
    for i, name in enumerate(gradient_names, 1):
        v = read(name)
        parts = v.sequence(v.root)
        if len(parts) != 3:
            raise ValueError("Expected full gradient/input/diagnostic return")
        blocks = v.mapping(parts[0])
        if tuple(blocks) != tuple(SHAPES):
            raise ValueError("Complete original gradient block order differs")
        block_rows = {}
        for block, shape in SHAPES.items():
            a, raw, ref = v.array(blocks[block])
            if a.dtype.str != "<f8" or a.shape != shape or not np.isfinite(a).all():
                raise ValueError("Original gradient block type/shape/nonfinite")
            path = f"gradients/{i:02d}_{name}/{block}.npy"
            save(path, raw)
            words = [float(x) for x in a.reshape(-1)]
            block_rows[block] = {"path": path, "npy_sha256": sha(raw), "bytes": len(raw),
                "dtype": a.dtype.str, "shape": list(a.shape), "content_key": ref["content"],
                "word_count": len(words), "zero_words": sum(x == 0 for x in words),
                "maximum_absolute": max(abs(x) for x in words), "l2_saved_values": math.hypot(*words)}
        input_bar, input_raw, input_ref = v.array(parts[1])
        if input_bar.dtype.str != "<f8" or input_bar.shape != (2, 64) or not np.isfinite(input_bar).all():
            raise ValueError("Original complete input pullback differs")
        save(f"gradients/{i:02d}_{name}/input_pullback.npy", input_raw)
        diagnostics = v.plain(parts[2])
        jsave(f"gradients/{i:02d}_{name}/DIAGNOSTICS.json", diagnostics)
        if diagnostics["edge_reverse_sweeps"] != 20 or diagnostics["initial_reverse_sweeps"] != 1:
            raise ValueError("Incomplete original physical reverse")
        gradient_rows.append({"iteration": i, "capture": name, "blocks": block_rows,
            "input_pullback": {"sha256": sha(input_raw), "bytes": len(input_raw), "content_key": input_ref["content"]},
            "diagnostics": diagnostics})
    jsave("GRADIENTS_16_RETAINED.json", {"rows": gradient_rows,
        "statistics_scope": "Read-only arithmetic on original returned gradient values; no new reverse",
        "structural_masked_encoder_coordinates": 160, "identifiable_coordinates_claim": False})
    forward_rows = [x for x in capture_rows if x["name"].startswith("call") and x["name"].endswith("_forward")]
    if len(forward_rows) != 80:
        raise ValueError("Original forward capture count differs")
    first_id = int(forward_rows[0]["name"][4:9])
    final_candidates = [x for x in history[-1]["trials"]
                        if x["parameter_id"] == final_id and x["eligible"] and x["status"] == "evaluated"]
    final_trial = min(final_candidates, key=lambda x: x["index"])
    final_first_id = final_trial["operation_ids"][0]
    initial_input = snapshot_input("initial", first_id, summary["baseline_parameter_id"])
    final_input = snapshot_input("final", final_first_id, final_id)
    if (initial_input["original_external_ce"]["display"] != summary["initial_dynamic_ce"]
            or -initial_input["original_ndu_loss"]["display"] != summary["initial_dynamic_ndu"]
            or final_input["original_external_ce"]["display"] != summary["final_dynamic_ce"]
            or -final_input["original_ndu_loss"]["display"] != summary["final_dynamic_ndu"]):
        raise ValueError("Saved policy inputs do not describe the selected original assessments")
    initial_forward = CACHE[f"call{first_id:05d}_forward"]
    initial_id, original_initial_params = parameter_words(
        initial_forward, initial_forward.field(initial_forward.root, "parameters"))
    changes = {}
    for name, item in original_initial_params.items():
        original_array = np.load(io.BytesIO(item["raw"]), allow_pickle=False)
        final_array = np.load(io.BytesIO(final_words[name]["raw"]), allow_pickle=False)
        cohort_array = initial_arrays[name]
        if (original_array.tobytes(order="C") != cohort_array.tobytes(order="C")
                or initial_id != cohort_index["parameter_id"]):
            raise ValueError("Original initial full graph differs from qualified parameter words")
        delta = final_array - original_array
        changes[name] = {"shape": list(final_array.shape), "dtype": final_array.dtype.str,
            "initial_npy_sha256": item["sha256"], "final_npy_sha256": final_words[name]["sha256"],
            "changed_bytes": sum(x != y for x, y in zip(
                original_array.tobytes(order="C"), final_array.tobytes(order="C"))),
            "changed_word_count": sum(struct.pack("<d", float(x)) != struct.pack("<d", float(y))
                for x, y in zip(original_array.reshape(-1), final_array.reshape(-1))),
            "nonzero_numeric_delta_words": int(np.count_nonzero(delta)),
            "maximum_absolute_saved_delta": float(np.max(np.abs(delta))),
            "l2_saved_delta": math.hypot(*(float(x) for x in delta.reshape(-1)))}
    jsave("PARAMETER_BLOCK_CHANGES.json", {"parameter_id_initial": initial_id,
        "parameter_id_final": final_id, "blocks": changes, "total_words": 885,
        "structural_masked_encoder_words": 160, "all_885_identifiable": False,
        "scope": "Saved initial and final words only; no projection, fitting or parameter update recomputed"})
    baseline = read("static_ce00006")
    baseline_plain = baseline.mapping(baseline.root)
    if baseline.plain(baseline_plain["ce"]) != summary["baseline_ce"]:
        raise ValueError("Original separate static baseline differs")
    jsave("policy_inputs/FIXED_BASELINE_ORIGINAL.json", {
        "baseline_parameter_id": summary["baseline_parameter_id"], "ce": fword(summary["baseline_ce"]),
        "deployment_work": 3, "values_original": [baseline.row(baseline_plain["values"], c) for c in range(2)],
        "baseline_independent_of_final_parameters": True})
    menuview, selectedview = read("DEVELOPMENT_MENU_BEFORE_SELECTION"), read("DEVELOPMENT_SELECTION")
    menu, selected = menuview.plain(menuview.root), selectedview.plain(selectedview.root)
    if menu != summary["menu"] or selected["menu"] != menu or selected["selected"] != summary["selection"]:
        raise ValueError("The retained three-entry menu or actual selection differs")
    chosen = max((x for x in menu if x["eligible"]), key=lambda x: (x["ndu"], -x["index"]))
    if chosen != summary["selection"] or selected["new_model_calls_for_selection"] != 0:
        raise ValueError("Original fixed CE eligibility and NDU/index selection differs")
    jsave("DEVELOPMENT_SELECTION.original_extraction.json", selected)
    resultview = read("RESULT")
    if resultview.plain(resultview.root) != summary:
        raise ValueError("Last packed complete result differs from original RESULT.json")
    if capture_rows[-1]["name"] != "RESULT":
        raise ValueError("Final committed capture was not the complete RESULT")
    imports = {}
    for name, module in tuple(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if filename and Path(filename).resolve().is_relative_to(SOURCE):
            imports[name] = str(Path(filename).resolve())
    if set(imports) != {"fg_success_gate", "fg_stage_io", "fg_return_reader", "fg_return_pack"}:
        raise ValueError("A scientific module was unexpectedly imported")
    jsave("COMPLETE_RETURN_READBACKS.json", READ_RECORDS)
    RESULT = {"schema": "hepta.full885.training-original-readback.v1", "passed": True,
        "commit": ARGS["commit"], "original_actual_job": ARGS["actual_normal_h_status"]["job_id"],
        "original_training_outer_manifest_sha256": ARGS["training_outer_manifest_sha256"],
        "original_training_science_manifest_sha256": ARGS["training_science_manifest_sha256"],
        "original_training_archive_sha256": ARGS["training_archive_sha256"],
        "original_training_archive_bytes": ARGS["training_archive_bytes"],
        "source_manifest_sha256": ARGS["source_manifest_sha256"],
        "executor_manifest_sha256": ARGS["executor_manifest_sha256"],
        "original_source_closure_members": 78, "all_original_manifests_and_archive_members_passed": True,
        "original_outer_members": len(outer_manifest["files"]),
        "original_science_members": len(science_manifest["files"]),
        "original_journal_events": len(event_paths), "original_operator_calls": len(after_calls),
        "original_forward_returns": 80, "original_reverse_returns": 16,
        "original_iterations_extracted": len(history), "original_trials": 48, "original_accepted": 16,
        "original_restoration_iterations": 16, "original_ndu_iterations": 0,
        "original_selected": summary["selection"], "original_baseline_ce": summary["baseline_ce"],
        "original_initial_ce": summary["initial_dynamic_ce"], "original_final_ce": summary["final_dynamic_ce"],
        "original_initial_ndu": summary["initial_dynamic_ndu"], "original_final_ndu": summary["final_dynamic_ndu"],
        "final_parameter_id": final_id, "final_original_npy_blocks": 9, "final_original_value_words": 885,
        "qualified_input_arrays_unchanged": 17, "all_885_identifiable": False,
        "structural_masked_encoder_coordinates": 160,
        "initial_policy_input_capture": initial_input["original_captures"],
        "final_policy_input_capture": final_input["original_captures"],
        "saved_policy_input_contexts_per_snapshot": 2, "saved_nodes_per_context": 21,
        "saved_internal_histories_per_context": 5, "saved_C0_feature_rows_per_snapshot": 10,
        "original_C0_coefficient_words_retained": False, "new_C0_calls": 0,
        "deterministic19": "actor-floor-removing relaxation only",
        "floor_corner_tables_per_context": 243, "shared_NN_realizability_proved": False,
        "new_model_calls": 0, "new_counterfactual_solves": 0, "new_parameter_values_generated": 0,
        "complete_return_readbacks": len(READ_RECORDS), "candidate_imports": imports,
        "complete_gate_wall_seconds": gate_wall, "complete_gate_process_cpu_seconds": gate_cpu,
        "scope": "Complete saved original verification and exact-byte extraction, not new scientific evidence"}
    jsave("RESULT.json", RESULT)
    event("readback_passed", {"iterations": 16, "weights": 9, "new_model_calls": 0})
except BaseException as error:
    ERRORS.append({"phase": "readback", "error": repr(error), "traceback": traceback.format_exc()})
    try:
        jsave("FAILURE.json", ERRORS[-1])
    except BaseException as nested:
        ERRORS.append({"phase": "failure_retention", "error": repr(nested)})
finally:
    if os.environ.get("HEPTA_RUNTIME_JOB_ID") != JOB:
        ERRORS.append({"phase": "owner", "error": "Readback runtime identity changed"})
    try:
        jsave("PROCESS.json", {"passed": RESULT is not None and not ERRORS, "errors": list(ERRORS),
            "wall_seconds": time.monotonic()-START, "process_cpu_seconds": time.process_time()-CPU_START,
            "rusage": list(resource.getrusage(resource.RUSAGE_SELF)), "captured_runtime_job": JOB,
            "current_runtime_job": os.environ.get("HEPTA_RUNTIME_JOB_ID")})
    except BaseException as error:
        ERRORS.append({"phase": "process_retention", "error": repr(error)})
    try:
        jsave("FILE_MANIFEST.json", {"files": inventory(ROOT), "errors": list(ERRORS)})
    except BaseException as error:
        ERRORS.append({"phase": "manifest", "error": repr(error)})
    archive, info = ROOT.with_name(ROOT.name + ".original.zip"), None
    try:
        with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as out:
            for p in sorted(ROOT.rglob("*")):
                if p.is_symlink():
                    raise ValueError("Symlink in readback output")
                if p.is_file():
                    out.write(p, p.relative_to(ROOT).as_posix())
        with zipfile.ZipFile(archive) as inp:
            if inp.testzip() is not None:
                raise ValueError("Readback archive CRC failure")
        info = {"path": str(archive), "bytes": archive.stat().st_size, "sha256": fsha(archive)}
    except BaseException as error:
        ERRORS.append({"phase": "archive", "error": repr(error)})
    receipt = {"passed": RESULT is not None and not ERRORS, "errors": list(ERRORS), "archive": info,
               "output": str(ROOT), "original_training_unchanged": True,
               "model_calls": 0, "counterfactual_solves": 0}
    try:
        path, raw = ROOT.with_name(ROOT.name + ".RECEIPT.json"), encoded(receipt)
        with path.open("xb", buffering=0) as out:
            view = memoryview(raw)
            while view:
                n = out.write(view)
                if type(n) is not int or not 0 < n <= len(view):
                    raise OSError("Receipt non-progressing or invalid write")
                view = view[n:]
            os.fsync(out.fileno())
        if path.read_bytes() != raw:
            raise OSError("Receipt exact readback differs")
    except BaseException as error:
        ERRORS.append({"phase": "receipt", "error": repr(error)})
    print(json.dumps({"passed": RESULT is not None and not ERRORS, "errors": ERRORS, "archive": info,
                      "output": str(ROOT), "readbacks": len(READ_RECORDS)}), flush=True)
raise SystemExit(0 if RESULT is not None and not ERRORS else 1)
