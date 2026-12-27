"""Fixed ACT2 B-cache quality adapter; no Torch, training or v2 inference.

Only administrator-registered original/stage/inverse candidates are admitted.
A missing identity is NOT_EVALUATED. A partial native attempt remains UNKNOWN.
PRICE target_class is never interpreted as the binary ACT2 correctness target.
"""
import hashlib
import math
import os
from pathlib import Path
import stat
import struct
from fractions import Fraction

from .errors import canonical, checksum, digest, identifier, integer, loads, need, WeightError
from .native_lifecycle import QUALITY_SCHEMA, TRANSACTION_SCHEMA

CONTRACT_SCHEMA = "hepta.weight.act2-b-cache-quality-contract.v1"
ANALYSIS_KIND = "act2_b_cache_quality.v1"
RESULT_SCHEMA = "hepta.weight.act2-b-cache-quality-result.v1"
CANDIDATE_KIND = "runtime-act2-b-cache-candidate"
CANDIDATE_SCHEMA = "hepta.weight.act2-b-cache-candidate.v1"
PROFILES = ("original_actual", "stage_actual", "inverse_actual")
FUNCTION = "act2_b2_rne"
ROWS = 72
MAX_FILE_BYTES = 4 * 1024 * 1024
MAX_TOTAL_BYTES = 16 * 1024 * 1024
ORIGINAL_INPUTS = ["A","B","RN_q2_result","RN_reference","RN_source","base_bias","base_logits","base_weight","baseline_logits","baseline_result","candidate_manifest","features","inference_source","integrity_source","inverse_actual_native_payload","labels","model_source","noop_source","numeric_profile","restored_actual_evaluation","restored_actual_logits","restored_adapter","semantic_head_source","semantic_protocol","semantic_result","source_adapter","stage_actual_evaluation","stage_actual_logits","stage_actual_native_payload","stage_adapter"]
CACHE_INPUTS = ("capture_result", "capture_binding", "capture_source", "capture_protocol",
                "capture_trace", "BASE", "T", "B_PRODUCT", "LOGITS", "qualified_result",
                "kernel_source", "capture_request", "capture_started", "capture_child",
                "capture_exit", "capture_exit_witness", "capture_stdout", "capture_stderr")
ADAPTER_INPUT = dict(zip(PROFILES, ("source_adapter", "stage_adapter", "restored_adapter")))
LOGIT_INPUT = dict(zip(PROFILES, ("baseline_logits", "stage_actual_logits", "restored_actual_logits")))
V2_INPUT = dict(zip(PROFILES, ("baseline_result", "stage_actual_evaluation", "restored_actual_evaluation")))
FIXED_GATES = {"PRICE32": "ACT2_logits_bytes", "ACT40_raw_correct_min": 20,
               "ACT40_recommendation_cost_max": [1, 2], "ACT40_non_None_coverage_min": 40}
VALID_RECOMMENDATIONS = {"RESEARCH_ONLY_ACT_CANDIDATE", "ESCALATE_RESEARCH_ONLY"}
UNAVAILABLE_RECOMMENDATIONS = {"ESCALATE_OOD_ACTION_LOGIT_SHIFT", "ESCALATE_ONLY_NO_BALANCED_TRAINING"}


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _fields(value, expected, label):
    need(type(value) is dict and set(value) == set(expected),
         "NATIVE_QUALITY_SCHEMA", "Unexpected fields in " + label)


def _identity(value):
    _fields(value, ("bytes", "sha256"), "byte identity")
    integer(value["bytes"], "bytes", 0, MAX_FILE_BYTES)
    checksum(value["sha256"])
    return value


def _descriptor(value):
    _fields(value, ("path", "bytes", "sha256"), "administrator input descriptor")
    _identity({k: value[k] for k in ("bytes", "sha256")})
    need(type(value["path"]) is str, "NATIVE_QUALITY_PATH", "Input path must be administrator text")
    return value


def read_bound(policy, descriptor):
    """Read one administrator descriptor through no-follow directory handles."""
    _descriptor(descriptor)
    path = Path(descriptor["path"])
    need(path.is_absolute() and str(path) == descriptor["path"] and ".." not in path.parts,
         "NATIVE_QUALITY_PATH", "Input path must be normalized and absolute")
    roots = [p for p in policy.inputs if path.is_relative_to(p)]
    need(roots, "NATIVE_QUALITY_PATH", "Quality evidence is outside administrator input roots")
    root = max(roots, key=lambda p: len(p.parts))
    need(path != root, "NATIVE_QUALITY_PATH", "Evidence must be a file")
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    directory = os.open("/", flags | os.O_DIRECTORY)
    try:
        for part in root.parts[1:]:
            next_fd = os.open(part, flags | os.O_DIRECTORY, dir_fd=directory)
            os.close(directory)
            directory = next_fd
        info = os.fstat(directory)
        need(info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022,
             "NATIVE_QUALITY_PATH", "Input authority root has unsafe ownership or permissions")
        relative = path.relative_to(root)
        for part in relative.parts[:-1]:
            next_fd = os.open(part, flags | os.O_DIRECTORY, dir_fd=directory)
            os.close(directory)
            directory = next_fd
            info = os.fstat(directory)
            need(info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022,
                 "NATIVE_QUALITY_PATH", "Evidence directory has unsafe ownership or permissions")
        fd = os.open(relative.name, flags | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(stream.fileno())
            need(stat.S_ISREG(before.st_mode) and before.st_uid in (0, os.geteuid())
                 and before.st_nlink == 1 and not before.st_mode & 0o022
                 and before.st_size == descriptor["bytes"] <= MAX_FILE_BYTES,
                 "NATIVE_QUALITY_FILE", "Expected bounded ordinary administrator evidence")
            raw = stream.read(descriptor["bytes"] + 1)
            after = os.fstat(stream.fileno())
        mark = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        need(mark(before) == mark(after) and pin(raw) == {k: descriptor[k] for k in ("bytes", "sha256")},
             "NATIVE_QUALITY_IDENTITY", "Evidence identity changed")
        return raw
    finally:
        os.close(directory)


def _adapter(raw):
    need(len(raw) == 9988 and struct.unpack_from("<Q", raw)[0] == 464,
         "NATIVE_QUALITY_CANDIDATE", "Fixed adapter extent/header differs")
    head, payload = raw[:472], raw[472:]
    tensors = loads(raw[8:472])
    need(type(tensors) is dict, "NATIVE_QUALITY_CANDIDATE", "Expected fixed tensor header")
    intervals = []
    for name, value in tensors.items():
        if name == "__metadata__":
            continue
        need(type(value) is dict and value.get("dtype") == "F32"
             and type(value.get("shape")) is list and all(type(n) is int and n >= 0 for n in value["shape"]),
             "NATIVE_QUALITY_CANDIDATE", "Expected dense F32 tensors")
        a, b = value["data_offsets"]
        need(type(a) is int and type(b) is int and 0 <= a <= b <= 9516
             and b-a == 4 * math.prod(value["shape"]), "NATIVE_QUALITY_CANDIDATE", "Invalid tensor interval")
        intervals.append((a, b))
    intervals.sort()
    need(len(intervals) == 6 and intervals[0][0] == 0 and intervals[-1][1] == 9516
         and all(intervals[i-1][1] == intervals[i][0] for i in range(1, 6)),
         "NATIVE_QUALITY_CANDIDATE", "Adapter tensor coverage differs")
    return head, payload


def candidate_metadata(name, input_pins):
    """Pure descriptor construction; creates no artifact or execution permission."""
    need(name in PROFILES, "NATIVE_QUALITY_CANDIDATE", "Unregistered profile")
    return {"schema": CANDIDATE_SCHEMA, "profile": name,
            "adapter": input_pins[ADAPTER_INPUT[name]],
            "qualified_result": input_pins["qualified_result"],
            "semantic_evaluation": input_pins[V2_INPUT[name]],
            "source_adapter": input_pins["source_adapter"]}


def candidate_key(name, artifact, metadata):
    return digest({"profile": name, "artifact": artifact, "metadata": metadata})


def _finite_words(raw):
    need(len(raw) % 4 == 0 and all(math.isfinite(v[0]) for v in struct.iter_unpack("<f", raw)),
         "NATIVE_QUALITY_NUMERICAL_DOMAIN", "Fixed cache must contain finite F32 words")


def _capture_terminal(raw, binding):
    names = {"request.json": "capture_request", "started.json": "capture_started",
             "child.json": "capture_child", "exit.json": "capture_exit",
             "exit.witness.json": "capture_exit_witness", "stdout.log": "capture_stdout",
             "stderr.log": "capture_stderr"}
    need(set(binding["durable_files"]) == set(names), "NATIVE_QUALITY_CAPTURE", "Incomplete capture provenance")
    for old, key in names.items():
        need(binding["durable_files"][old] == pin(raw[key]),
             "NATIVE_QUALITY_CAPTURE", "Capture terminal file identity differs")
    request, started, child = (loads(raw[k]) for k in ("capture_request", "capture_started", "capture_child"))
    end, witness = loads(raw["capture_exit"]), loads(raw["capture_exit_witness"])
    job, nonce = binding["capture_job_id"], binding["capture_terminal"]["launch_nonce"]
    need(all(x["job_id"] == job and x["launch_nonce"] == nonce for x in (request, started, end, witness))
         and witness["exit_sha256"] == pin(raw["capture_exit"])["sha256"]
         and witness["terminal_publication_protocol"] == end["terminal_publication_protocol"] == 1,
         "NATIVE_QUALITY_CAPTURE", "Capture witness does not bind the original job")
    need(end["exit_code"] == 0 and end["cancelled"] is False and end["timed_out"] is False
         and end["output_complete"] is True and end["output_durable"] is True
         and type(child["pid"]) is int and child["pid"] > 0 and type(child["identity"]) is dict,
         "NATIVE_QUALITY_CAPTURE", "Capture lacks a successful original terminal")
    for stream, key in (("stdout", "capture_stdout"), ("stderr", "capture_stderr")):
        need(end["log_errors"][stream] is None and end["log_synced"][stream] is True
             and end["log_truncated"][stream] is False
             and end["log_bytes"][stream] == {"seen": len(raw[key]), "stored": len(raw[key])},
             "NATIVE_QUALITY_CAPTURE", "Capture logs are incomplete")
    need(binding["capture_terminal"] == {"cancelled": False, "complete": True, "durable": True,
                                        "exit_code": 0, "launch_nonce": nonce, "timed_out": False}
         and binding["original_exit_witness_required"] is True
         and binding["missing_or_unknown_terminal_is_refused"] is True,
         "NATIVE_QUALITY_CAPTURE", "Capture trust scope differs")


def validate_cache(raw, contract):
    """Bind retained evidence only; no reference arithmetic or inference."""
    pins = {name: pin(value) for name, value in raw.items()}
    capture, binding, qualified = (loads(raw[k]) for k in ("capture_result", "capture_binding", "qualified_result"))
    need(capture["status"] == "passed" and capture["phase"] == "complete" and not capture["failures"]
         and capture["complete_rows"] == ROWS and capture["counts"]["head_returns"] == ROWS
         and capture["parameter_words_unchanged"] is True,
         "NATIVE_QUALITY_CAPTURE", "Capture is not the completed fixed cache")
    need(capture["inputs_before"] == capture["inputs_after"] == {k: pins[k] for k in ORIGINAL_INPUTS}
         and capture["sources_before"] == capture["sources_after"],
         "NATIVE_QUALITY_CAPTURE", "Capture source/input evidence is incomplete")
    need(binding["schema"] == "hepta.act2-cache-trusted-capture-binding.v1"
         and binding["capture_result"] == pins["capture_result"]
         and binding["protocol"] == capture["protocol"] == pins["capture_protocol"]
         and binding["inputs_after"] == capture["inputs_after"] and binding["captures"] == ROWS,
         "NATIVE_QUALITY_CAPTURE", "Cache binding belongs to another capture")
    _capture_terminal(raw, binding)
    fk = capture["function_cache_key"]
    need(fk["schema"] == "hepta.actual-act2-fixed-base-A-cache-key.v1"
         and fk["B_is_function_dependency"] is False
         and fk["support"] == {"A_columns": list(range(64)), "B_rows": [0, 1], "feature_width": 256, "rows": ROWS}
         and fk["materialization"] == ["actual_base_linear", "actual_A_linear", "actual_B_linear", "eager_tensor_add"],
         "NATIVE_QUALITY_CACHE", "Unsupported function-cache support or materialization")
    need(fk["dependencies"] == {k: pins[k] for k in ("A", "base_bias", "base_weight", "features",
                                                   "model_source", "numeric_profile")}
         and fk["capture_source"] == pins["capture_source"] == capture["source"]
         and fk["actual_BASE"] == pins["BASE"] and fk["actual_T"] == pins["T"]
         and fk["numeric_configuration"] == capture["numeric_profile"]
         and fk["libm_identity"] == capture["libm_identity"],
         "NATIVE_QUALITY_CACHE", "Function-cache dependency differs")
    need(pin(canonical(fk)) == capture["function_cache_key_identity"] == binding["function_cache_key_identity"]
         and digest(fk) == contract["function_cache_key_sha256"],
         "NATIVE_QUALITY_CACHE", "Function-cache digest differs")
    for key, length in (("BASE", 576), ("T", 288), ("B_PRODUCT", 576), ("LOGITS", 576),
                        ("features", 73728), ("base_weight", 2048), ("base_bias", 8), ("A", 256), ("B", 8)):
        need(len(raw[key]) == length, "NATIVE_QUALITY_CACHE", "Cache extent differs", field=key)
        _finite_words(raw[key])
    for key in ("BASE", "T", "B_PRODUCT", "LOGITS"):
        need(capture["outputs"][key] == pins[key] == binding["cache_files"][key+".private.f32le"],
             "NATIVE_QUALITY_CACHE", "Actual cached outputs differ")
    need(pin(raw["capture_trace"]) == binding["cache_files"]["CAPTURE_TRACE.private.json"],
         "NATIVE_QUALITY_CACHE", "Actual capture trace differs")
    trace = loads(raw["capture_trace"])["rows"]
    need(len(trace) == ROWS, "NATIVE_QUALITY_CACHE", "Incomplete capture trace")
    for i, row in enumerate(trace):
        need(row["index"] == i and row["order"] == ["base", "A", "B", "head"],
             "NATIVE_QUALITY_CACHE", "Capture row order differs")
        parts = {"feature": raw["features"][1024*i:1024*(i+1)],
                 "base": raw["BASE"][8*i:8*(i+1)], "A_output": raw["T"][4*i:4*(i+1)],
                 "B_input": raw["T"][4*i:4*(i+1)], "B_output": raw["B_PRODUCT"][8*i:8*(i+1)],
                 "logits": raw["LOGITS"][8*i:8*(i+1)]}
        need(all(row[k] == pin(value) for k, value in parts.items()),
             "NATIVE_QUALITY_CACHE", "Capture trace does not bind exact row bytes")
    need(raw["BASE"] == raw["base_logits"] == raw["stage_actual_logits"]
         and raw["LOGITS"] == raw["baseline_logits"] == raw["restored_actual_logits"],
         "NATIVE_QUALITY_CACHE", "Historical complete output vectors differ")
    need(qualified["passed"] is True and qualified["phase"] == "complete" and not qualified["failures"]
         and qualified["Core_top_level_observed"] == qualified["native_top_level_observed"] == 444
         and qualified["four_projection_exact_matches"] is True
         and qualified["actual_Torch_products_and_logits_exact_before_native"] is True
         and qualified["capture_binding"] == pins["capture_binding"]
         and qualified["sources_before"] == qualified["sources_after"]
         and qualified["sources_before"]["B2_PROGRAM.hia"] == pins["kernel_source"]
         and qualified["inputs_before"] == qualified["inputs_after"] == {k: pins[k] for k in ORIGINAL_INPUTS},
         "NATIVE_QUALITY_QUALIFICATION", "Original native numerical qualification is unavailable")
    key = qualified["decision_evidence_key"]
    need(key["schema"] == "hepta.act2-byte-bound-decision-evidence-key.v1"
         and key["new_v2_evaluation"] is False
         and key["dependencies"] == {k: pins[k] for k in ("labels", "candidate_manifest", "numeric_profile",
                                                         "inference_source", "semantic_protocol")}
         and key["logit_profiles"] == {k: pins[LOGIT_INPUT[k]] for k in PROFILES}
         and pin(canonical(key)) == qualified["decision_evidence_key_identity"]
         and digest(key) == contract["decision_evidence_key_sha256"],
         "NATIVE_QUALITY_CALIBRATION", "Historical v2 dependency identity differs")
    head, payload = _adapter(raw["source_adapter"])
    need(payload[:256] == raw["A"] and payload[256:264] == raw["B"]
         and payload == raw["inverse_actual_native_payload"]
         and raw["restored_adapter"] == raw["source_adapter"],
         "NATIVE_QUALITY_CANDIDATE", "Original A/B/source adapter provenance differs")
    for name in PROFILES:
        candidate = raw[ADAPTER_INPUT[name]]
        h, p = _adapter(candidate)
        need(h == head and p[:256] == payload[:256] and p[264:] == payload[264:],
             "NATIVE_QUALITY_CANDIDATE", "Candidate changes outside the two permitted B words")
        if name == "stage_actual":
            need(p[256:264] == bytes(8) and p == raw["stage_actual_native_payload"],
                 "NATIVE_QUALITY_CANDIDATE", "Stage is not the original actual two-word control")
        old = qualified["profiles"][name]
        need(old["adapter"] == pin(candidate) and old["payload"] == pin(p)
             and old["B"] == pin(p[256:264]) and old["expected_logits"] == pins[LOGIT_INPUT[name]],
             "NATIVE_QUALITY_CANDIDATE", "Candidate was not in the original qualified domain")
    return {"pins": pins, "capture": capture, "qualified": qualified, "decision_key": key, "function_key": fk}


def validate_v2(raw, bound):
    """Validate whole historical records. OOD is unavailable, never implicit coverage."""
    labels, manifest, old = (loads(raw[k]) for k in ("labels", "candidate_manifest", "semantic_protocol"))
    key = bound["decision_key"]
    need(labels["schema"] == "original72-frozen-labels-v1"
         and labels["capture_manifest_sha256"] == old["label_binding"]["capture_manifest_sha256"]
         and labels["original_index_sha256"] == old["label_binding"]["original_index_sha256"]
         and labels["labels_recomputed_from_new_parent"] is False,
         "NATIVE_QUALITY_LABELS", "Historical label population differs")
    rows = labels["rows"]
    need(len(rows) == ROWS and [x["index"] for x in rows] == list(range(ROWS))
         and [x["role"] for x in rows] == ["PRICE"]*32+["ACT"]*40
         and all(type(x["parent_correct"]) is bool for x in rows)
         and sum(x["parent_correct"] for x in rows[32:]) == 20,
         "NATIVE_QUALITY_LABELS", "Fixed 32/40 label axis differs")
    profile = manifest["action_training_profile"]
    need(manifest["candidate_id"] == old["candidate_id"]
         and profile["profile_id"] == old["action_profile_id"] == key["profile_id"]
         and profile["action_temperature_training_only"] == old["temperature"] == key["temperature"]
         and profile["action_optimizer_admitted"] is True
         and profile["model_promotion"] is False and profile["action_head_trade_permission"] is False
         and profile["labels"] == {"ACT_correct": 20, "ESCALATE_wrong": 20}
         and digest({k: v for k, v in profile.items() if k != "profile_id"}) == profile["profile_id"],
         "NATIVE_QUALITY_CALIBRATION", "Frozen action support/profile differs")
    records = {name: loads(raw[V2_INPUT[name]]) for name in PROFILES}
    original = records["original_actual"]
    need(original["numeric_profile"] == bound["capture"]["numeric_profile"]
         and original["libm_identity"] == bound["capture"]["libm_identity"],
         "NATIVE_QUALITY_CALIBRATION", "Historical numeric environment differs from capture")
    for name, record in records.items():
        vector = raw[LOGIT_INPUT[name]]
        need(record["status"] == "passed" and len(record["v2_observations"]) == ROWS
             and len(record["rows"]) == ROWS
             and record["numeric_profile"] == original["numeric_profile"]
             and record["libm_identity"] == original["libm_identity"],
             "NATIVE_QUALITY_CALIBRATION", "Historical v2 record is incomplete or from another environment")
        for i, item in enumerate(record["v2_observations"]):
            action = int(struct.unpack_from("<f", vector, 8*i+4)[0] > struct.unpack_from("<f", vector, 8*i)[0])
            report, probability = item["inference_report"], item["v2_ACT_probability"]
            need(item["index"] == i and item["raw_action"] == action
                 and record["rows"][i]["saved_logits" if name == "original_actual" else "actual_logits"] == pin(vector[8*i:8*i+8]),
                 "NATIVE_QUALITY_CALIBRATION", "Historical row does not bind actual full-vector bytes")
            if probability is None or item["recommendation"] in UNAVAILABLE_RECOMMENDATIONS:
                raise WeightError("CALIBRATION_EVIDENCE_UNAVAILABLE",
                                  "Frozen quality domain has missing support or OOD evidence")
            need(type(probability) is float and math.isfinite(probability) and 0 <= probability <= 1
                 and item["recommendation"] in VALID_RECOMMENDATIONS
                 and report["action_correct_probs"] == [probability]
                 and report["recommendations"] == [item["recommendation"]]
                 and report["training_only_temperature"] == key["temperature"]
                 and report["frozen_profile_id"] == key["profile_id"]
                 and report["model_or_trade_permission"] is False
                 and report["status"] == "FROZEN_TRAIN_TEMPERATURE_RESEARCH_ONLY"
                 and report["ood_abstentions"] == 0
                 and item["recommendation"] == ("RESEARCH_ONLY_ACT_CANDIDATE" if probability >= 5/6
                                                 else "ESCALATE_RESEARCH_ONLY"),
                 "NATIVE_QUALITY_CALIBRATION", "Historical probability/recommendation identity differs")
            support = report["action_support_diagnostic"]
            need(support["frozen_profile_id"] == key["profile_id"] and support["labels"] == profile["labels"]
                 and support["action_optimizer_admitted"] is True and support["diagnostic_only"] is True
                 and support["reason"] is None,
                 "NATIVE_QUALITY_CALIBRATION", "Training-support evidence is unavailable")
            if i >= 32:
                need(item["parent_correct"] == rows[i]["parent_correct"]
                     and item["target"] == int(not rows[i]["parent_correct"]),
                     "NATIVE_QUALITY_LABELS", "ACT2 target must derive from parent correctness")
    need(original["v2_observations"] == records["inverse_actual"]["v2_observations"],
         "NATIVE_QUALITY_CALIBRATION", "Complete original/inverse v2 records differ")
    return rows, records


def quality_decision(vector, name, raw, labels, records):
    """Compute gates from actual complete native output; never trust saved passed flags."""
    need(len(vector) == 576, "NATIVE_QUALITY_OUTPUT", "Quality output is incomplete")
    _finite_words(vector)
    need(vector == raw[LOGIT_INPUT[name]], "CALIBRATION_EVIDENCE_UNAVAILABLE",
         "Actual whole-vector output has no admitted historical v2 evidence")
    saved = records[name]["v2_observations"]
    correct = covered = 0
    cost = Fraction()
    for i in range(32, ROWS):
        z0, z1 = struct.unpack_from("<ff", vector, 8*i)
        action = int(z1 > z0)
        target = int(not labels[i]["parent_correct"])
        item = saved[i]
        need(item["raw_action"] == action and item["target"] == target,
             "NATIVE_QUALITY_CALIBRATION", "Historical v2 action does not bind actual native words")
        recommendation, probability = item["recommendation"], item["v2_ACT_probability"]
        need(probability is not None and recommendation in VALID_RECOMMENDATIONS,
             "CALIBRATION_EVIDENCE_UNAVAILABLE", "Calibration or coverage evidence is unavailable")
        correct += int(action == target)
        covered += 1
        if recommendation == "ESCALATE_RESEARCH_ONLY":
            cost += Fraction(1, 2)
        elif recommendation == "RESEARCH_ONLY_ACT_CANDIDATE":
            cost += Fraction(0 if labels[i]["parent_correct"] else 3)
        else:
            raise WeightError("CALIBRATION_EVIDENCE_UNAVAILABLE", "Unknown recommendation schema")
    cost /= 40
    gates = {"PRICE32_ACT2_logits_byte_preserved": vector[:256] == raw["baseline_logits"][:256],
             "ACT40_raw_correct_not_lower": correct >= 20,
             "ACT40_recommendation_cost_not_higher": cost <= Fraction(1, 2),
             "ACT40_coverage_not_lower": covered >= 40}
    return {"status": "EVALUATED", "decision": "ACCEPT" if all(gates.values()) else "REJECT",
            "gates": gates, "ACT40_raw_correct": correct, "ACT40_v2_covered": covered,
            "ACT40_recommendation_cost": [cost.numerator, cost.denominator]}


class NativeQualityAdapter:
    """One quality-only session, fixed administrator cache and three allowed candidates."""

    def __init__(self, native, policy, contract_descriptor):
        need(native.schema in (QUALITY_SCHEMA, TRANSACTION_SCHEMA), "NATIVE_QUALITY_PROFILE", "Quality-only lifecycle schema required")
        self.native, self.policy = native, policy
        self.descriptor = loads(canonical(contract_descriptor))
        _descriptor(self.descriptor)
        need(self.descriptor["sha256"] == native.profile["quality_contract_sha256"],
             "NATIVE_QUALITY_PROFILE", "Contract is not the administrator lifecycle contract")

    def _snapshot(self, selected):
        contract_raw = read_bound(self.policy, self.descriptor)
        contract = loads(contract_raw)
        _fields(contract, ("schema", "input_files", "candidates", "function_cache_key_sha256",
                           "decision_evidence_key_sha256", "kernel", "gates"), "quality contract")
        need(contract["schema"] == CONTRACT_SCHEMA and contract["gates"] == FIXED_GATES,
             "NATIVE_QUALITY_SCHEMA", "Unsupported cache/gate contract")
        checksum(contract["function_cache_key_sha256"])
        checksum(contract["decision_evidence_key_sha256"])
        files = contract["input_files"]
        _fields(files, set(ORIGINAL_INPUTS) | set(CACHE_INPUTS), "complete cache inputs")
        need(sum(_descriptor(x)["bytes"] for x in files.values()) <= MAX_TOTAL_BYTES,
             "NATIVE_QUALITY_LIMIT", "Complete evidence exceeds the fixed admission bound")
        raw = {name: read_bound(self.policy, item) for name, item in files.items()}
        bound = validate_cache(raw, contract)
        labels, records = validate_v2(raw, bound)
        _fields(contract["candidates"], PROFILES, "fixed candidate registry")
        chosen = None
        keys = set()
        for name in PROFILES:
            item = contract["candidates"][name]
            _fields(item, ("key", "artifact", "metadata"), "candidate registration")
            _fields(item["artifact"], ("id", "sha256", "uri"), "official candidate artifact")
            expected = candidate_metadata(name, bound["pins"])
            need(item["metadata"] == expected and item["key"] == candidate_key(name, item["artifact"], expected),
                 "NATIVE_QUALITY_CANDIDATE", "Candidate registration/provenance differs")
            need(item["key"] not in keys, "NATIVE_QUALITY_CANDIDATE", "Candidate selectors must be distinct")
            keys.add(item["key"])
            if selected == item["key"]:
                chosen = (name, item)
        need(chosen is not None, "UNQUALIFIED_CANDIDATE", "Candidate is outside the administrator registry")
        name, item = chosen
        role = self.native.profile["roles"]["quality"]
        service = self.native._service(role["service"])
        candidate, metadata = service.store.get(item["artifact"], kind=CANDIDATE_KIND)
        need(metadata == item["metadata"] and candidate == raw[ADAPTER_INPUT[name]]
             and item["artifact"]["sha256"] == pin(candidate)["sha256"],
             "NATIVE_QUALITY_CANDIDATE", "Official candidate differs from the complete approved adapter")
        kernel = contract["kernel"]
        _fields(kernel, ("function", "source_sha256", "native_image", "signature", "abi_sha256"), "kernel")
        _identity(kernel["native_image"])
        checksum(kernel["source_sha256"])
        checksum(kernel["abi_sha256"])
        need(kernel["function"] == FUNCTION and role["functions"] == [FUNCTION]
             and pin(raw["kernel_source"])["sha256"] == kernel["source_sha256"]
             and kernel["native_image"] == bound["qualified"]["native_image"],
             "NATIVE_QUALITY_KERNEL", "Kernel differs from the numerical qualification")
        image, metadata = service.store.get(role["expected_artifact"], kind="native")
        need(pin(image) == kernel["native_image"] and metadata["output_kind"] == "shared"
             and metadata["signatures"].get(FUNCTION) == kernel["signature"]
             and digest(metadata["signatures"]) == kernel["abi_sha256"],
             "NATIVE_QUALITY_KERNEL", "Actual image/signature differs from the admitted kernel")
        profile = self.native.profile
        need(profile["program_manifest_sha256"] == kernel["source_sha256"]
             and profile["evidence_sha256"] == bound["pins"]["qualified_result"]["sha256"]
             and profile["control_profile_sha256"] == bound["decision_key"]["profile_id"]
             and profile["parameter_sha256"] == bound["pins"]["source_adapter"]["sha256"],
             "NATIVE_QUALITY_PROFILE", "Lifecycle identities do not bind this cache/control/source")
        return {"contract_raw": contract_raw, "contract": contract, "raw": raw, "bound": bound,
                "name": name, "candidate": item, "candidate_bytes": candidate,
                "labels": labels, "records": records, "service": service, "image": pin(image),
                "image_metadata": loads(canonical(metadata))}

    def _after(self, snapshot):
        need(read_bound(self.policy, self.descriptor) == snapshot["contract_raw"],
             "NATIVE_QUALITY_IDENTITY", "Administrator contract changed during the batch")
        for name, descriptor in snapshot["contract"]["input_files"].items():
            need(read_bound(self.policy, descriptor) == snapshot["raw"][name],
                 "NATIVE_QUALITY_IDENTITY", "Evidence changed during the batch")
        item, service = snapshot["candidate"], snapshot["service"]
        raw, metadata = service.store.get(item["artifact"], kind=CANDIDATE_KIND)
        need(raw == snapshot["candidate_bytes"] and metadata == item["metadata"],
             "NATIVE_QUALITY_CANDIDATE", "Official candidate changed during the batch")
        image, metadata = service.store.get(
            self.native.profile["roles"]["quality"]["expected_artifact"], kind="native")
        need(pin(image) == snapshot["image"]
             and canonical(metadata) == canonical(snapshot["image_metadata"]),
             "NATIVE_QUALITY_KERNEL", "Image or complete metadata changed during the batch")

    def _output(self, result, inputs, service, lease):
        need(type(result) is dict and result.get("termination_confirmed") is True
             and result.get("artifact") == lease["artifact"] and result.get("generation") == lease["generation"],
             "UNKNOWN_OPERATION_STATE", "Native termination/lease evidence is unavailable")
        need(result.get("status") == "returned" and result.get("values") == [0],
             "NATIVE_QUALITY_KERNEL", "Native arithmetic did not return successful status")
        buffers = result.get("buffers")
        need(type(buffers) is list and len(buffers) == 2, "NATIVE_QUALITY_OUTPUT", "Native buffers are incomplete")
        actual = {}
        for buffer in buffers:
            _fields(buffer, ("argument", "kind", "byte_length", "sha256", "artifact"), "captured native buffer")
            argument = buffer["argument"]
            need(type(argument) is int and argument in (0, 1) and argument not in actual,
                 "NATIVE_QUALITY_OUTPUT", "Unexpected captured buffer")
            data, metadata = service.store.get(buffer["artifact"], kind="invocation-buffer")
            need(buffer["kind"] == ("readbuf" if argument == 0 else "mutbuf")
                 and len(data) == buffer["byte_length"] == (20 if argument == 0 else 8)
                 and buffer["sha256"] == pin(data)["sha256"] == buffer["artifact"]["sha256"]
                 and metadata == {"lease": lease["id"], "generation": lease["generation"],
                    "artifact": lease["artifact"], "function": FUNCTION, "argument": argument,
                    "termination_confirmed": True},
                 "NATIVE_QUALITY_OUTPUT", "Captured buffer provenance differs")
            actual[argument] = data
        need(actual[0] == inputs, "NATIVE_QUALITY_OUTPUT", "Read buffer changed during native execution")
        return actual[1]

    def _result(self, request, *, status, reason=None, confirmed=0):
        return {"schema": RESULT_SCHEMA, "session_id": self.native.session_id,
                "request_sha256": digest(request), "contract_sha256": self.descriptor["sha256"],
                "candidate_key": request["candidate_key"], "status": status, "decision": None,
                "reason": reason, "native_rows_confirmed": confirmed, "model_calls": 0,
                "reference_calls": 0, "v2_recomputed": 0, "training_steps": 0,
                "full_native_model": False, "new_holdout": False, "production_eligible": False,
                "PRICE_gate_is_ACT2_logits_not_PRICE_forecast": True,
                "v2_mode": "historical_exact_identity"}

    def analyze(self, params, *, request_id):
        need(self.native.schema == QUALITY_SCHEMA, "UNSUPPORTED_OPERATION",
             "Transaction sessions expose the combined controller only")
        with self.native._locked():
            return self._analyze_locked(params, request_id=request_id)

    def _analyze_locked(self, params, *, request_id, actual_candidate=None):
        params = loads(canonical(params))
        _fields(params, ("analysis_kind", "expected_contract_sha256", "candidate_ref"), "quality request")
        _fields(params["candidate_ref"], ("key",), "candidate selector")
        need(params["analysis_kind"] == ANALYSIS_KIND, "UNSUPPORTED_OPERATION", "Unsupported native analysis")
        checksum(params["expected_contract_sha256"])
        checksum(params["candidate_ref"]["key"])
        identifier(request_id, "request_id")
        request = {"session_id": self.native.session_id, "request_id": request_id,
                   "contract_sha256": params["expected_contract_sha256"],
                   "candidate_key": params["candidate_ref"]["key"]}
        need(request["contract_sha256"] == self.descriptor["sha256"],
             "NATIVE_QUALITY_IDENTITY", "Caller contract expectation differs from administrator authority")
        if self.native.schema == TRANSACTION_SCHEMA:
            _fields(actual_candidate, ("bytes", "source"), "actual transaction candidate")
            need(type(actual_candidate["bytes"]) is bytes and len(actual_candidate["bytes"]) == 9988
                 and type(actual_candidate["source"]) is dict
                 and len(canonical(actual_candidate["source"])) <= 2048,
                 "NATIVE_TRANSACTION_SOURCE", "Complete bounded native candidate provenance required")
            request["actual_candidate"] = {"adapter": pin(actual_candidate["bytes"]),
                                           "source": loads(canonical(actual_candidate["source"]))}
        else:
            need(actual_candidate is None, "NATIVE_TRANSACTION_SOURCE", "Ordinary quality has no injected candidate")
        native, key = self.native, digest(request_id)
        stem = "quality-" + key
        plan = native._execution_plan_locked()
        intent = native._read(stem+".intent.json", optional=True)
        done = native._read(stem+".done.json", optional=True)
        refusal = native._read(stem+".not-evaluated.json", optional=True)
        if intent is not None:
            need(intent["request"] == request, "IDEMPOTENCY_CONFLICT", "Quality key has different content")
            if done is not None:
                need(done["request_sha256"] == digest(request), "NATIVE_RECORD", "Quality receipt differs")
                return done["result"]
            prior = native._read(stem+".unknown.json", optional=True)
            if prior is not None:
                need(prior["request_sha256"] == digest(request), "NATIVE_RECORD", "Unknown receipt differs")
            return prior["result"] if prior is not None else self._result(
                request, status="UNKNOWN", reason="ORIGINAL_QUALITY_ATTEMPT_UNFINISHED")
        need(done is None, "NATIVE_RECORD", "Quality receipt has no original intent")
        if refusal is not None:
            need(refusal["request"] == request, "IDEMPOTENCY_CONFLICT", "Quality key has different content")
            return refusal["result"]
        for path in native.root.glob("quality-*.intent.json"):
            if native._read(path.name.replace(".intent.json", ".done.json"), optional=True) is None:
                return self._result(request, status="UNKNOWN", reason="EARLIER_QUALITY_ATTEMPT_UNFINISHED")
        try:
            need(native._available_calls_locked() >= ROWS,
                 "NATIVE_BUDGET", "The complete 72-row budget is required before the first invocation")
            snapshot = self._snapshot(request["candidate_key"])
            if actual_candidate is not None:
                need(actual_candidate["bytes"] == snapshot["candidate_bytes"],
                     "NATIVE_TRANSACTION_SOURCE", "Actual native bytes differ from the registered candidate")
                # Compute from the actual returned buffer, after complete identity matching.
                snapshot["candidate_bytes"] = actual_candidate["bytes"]
            row_keys = ["quality." + digest(request) + "." + str(i) for i in range(ROWS)]
            lease_record = native._read("role-quality.done.json")
            lease_intent = native._read("role-quality.intent.json")
            need(lease_record["request_sha256"] == digest(lease_intent),
                 "NATIVE_QUALITY_PROFILE", "Original role acquisition receipt differs")
            lease = lease_record["lease"]
            role = native.profile["roles"]["quality"]
            need(lease["slot"] == role["target_slot"] and lease["generation"] == role["expected_generation"]
                 and lease["artifact"] == role["expected_artifact"],
                 "NATIVE_QUALITY_PROFILE", "Quality lease differs from the original role plan")
        except Exception as error:
            reason = getattr(error, "code", "EVIDENCE_UNAVAILABLE")
            status = "UNKNOWN" if reason in {"UNKNOWN_OPERATION_STATE", "NATIVE_OPEN_UNKNOWN"} else "NOT_EVALUATED"
            result = self._result(request, status=status, reason=reason)
            result["error_type"] = type(error).__name__
            native._write(stem+".not-evaluated.json", {"request": request, "result": result})
            return result
        intent = {"schema": CONTRACT_SCHEMA+"/intent", "request": request, "plan_sha256": digest(plan),
                  "candidate": snapshot["candidate"], "function_cache_key_sha256":
                  snapshot["contract"]["function_cache_key_sha256"],
                  "decision_evidence_key_sha256": snapshot["contract"]["decision_evidence_key_sha256"],
                  "input_pins": snapshot["bound"]["pins"], "row_request_ids": row_keys,
                  "budget_reserved_before_first_call": ROWS, "lease": lease}
        native._write(stem+".intent.json", intent)
        confirmed, outputs, native_records = 0, [], []
        try:
            payload = snapshot["candidate_bytes"][472:]
            for i, row_id in enumerate(row_keys):
                inputs = snapshot["raw"]["BASE"][8*i:8*i+8] + snapshot["raw"]["T"][4*i:4*i+4] + payload[256:264]
                call = {"role": "quality", "function": FUNCTION,
                        "arguments": [{"bytes_hex": inputs.hex()}, {"bytes_hex": (b"\xa5"*8).hex()}]}
                response = native._invoke_locked(call, request_id=row_id)
                output = self._output(response, inputs, snapshot["service"], lease)
                outputs.append(output)
                native_records.append({"row": i, "request_id": row_id, "input": pin(inputs), "output": pin(output),
                                       "response_sha256": digest(response)})
                confirmed += 1
            vector = b"".join(outputs)
            self._after(snapshot)
            decision = quality_decision(vector, snapshot["name"], snapshot["raw"],
                                        snapshot["labels"], snapshot["records"])
            result = self._result(request, status="EVALUATED", confirmed=confirmed)
            result.update(decision)
            evaluation = {"contract_sha256": self.descriptor["sha256"],
                          "function_cache_key_sha256": snapshot["contract"]["function_cache_key_sha256"],
                          "candidate_key": request["candidate_key"], "kernel_image": snapshot["image"],
                          "lease": lease, "logits": pin(vector),
                          "decision_evidence_key_sha256": snapshot["contract"]["decision_evidence_key_sha256"]}
            result["evaluation_key"] = digest(evaluation)
            result["function_cache_key_sha256"] = evaluation["function_cache_key_sha256"]
            result["source_inputs_before_after_equal"] = True
            result["logits"] = pin(vector)
            result["logits_artifact"] = snapshot["service"].store.put(vector, "runtime-act2-b-cache-logits",
                {"schema": RESULT_SCHEMA+"/logits", "evaluation_key": result["evaluation_key"],
                 "session_id": native.session_id, "request_sha256": digest(request)})
            result["profile"] = snapshot["name"]
            native._write(stem+".rows.json", {"request_sha256": digest(request), "rows": native_records})
            native._write(stem+".done.json", {"request_sha256": digest(request), "evaluation": evaluation,
                                            "result": result})
            return result
        except Exception as error:
            # No retry, alternate key, release, model REJECT or invented terminal.
            result = self._result(request, status="UNKNOWN",
                reason=getattr(error, "code", "INCOMPLETE_NATIVE_QUALITY_ATTEMPT"), confirmed=confirmed)
            result["error_type"] = type(error).__name__
            native._write(stem+".unknown.json", {"request_sha256": digest(request), "rows": native_records,
                                               "result": result})
            return result
