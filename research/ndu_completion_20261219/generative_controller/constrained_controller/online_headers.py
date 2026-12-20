"""Target-free input, gate, model and completed-run admission for raw online calls."""
import math

from freeze_decisions import MODEL_REVISION, need, sha
from .artifact_io import MAX_DECODED, MAX_PARTS, PART_BYTES, same_identity
from .contracts import CORE, PRIMARY, read_plan
from .data import finite_nonnegative
from .fitting import PLAN_SHA256
from .inference import ARITHMETIC
from .online_semantics import POLICIES
from .raw_validation import mask_bytes

INPUT_SHA256 = "0d5d9b9a50d9e9ea36e83a3d18e494b16db40beba67909a297efdcec1d1d8e01"
FROZEN_NAMES = ("INPUTS.json", "ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json")
BOUND_NAMES = ("OUTPUTS.json", "DECISIONS.json", "POLICY_RUNS.json", "TOKEN_BYTES.json", "TOKENIZER_ADMISSION.json",
               "PROCESSOR_PREFLIGHT.json", "DECODER_SOURCE_MANIFEST.json", "INPUTS.json", "PLAN.json",
               "ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json")


def admit_headers(values, identities, source_sha):
    plan, inputs, gate, marker = (values[name] for name in ("PLAN.json", *FROZEN_NAMES))
    runtime, fixed = values["RUN_MANIFEST.json"], values["PREDICTIONS_FIXED_BEFORE_SCORING.json"]
    critic_plan, _ = read_plan()
    need(plan["schema"] == "hepta.ndu.constrained-online-comparison-plan.v1" and tuple(plan["policies"]) == POLICIES, "fixed raw online plan/policies")
    need(identities["INPUTS.json"]["sha256"] == INPUT_SHA256 and identities["INPUTS.json"]["bytes"] == 7823, "fixed raw online input bytes")
    need(set(inputs) == {"schema", "source_license", "target_content_included", "packets"} and inputs["target_content_included"] is False, "target-free online input roles")
    need(len(inputs["packets"]) == 32 and [packet["packet_index"] for packet in inputs["packets"]] == list(range(64, 96)), "complete online input order")
    packets = {}
    for packet in inputs["packets"]:
        need(set(packet) == {"packet_index", "experimental_split", "damaged_text", "input_bytes", "input_sha256"}, "online packet roles")
        raw = mask_bytes(packet["damaged_text"])
        need(packet["experimental_split"] == "sealed_test" and packet["input_bytes"] == len(raw) and packet["input_sha256"] == sha(raw), "online packet identity")
        packets[packet["packet_index"]] = packet
    bound = {name: {key: identities[name][key] for key in ("bytes", "sha256")} for name in FROZEN_NAMES}
    need(plan["frozen_artifacts"] == bound, "actor frozen input/gate/fit marker")
    need(set(gate) == {"schema", "family", "feature_family", "candidate", "critic_sha256", "critic_plan_sha256",
         "method", "variant", "eta", "regularization", "calibration_selection", "features", "heads",
         "token_budget", "refinement_reservation", "log_moment_clips", "tie_rule", "inference_source_sha256",
         "uncertainty_source_sha256", "arithmetic_contract", "sealed_targets_read"}, "bounded online gate roles")
    need(set(marker) == {"critic_sha256", "critic_plan_sha256", "sealed_targets_read", "candidate_count",
         "selected_family_count", "online_gate_sha256", "admission_sha256"}, "bounded fit marker roles")
    need(set(gate["calibration_selection"]) == {"candidate", "regularization", "calibration_net_ce",
         "within_tolerance_candidates"}, "bounded calibration selection roles")
    need(gate["schema"] == "hepta.ndu.raw-constrained-online-gate.v1" and gate["family"] == PRIMARY
         and gate["feature_family"] == "uncertainty10" and gate["method"] == "ndu" and gate["variant"] == "raw", "fixed raw primary gate")
    need(gate["eta"] == "1/256" and gate["token_budget"] == 128 and gate["refinement_reservation"] == 64, "fixed online risk/budget")
    need(gate["features"] == critic_plan["feature_families"]["uncertainty10"] == plan["controller"]["features"]
         and gate["critic_plan_sha256"] == PLAN_SHA256, "fixed online feature order/critic plan")
    need(gate["inference_source_sha256"] == CORE["constrained_controller/inference.py"]
         and gate["uncertainty_source_sha256"] == CORE["constrained_controller/uncertainty_observation.py"]
         and gate["arithmetic_contract"] == ARITHMETIC and gate["tie_rule"] == "strict comparison; equality stops"
         and gate["log_moment_clips"] == critic_plan["log_moment_clips"], "online inference identity/arithmetic")
    need(gate["regularization"] in critic_plan["regularization_candidates"]
         and gate["candidate"] == PRIMARY + "/lambda_" + gate["regularization"].replace("/", "_"), "online calibration lambda role")
    need(gate["calibration_selection"]["candidate"] == gate["candidate"]
         and gate["calibration_selection"]["regularization"] == gate["regularization"], "online calibration selection binding")
    need(gate["sealed_targets_read"] is False and marker["sealed_targets_read"] is False
         and marker["online_gate_sha256"] == identities["ONLINE_GATE.json"]["sha256"]
         and marker["critic_sha256"] == gate["critic_sha256"] and marker["critic_plan_sha256"] == PLAN_SHA256
         and marker["candidate_count"] == 36 and marker["selected_family_count"] == 12, "online pre-test fit freeze")
    need(set(gate["heads"]) == {"stop", "refine"} and all(set(head) == {"weights"} and len(head["weights"]) == 10
         and all(type(value) in (int, float) and math.isfinite(value) for value in head["weights"]) for head in gate["heads"].values()), "online ten-dimensional heads")
    need(runtime["schema"] == "hepta.ndu.constrained-online-runtime.v1" and runtime["plan"] == plan
         and runtime["source_sha256"] == source_sha == fixed["source_sha256"], "online source/plan binding")
    need(runtime["passed"] is True and runtime["input_count"] == 32 and runtime["target_bytes_received"] == 0
         and runtime["model_training_calls"] == 0 and fixed["outputs_fixed"] is True
         and fixed["target_content_received"] is False, "complete target-free online run")
    for name, schema in (("OUTPUTS.json", "hepta.ndu.constrained-online-payloads.v1"),
                         ("DECISIONS.json", "hepta.ndu.constrained-online-decisions.v1"),
                         ("POLICY_RUNS.json", "hepta.ndu.constrained-online-policy-runs.v1")):
        need(values[name]["schema"] == schema and values[name]["complete"] is True, "complete " + name)
    need(values["OUTPUTS.json"]["target_content_received"] is False and set(fixed["artifact_sha256"]) == set(BOUND_NAMES)
         and all(fixed["artifact_sha256"][name] == identities[name]["sha256"] for name in BOUND_NAMES), "complete frozen online artifacts")
    count = len(values["OUTPUTS.json"]["records"])
    need(128 <= count <= 160 and fixed["model_calls"] == count and fixed["decision_count"] == 96, "fixed actual online call counts")
    expected_generation = {"do_sample": True, "enable_thinking": False, "initial_seed_base": 2026122900,
        "refinement_seed_base": 2026123900, "max_new_tokens": 64, "temperature": 0.7, "top_k": 20, "top_p": 0.8,
        "minimum_calls": 128, "maximum_calls": 160, "same_seed_across_policies": True,
        "fresh_initial_for_every_policy": True, "use_model_defaults": False}
    need(all(plan["generation"][key] == value for key, value in expected_generation.items()), "fixed fresh online generation")
    storage = plan["artifact_storage"]
    need(storage["record_part_bytes"] == PART_BYTES and storage["maximum_parts_per_record"] == MAX_PARTS
         and storage["maximum_decoded_bytes_per_record"] == MAX_DECODED, "fixed online record capacities")
    need(plan["model"] == {"dtype": "float16", "id": "Qwen/Qwen3-0.6B", "revision": MODEL_REVISION,
                           "training": False, "trust_remote_code": False}, "fixed online model")
    need(all(runtime["libraries"][name] == version for name, version in plan["libraries"].items() if name != "torch"), "pinned online libraries")
    model = values["MODEL_MANIFEST.json"]
    need(model["complete"] is True and model["model"] == plan["model"], "complete online model artifact manifest")
    weight = next(row for row in model["files"] if row["path"] == "model.safetensors")
    same_identity(weight, plan["transport"]["weight"], "online pinned weights")
    need(all(not runtime["model_loading_info"].get(key) for key in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")), "complete online weight load")
    for field in ("wall_seconds", "load_seconds", "preflight_seconds", "download_and_preflight_seconds"):
        finite_nonnegative(runtime[field], "online " + field)
    return packets
