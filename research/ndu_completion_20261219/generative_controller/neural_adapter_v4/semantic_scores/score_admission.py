"""Admit complete immutable phases, independent byte support and adapter files."""
import hashlib
import json
import math
from pathlib import Path
import struct
from score_common import (ARMS, BRIDGE, HERE, SELECTION, SELECTION_SHA, SPLITS,
                          TOKENIZER_ID, V4, close, identity, need, read, sha, valid_mask)

BASE_ARTIFACTS = {"PLAN.json", "INPUTS.json", "TRAIN_LABELS.json", "CHECKPOINT_BINDING.json", "OUTPUTS.json",
    "RUN_MANIFEST.json", "TRAINING_LOG.json", "FEATURE_PATHS.json", "CHECKPOINTS.json", "BINDING_CHECKS.json",
    "TOKENIZER_ADMISSION.json", "ADAPTER_TENSOR_CHECKS.json", "MODEL_MANIFEST.json", "OUTPUTS_FIXED.json",
    "EVENTS.jsonl", "dependencies.log"}


def source_dependencies():
    files = {name: HERE / name for name in ("SCORING_PLAN.json", "score_common.py", "score_admission.py",
                                           "score_training.py", "score_neural384.py")}
    files["actor_bundle"] = V4 / "frozen_bundle/BUNDLE_MANIFEST.json"
    files["selection"] = SELECTION / "SELECTION_MANIFEST.json"
    return {name: identity(path) for name, path in files.items()}


def admit_sources():
    ids = source_dependencies()
    need(ids["selection"]["sha256"] == SELECTION_SHA, "historical cohort identity changed")
    bundle = read(V4 / "frozen_bundle/BUNDLE_MANIFEST.json")
    need(bundle["all_protocols_pre_training"] is True and bundle["public_checkpoint_model_calls"] == 0
         and bundle["only_train_targets_read"] is True and bundle["eval_source_is_unbound_template"] is True,
         "source-freeze scope changed")
    for name, expected in bundle["files"].items():
        need(Path(name).name == name and identity(V4 / "frozen_bundle" / name) == expected,
             "frozen actor bundle differs: " + name)
    plan = read(V4 / "frozen_bundle/PLAN.json")
    need(plan["arms"] == list(ARMS) and plan["evaluation"]["calls"] == 384
         and plan["training"]["total_optimizer_steps"] == 56, "fixed work counts changed")
    need(plan["training"]["rho"] == 2 and plan["training"]["contexts_per_step"] == 4
         and plan["training"]["paths_per_context_per_NDU_step"] == 2, "fixed risk sampling law changed")
    need(plan["policy"]["temperature"] == 1 and plan["policy"]["top_k"] is None
         and plan["policy"]["top_p"] is None, "full-support policy changed")
    selection = read(SELECTION / "SELECTION_MANIFEST.json")
    packets = []
    for split in SPLITS:
        name = "INPUTS_" + split + ".json"
        expected = next(row for row in selection["artifacts"] if row["name"] == "actor_inputs/" + name)
        path = SELECTION / "actor_inputs" / name
        need(identity(path) == {k: expected[k] for k in ("bytes", "sha256")}, "historical input changed")
        packets.extend({**row, "experimental_split": split} for row in read(path)["packets"])
    need(read(V4 / "frozen_bundle/EVAL_INPUTS.json")["packets"] == packets, "evaluation cohort changed")
    need(read(V4 / "frozen_bundle/TRAIN_INPUTS.json")["packets"] == packets[:32], "train cohort changed")
    return plan, bundle, selection, packets, ids


class IndependentBytes:
    """Independent vocabulary inversion and prefix enumeration, without actor code."""
    def __init__(self, path):
        need(identity(path) == TOKENIZER_ID, "exact public tokenizer JSON required")
        document = read(path)
        need(document["decoder"]["type"] == "ByteLevel" and document["normalizer"] == {"type": "NFC"},
             "byte decoder contract differs")
        direct = list(range(33, 127)) + list(range(161, 173)) + list(range(174, 256))
        alphabet = {value: chr(value) for value in direct}
        for i, value in enumerate(value for value in range(256) if value not in alphabet):
            alphabet[value] = chr(256 + i)
        inverse = {char: value for value, char in alphabet.items()}
        excluded = {row["id"] for row in document["added_tokens"]}
        self.payloads, self.children, self.ends, self.cache = {}, [{}], [[]], {}
        for token, token_id in document["model"]["vocab"].items():
            if token_id in excluded or any(char not in inverse for char in token):
                continue
            raw = bytes(inverse[char] for char in token)
            if not 1 <= len(raw) <= 63 or any(value < 32 or value > 126 or value == 95 for value in raw):
                continue
            self.payloads[token_id] = raw
            node = 0
            for value in raw:
                if value not in self.children[node]:
                    self.children[node][value] = len(self.children)
                    self.children.append({}); self.ends.append([])
                node = self.children[node][value]
            self.ends[node].append(token_id)
        need(len(self.payloads) == 85170, "independent admitted vocabulary differs")
        need({raw[0] for raw in self.payloads.values() if len(raw) == 1}
             == set(range(32, 127)) - {95}, "one-byte completion support missing")

    def legal(self, mask, position):
        key = mask, position
        if key in self.cache:
            return self.cache[key]
        if position == len(mask):
            result = [151643, 151645]
        else:
            pending, result = [(0, position)], []
            while pending:
                node, at = pending.pop()
                known = ord(mask[at])
                options = (self.children[node].items() if known == 95 else
                           [(known, self.children[node][known])] if known in self.children[node] else [])
                for value, child in options:
                    if known == 95 and value == 32:
                        continue
                    result.extend(self.ends[child])
                    if at + 1 < len(mask):
                        pending.append((child, at + 1))
            result.sort()
        need(bool(result), "independent legal support empty")
        # Every remaining byte has a one-byte token, so no future viability pruning is needed.
        self.cache[key] = result
        return result

    def verify_row(self, row, packet, attempt):
        mask, text, tokens = packet["damaged_text"], row["raw_text"], row["output_token_ids"]
        need(valid_mask(text, mask) and sha(text.encode("ascii")) == row["raw_text_sha256"], "raw mask/SHA differs")
        need(sha(mask.encode("ascii")) == row["damaged_input_sha256"] == packet["input_sha256"], "input SHA differs")
        need(row["postprocessing_applied"] is False and row["raw_bytes_verified"] is True
             and row["eos_observed"] is True, "output contract differs")
        need(len(tokens) == row["output_token_count"] > 0 and tokens[-1] in (151643, 151645), "EOS/count differs")
        need(all(type(value) is int and value in self.payloads for value in tokens[:-1]), "nonordinary output token")
        need(b"".join(self.payloads[value] for value in tokens[:-1]) == text.encode("ascii"), "independent token bytes differ")
        need(len(tokens) <= row["maximum_new_tokens"] == len(mask) + 1, "output bound differs")
        need(len(row["input_token_ids"]) == row["input_token_count"] > 0, "input-token count differs")
        need(row["backbone_forward_calls"] == len(tokens)
             and row["backbone_input_tokens"] == row["input_token_count"] + len(tokens) - 1, "physical token count differs")
        need(attempt["synchronized_completed"] is True and attempt["verified_output_retained"] is True
             and attempt["dispatch_intent_recorded"] is True and attempt["raw_generated_ids"] == tokens, "attempt not retained")
        close(row["generation_call_wall_seconds"], attempt["generation_wall_seconds"], "attempt cost differs")
        need(all(math.isfinite(row[k]) and row[k] >= 0 for k in
                 ("generation_call_wall_seconds", "completion_verification_wall_seconds")), "invalid wall cost")
        policy = row["policy"]
        need(policy["temperature"] == 1 and policy["top_k"] is None and policy["top_p"] is None
             and policy["all_FSA_legal_tokens"] is True and policy["normalizer_dtype"] == "float64"
             and policy["transformers_generate_config_used"] is False, "sample law differs")
        need(len(row["steps"]) == len(tokens), "step trace incomplete")
        position, logq = 0, 0.
        for i, (step, token) in enumerate(zip(row["steps"], tokens)):
            legal = self.legal(mask, position)
            need(step["step"] == i and step["byte_position"] == position and step["chosen_id"] == token, "step coordinates differ")
            need(step["legal_token_count"] == len(legal) and token in legal
                 and step["legal_ids_sha256"] == sha(json.dumps(legal, separators=(",", ":")).encode()), "full legal support differs")
            need(math.isfinite(step["minimum_legal_probability"]) and 0 < step["minimum_legal_probability"] <= 1,
                 "full-support underflow was not admitted")
            close(step["chosen_log_probability"], step["chosen_logit"] - step["log_normalizer"], "recorded log probability differs")
            need(step["chosen_log_probability"] <= 1e-12, "positive log probability")
            logq += step["chosen_log_probability"]
            if i < len(tokens) - 1:
                position += len(self.payloads[token])
        need(position == len(mask), "raw trace failed to reach terminal")
        close(row["sampled_path_log_probability"], logq, "complete-path logq differs")


def tensor_identity(path, receipt):
    raw = path.read_bytes()
    need(identity(path) == {k: receipt[k] for k in ("bytes", "sha256")}, "adapter file differs")
    length = int.from_bytes(raw[:8], "little")
    need(0 < length < len(raw) - 8, "invalid safetensors header")
    header = json.loads(raw[8:8+length])
    need(set(header) == {"A", "B"}, "checkpoint contains unexpected tensors")
    digest, spans = hashlib.sha256(), []
    for name in ("A", "B"):
        item = header[name]
        shape, (start, end) = item["shape"], item["data_offsets"]
        need(item["dtype"] == "F32" and len(shape) == 2 and all(type(x) is int and x > 0 for x in shape), "adapter shape/dtype differs")
        need((shape[0] == 4 if name == "A" else shape[1] == 4), "adapter rank differs")
        need(0 <= start < end <= len(raw) - length - 8 and end-start == 4*math.prod(shape), "tensor extent differs")
        payload = raw[8+length+start:8+length+end]
        need(all(math.isfinite(value[0]) for value in struct.iter_unpack("<f", payload)), "nonfinite retained adapter")
        encoded = json.dumps([name, "torch.float32", shape], separators=(",", ":")).encode()
        digest.update(len(encoded).to_bytes(8, "little")); digest.update(encoded); digest.update(payload)
        spans.append((start, end))
    spans.sort()
    need(spans[0][0] == 0 and spans[0][1] == spans[1][0] and spans[1][1] == len(raw)-length-8, "adapter bytes unaccounted")
    need(digest.hexdigest() == receipt["tensor_state_sha256"], "independent tensor-state identity differs")
    return {"file": identity(path), "tensor_state_sha256": digest.hexdigest(), "shapes": {k: header[k]["shape"] for k in header}}


def admit_phase(directory, phase, manifest_sha, seal_sha, plan, bundle, packets, decoder):
    need(identity(directory / "ORIGINAL_ARTIFACT_MANIFEST.json")["sha256"] == manifest_sha, "external artifact manifest differs")
    need(identity(directory / "OUTPUTS_FIXED.json")["sha256"] == seal_sha, "external prediction seal differs")
    manifest = read(directory / "ORIGINAL_ARTIFACT_MANIFEST.json")
    binaries = {"adapter_" + arm + ".safetensors" for arm in ARMS}
    if phase == "train":
        binaries.update(("adapter_initial.safetensors", "adapter_last_observed.safetensors"))
    required = BASE_ARTIFACTS | binaries
    need(len(manifest["files"]) == len(required) and {r["name"] for r in manifest["files"]} == required,
         "original artifact coverage differs")
    for item in manifest["files"]:
        need(Path(item["name"]).name == item["name"] and identity(directory / item["name"]) ==
             {k: item[k] for k in ("bytes", "sha256")}, "original artifact bytes differ: " + item["name"])
    need(identity(directory / "PLAN.json") == bundle["files"]["PLAN.json"], "actor plan differs")
    input_name = "TRAIN_INPUTS.json" if phase == "train" else "EVAL_INPUTS.json"
    need(identity(directory / "INPUTS.json") == bundle["files"][input_name], "actor inputs differ")
    if phase == "train":
        need(identity(directory / "TRAIN_LABELS.json") == bundle["files"]["TRAIN_LABELS.json"], "actor train-label bytes differ")
    else:
        need(read(directory / "TRAIN_LABELS.json") == {"included": False}, "evaluation contains labels")
    run, payload = read(directory / "RUN_MANIFEST.json"), read(directory / "OUTPUTS.json")
    seal, checkpoints = read(directory / "OUTPUTS_FIXED.json"), read(directory / "CHECKPOINTS.json")
    rows, attempts = payload.get("records", []), run.get("attempts", [])
    count = 256 if phase == "train" else 384
    need(run.get("passed") is True and payload.get("complete") is True and seal.get("outputs_fixed") is True
         and len(rows) == len(attempts) == count, "incomplete phase: retain failure; no complete-case scoring")
    need(run["phase"] == payload["phase"] == seal["phase"] == phase and run["plan"] == plan
         and run["module_identities"] == bundle["modules"], "phase/source identity differs")
    need(run["base_transformer_training"] is False and run["base_lm_head_training"] is False
         and run["model_training"] == run["output_adapter_training"] == run["train_labels_received"] == (phase == "train")
         and run["calibration_or_sealed_targets_received"] is False
         and payload["calibration_or_sealed_targets_included"] is False, "training/label scope differs")
    need(run["frozen_parameter_identity_before"] == run["frozen_parameter_identity_after"], "base weights changed")
    need([r["name"] for r in run["trainable_parameters"]] == ["lm_head.A", "lm_head.B"], "trainable scope differs")
    for field, name in (("outputs_sha256", "OUTPUTS.json"), ("checkpoints_sha256", "CHECKPOINTS.json"),
                        ("plan_sha256", "PLAN.json"), ("input_sha256", "INPUTS.json")):
        need(seal[field] == identity(directory / name)["sha256"], "output freeze binding differs")
    need(seal["model_calls"] == count and seal["no_checkpoint_selection"] is True, "output freeze scope differs")
    admission = read(directory / "TOKENIZER_ADMISSION.json")
    tensors = read(directory / "ADAPTER_TENSOR_CHECKS.json")
    need(admission["passed"] is True and admission["files"]["tokenizer.json"] == TOKENIZER_ID
         and tensors["passed"] is True and tensors["neural_training_boundary"]["passed"] is True,
         "live tokenizer/tensor admission failed")
    model = read(directory / "MODEL_MANIFEST.json")
    need(model["complete"] is True and model["model"] == plan["model"], "base model identity differs")
    need("T4" in run["device"]["name"] and all(run["libraries"][k] == v for k, v in plan["libraries"].items()
                                               if k != "torch"), "declared runtime differs")
    binding = read(directory / "CHECKPOINT_BINDING.json")
    if phase == "train":
        need(binding is None, "training selected a later checkpoint")
    else:
        need(binding["complete_four_arm_binding"] is True and set(binding["arms"]) == set(ARMS), "eval checkpoint binding incomplete")
    for i, (row, attempt) in enumerate(zip(rows, attempts)):
        need(row["logical_call_index"] == attempt["logical_call_index"] == i, "attempt order differs")
        index = row["packet_index"]
        need(index == attempt["packet_index"] and row["arm"] == attempt["arm"]
             and row["seed"] == attempt["seed"] and row["experimental_split"] == packets[index]["experimental_split"],
             "attempt coordinates differ")
        if phase == "eval":
            need(index == i // 4 and row["arm"] == ARMS[i % 4]
                 and row["seed"] == plan["evaluation"]["seed_base"] + index, "evaluation pairing/order differs")
            need(row["checkpoint_sha256"] == binding["arms"][row["arm"]]["sha256"], "evaluation checkpoint differs")
        else:
            arm_index, within = divmod(i, 128)
            step, position = divmod(within, 8)
            group, replicate = divmod(position, 2)
            need(row["arm"] == ARMS[2+arm_index] and row["training_step"] == step
                 and row["context_group"] == group and row["replicate"] == replicate
                 and index == plan["training"]["continuation_schedule"][step][group]
                 and row["seed"] == plan["training"]["rollout_seed_base"] + within, "on-policy rollout schedule differs")
        decoder.verify_row(row, packets[index], attempt)
    expected_names = set(ARMS) | ({"initial", "last_observed"} if phase == "train" else set())
    need(checkpoints["complete"] is True and set(checkpoints["checkpoints"]) == expected_names, "checkpoint coverage differs")
    tensor_ids = {name: tensor_identity(directory / ("adapter_" + name + ".safetensors"), receipt)
                  for name, receipt in checkpoints["checkpoints"].items()}
    return {"phase": phase, "directory": str(directory), "rows": rows, "run": run,
            "updates": read(directory / "TRAINING_LOG.json")["updates"],
            "features": read(directory / "FEATURE_PATHS.json")["paths"],
            "checkpoints": checkpoints["checkpoints"], "binding": binding,
            "bindings": read(directory / "BINDING_CHECKS.json")["checks"], "tensor_identities": tensor_ids,
            "identities": {"manifest": identity(directory / "ORIGINAL_ARTIFACT_MANIFEST.json"),
                           "seal": identity(directory / "OUTPUTS_FIXED.json"), "outputs": identity(directory / "OUTPUTS.json")}}
