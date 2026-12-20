"""Artificial calls and receipts around pinned public tokenizer bytes; no model."""
import json
from pathlib import Path
import subprocess
import sys
import tarfile

from freeze_decisions import HERE, prompt, sha, write
from .artifact_io import identity
from .data import SCORE_STAGE
from .online_reconcile import canonical_bytes
from .raw_validation import EOS_IDS, TOKENIZER_FILES, reconstruct_token_bytes
from .uncertainty_observation import ARITHMETIC, step_statistics

sys.path[:0] = [str(HERE / "ascii_mask_decoder"), str(HERE / "constrained_online_v1")]
from online_artifact_store import ArtifactStore
from online_contract import order
from online_flow import run_policy
from test_online_admission import fixture as gate_fixture

ARCHIVE_SHA = "294383522a6dadbcb0452781383da64d8de0bcce11bf5c3cd72a5cb1c5217335"


def prepare_public_tokenizer(archive, root):
    need_raw = archive.read_bytes()
    assert len(need_raw) == 2062324 and sha(need_raw) == ARCHIVE_SHA
    with tarfile.open(archive) as handle:
        for name, original in (("tokenizer.json", "TOKENIZER_ORIGINAL.json"), ("tokenizer_config.json", "TOKENIZER_CONFIG_ORIGINAL.json")):
            member = handle.getmember(original)
            assert member.isfile() and member.size == TOKENIZER_FILES[name][0]
            raw = handle.extractfile(member).read()
            assert (len(raw), sha(raw)) == TOKENIZER_FILES[name]
            (root / original).write_bytes(raw)
    definition = json.loads((root / "TOKENIZER_ORIGINAL.json").read_bytes())
    table = reconstruct_token_bytes(definition)
    specials = sorted(row["id"] for row in definition["added_tokens"] if row["special"])
    excluded = sorted(row["id"] for row in definition["added_tokens"])
    contract = {"decoder": definition["decoder"], "normalizer": definition["normalizer"],
        "model_type": definition["model"]["type"], "vocab": definition["model"]["vocab"],
        "added_tokens": sorted(definition["added_tokens"], key=lambda row: row["id"]), "special_ids": specials}
    contract_sha = sha(json.dumps(contract, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())
    files = {name: {"bytes": value[0], "sha256": value[1]} for name, value in TOKENIZER_FILES.items()}
    write(root / "TOKEN_BYTES.json", {"schema": "hepta.ndu.accepted-ascii-token-table.v1",
        "model_revision": "c1899de289a04d12100db370d81485cdf75e47ca", "tokenizer_files": files,
        "live_special_token_ids": specials, "excluded_added_or_special_ids": excluded,
        "tokenizer_contract_sha256": contract_sha, "ordinary_entries": [[k, v.decode()] for k, v in sorted(table.items())],
        "eos_token_ids": list(EOS_IDS)})
    write(root / "TOKENIZER_ADMISSION.json", {"schema": "hepta.ndu.live-ascii-tokenizer-admission.v1",
        "synthetic_receipt_for_parser_test": True, "passed": True, "model_calls": 0, "files": files,
        "eos_token_ids": list(EOS_IDS), "libraries": {"transformers": "4.51.3", "tokenizers": "0.21.4"},
        "definition": {"normalizer": {"type": "NFC"}, "excluded_added_ids": excluded, "contract_sha256": contract_sha,
            "admitted_ascii_tokens": len(table), "one_byte_coverage_count": 94},
        "observations": {"single_token_checks": len(table), "one_byte_ordered_pair_checks": 94**2,
            "terminal_eos_checks": 2, "all_token_concatenation_groups": 1},
        "normalizer_observations": {"configuration": {"type": "NFC"}, "domain": "U+0000..U+007F",
            "empty_string_checks": 1, "ascii_singleton_checks": 128, "ascii_ordered_pair_checks": 16384,
            "bounded_ascii_sequence_checks": 4, "maximum_observed_sequence_length": 128,
            "general_unicode_concatenation_claim": False}})
    return table, identity(root / "TOKEN_BYTES.json")["sha256"], contract_sha


def prepare_bundle(directory):
    fit = directory / "artificial_fit"
    fit.mkdir()
    _, _, gate, marker = gate_fixture()
    gate["heads"]["stop"]["weights"] = [-0.4] + [0.0]*9
    gate["heads"]["refine"]["weights"] = [-0.401] + [0.0]*6 + [1.0, 0.0, 0.0]
    raw = canonical_bytes(gate)
    (fit / "ONLINE_GATE.json").write_bytes(raw)
    marker["online_gate_sha256"] = sha(raw)
    (fit / "CRITICS_FIXED_BEFORE_TEST_SCORING.json").write_bytes(canonical_bytes(marker))
    bundle = directory / "artificial_bundle"
    process = subprocess.run([sys.executable, "-B", str(HERE / "constrained_online_v1/bundle.py"),
        "--fit", str(fit), "--out", str(bundle)], text=True, capture_output=True)
    assert process.returncode == 0, process.stderr
    return bundle, gate


def synthetic_preflight(packets):
    configuration = {"do_sample": True, "temperature": 0.7, "top_k": 20, "top_p": 0.8, "num_beams": 1,
        "num_beam_groups": 1, "num_return_sequences": 1, "eos_token_id": list(EOS_IDS),
        "min_length": 0, "min_new_tokens": 0, "no_repeat_ngram_size": 0, "repetition_penalty": 1.0,
        "return_dict_in_generate": True, "output_scores": True, "output_logits": False,
        "renormalize_logits": False, "remove_invalid_values": False, "token_healing": False,
        "min_p": None, "typical_p": 1.0, "epsilon_cutoff": 0.0, "eta_cutoff": 0.0}
    return {"schema": "hepta.ndu.actual-processor-preflight.v1", "synthetic_receipt_for_parser_test": True,
        "passed": True, "model_generate_calls": 0, "model_weight_loads": 0, "gpu_tensor_calls": 0,
        "admitted_input_masks": [{"mask_sha256": p["input_sha256"], "input_bytes": p["input_bytes"],
            "maximum_new_tokens": p["input_bytes"] + 1} for p in packets],
        "model_default_merge_guard": {"use_model_defaults": False, "model_instantiated": False,
            "isolated_configuration_equals_requested": True,
            "positive_control_inherited_fields": ["suppress_tokens", "stop_strings", "min_p", "renormalize_logits"]},
        "generation_configurations_by_maximum_tokens": {str(p["input_bytes"] + 1): {
            **configuration, "max_new_tokens": p["input_bytes"] + 1} for p in packets},
        "negative_rejections": 5, "processor_positions_checked": 75}


def artificial_row(packet, policy, position, slot, action, prior, ticket, singletons, table_sha, contract_sha):
    fill = "a" if action == "initial" else "b"
    raw = packet["damaged_text"].replace("_", fill)
    tokens = [singletons[ord(char)] for char in raw] + [EOS_IDS[0]]
    observations, steps = [], []
    for index, token in enumerate(tokens):
        eos = index == len(raw)
        high = not eos and packet["damaged_text"][index] == "_" and packet["packet_index"] % 2 == 0
        support = sorted({token, singletons[ord("b")]}) if high else [token]
        scores = [0.0]*len(support)
        observations.append({"step_index": index, "selected_token_id": token, "is_eos": eos,
            "support_token_ids": support, "post_warper_scores": scores, "score_stage": SCORE_STAGE,
            **step_statistics(support, scores, token)})
        steps.append([token, index, index if eos else index + 1])
    row = {"schema": "hepta.ndu.ascii-mask-decoded-output.v1", "packet_index": packet["packet_index"],
        "experimental_split": "sealed_test", "slot": slot, "policy": policy, "order_position": position,
        "action": action, "record_ordinal": 2*slot + (action == "refine"), "decision_ticket": ticket,
        "raw_text": raw, "raw_text_sha256": sha(raw.encode()), "input_sha256": packet["input_sha256"],
        "token_table_sha256": table_sha, "tokenizer_admission_contract_sha256": contract_sha,
        "postprocessing_applied": False, "projection_applied": False, "score_stage": SCORE_STAGE,
        "normalization_arithmetic": ARITHMETIC, "output_ascii_bytes": len(raw), "effective_eos_token_ids": list(EOS_IDS),
        "seed": (2026122900 if action == "initial" else 2026123900) + packet["packet_index"],
        "prompt": prompt(packet["damaged_text"], prior), "input_token_count": 100,
        "output_token_ids": tokens, "output_token_count": len(tokens), "maximum_new_tokens": len(raw) + 1,
        "terminal_eos_id": tokens[-1], "generation_call_wall_seconds": 0.02, "cuda_event_span_milliseconds": 5,
        "score_reduction_wall_seconds": 0.001, "whole_output_validation_wall_seconds": 0.001,
        "execution_state": {key: True for key in ("model_dispatch_started", "model_generate_returned", "synchronized_completed", "output_validated")},
        "token_observations": observations}
    row["termination_record"] = {"schema": "hepta.ndu.ascii-mask-termination.v1", "steps": steps,
        "mask_sha256": packet["input_sha256"], **{key: row[key] for key in
            ("raw_text_sha256", "token_table_sha256", "maximum_new_tokens", "terminal_eos_id")}}
    return row


def build(directory, public_archive):
    directory.mkdir()
    bundle, gate = prepare_bundle(directory)
    root = directory / "artificial_runtime"
    root.mkdir()
    for name in ("INPUTS.json", "PLAN.json", "ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json"):
        (root / name).write_bytes((bundle / name).read_bytes())
    inputs, plan = (json.loads((root / name).read_bytes()) for name in ("INPUTS.json", "PLAN.json"))
    gate_sha = identity(root / "ONLINE_GATE.json")["sha256"]
    table, table_sha, contract_sha = prepare_public_tokenizer(public_archive, root)
    singletons = {payload[0]: token for token, payload in table.items() if len(payload) == 1}
    store, records, attempts, decisions, policy_runs = ArtifactStore(root), [], [], [], []
    elapsed = 1.0
    def clock():
        nonlocal elapsed
        elapsed += 0.001
        return elapsed
    def generate(packet, policy, position, slot, action, prior, ticket):
        nonlocal elapsed
        row = artificial_row(packet, policy, position, slot, action, prior, ticket, singletons, table_sha, contract_sha)
        entry = store.write_record(row["record_ordinal"], row)
        records.append(entry)
        fields = ("packet_index", "experimental_split", "action", "slot", "policy", "order_position", "decision_ticket",
            "record_ordinal", "seed", "input_sha256", "maximum_new_tokens", "output_token_count", "output_token_ids",
            "raw_text_sha256", "score_reduction_wall_seconds", "whole_output_validation_wall_seconds", "cuda_event_span_milliseconds")
        attempt = {key: row[key] for key in fields}
        attempt.update(row["execution_state"], dispatch_intent_recorded=True, output_retained=True,
            wall_to_synchronization_seconds=0.01, output_persistence_wall_seconds=0.005,
            dispatch_elapsed_task_seconds=clock(), record_artifact=entry["record_artifact"])
        attempts.append(attempt)
        elapsed += 0.05
        return row, entry
    def commit_decision(decision):
        decisions.append(decision)
        prefix = {"schema": "hepta.ndu.constrained-online-decisions.v1", "decisions": decisions, "complete": False}
        (root / "DECISIONS.json").write_bytes(canonical_bytes(prefix))
        return {"slot": decision["slot"], "policy": decision["policy"], "packet_index": decision["packet_index"],
            "decision_index": len(decisions)-1, "decision_sha256": sha(canonical_bytes(decision)),
            "decisions_prefix_sha256": sha((root / "DECISIONS.json").read_bytes()),
            "durable_checkpoint_elapsed_task_seconds": clock()}
    for packet in inputs["packets"]:
        for position, policy in enumerate(order(packet["packet_index"])):
            run_policy(packet, policy, position, gate, gate_sha, generate, commit_decision, policy_runs.append, clock)
    source = json.loads((HERE / "constrained_online_v1/SOURCE_MANIFEST.json").read_bytes())
    source_sha = next(item["sha256"] for item in source["files"] if item["path"] == "run_cloud.py")
    preflight = synthetic_preflight(inputs["packets"])
    write(root / "PROCESSOR_PREFLIGHT.json", preflight)
    write(root / "DECODER_SOURCE_MANIFEST.json", {"files": source["bundled_dependencies"]})
    write(root / "MODEL_MANIFEST.json", {"complete": True, "model": plan["model"],
        "files": [{"path": "model.safetensors", **plan["transport"]["weight"]}]})
    write(root / "OUTPUTS.json", {"schema": "hepta.ndu.constrained-online-payloads.v1", "records": records,
        "complete": True, "target_content_received": False})
    write(root / "DECISIONS.json", {"schema": "hepta.ndu.constrained-online-decisions.v1", "decisions": decisions, "complete": True})
    write(root / "POLICY_RUNS.json", {"schema": "hepta.ndu.constrained-online-policy-runs.v1", "policy_runs": policy_runs, "complete": True})
    write(root / "RUN_MANIFEST.json", {"schema": "hepta.ndu.constrained-online-runtime.v1", "synthetic_receipt_for_parser_test": True,
        "passed": True, "source_sha256": source_sha, "plan": plan, "input_count": 32, "target_bytes_received": 0,
        "model_training_calls": 0, "libraries": plan["libraries"], "model_loading_info": {}, "preflight_model_generate_calls": 0,
        "effective_generation_configurations": preflight["generation_configurations_by_maximum_tokens"],
        "wall_seconds": clock(), "load_seconds": 0, "preflight_seconds": 0, "download_and_preflight_seconds": 0,
        "generation_attempts": attempts, "dispatch_intents": len(records), "synchronized_completed_calls": len(records),
        "output_retained_calls": len(records), "uncertain_physical_call_count": 0})
    from .online_headers import BOUND_NAMES
    write(root / "PREDICTIONS_FIXED_BEFORE_SCORING.json", {"outputs_fixed": True, "model_calls": len(records),
        "decision_count": 96, "target_content_received": False, "source_sha256": source_sha,
        "artifact_sha256": {name: identity(root / name)["sha256"] for name in BOUND_NAMES}})
    (root / "dependencies.log").write_text("Artificial parser fixture: no installation or model execution.\n")
    from .online_admission import METADATA, TOKENIZER_FILES as ORIGINAL_NAMES
    names = [*METADATA, *ORIGINAL_NAMES, "dependencies.log", *store.record_names]
    write(root / "ORIGINAL_ARTIFACT_MANIFEST.json", {"schema": "hepta.ndu.original-artifacts.v1",
        "synthetic_receipt_for_parser_test": True, "files": [{"name": name, **{key: identity(root / name)[key]
            for key in ("bytes", "sha256")}} for name in names]})
    return root, bundle
