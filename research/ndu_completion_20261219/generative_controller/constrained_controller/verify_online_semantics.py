"""Real online scheduling code with artificial calls, tickets, outputs and costs."""
import argparse
import copy
import json
from pathlib import Path
import sys
import tempfile

from freeze_decisions import HERE, prompt, sha, write
from .data import SCORE_STAGE
from .online_record_io import load_online_record
from .online_reconcile import canonical_bytes, reconcile
from .online_semantics import admit_raw_call
from .raw_validation import EOS_IDS, reconstruct_token_bytes
from .uncertainty_observation import ARITHMETIC
from .verify_core import raw_fixture, tokenizer_fixture

sys.path.insert(0, str(HERE / "ascii_mask_decoder"))
sys.path.insert(0, str(HERE / "constrained_online_v1"))
from online_artifact_store import ArtifactStore
from online_flow import run_policy
from online_contract import order


def synthetic_run(root, mode):
    root.mkdir()
    time_value = 1.0
    def clock():
        nonlocal time_value
        time_value += 0.001
        return time_value
    stop = [-0.4] + [0.0]*9
    refined = ([-0.4] + [0.0]*9) if mode == "stop" else ([-0.5] + [0.0]*9)
    if mode == "selective":
        refined = [-0.45] + [0.0]*6 + [1.0, 0.0, 0.0]
    gate = {"heads": {"stop": {"weights": stop}, "refine": {"weights": refined}}, "token_budget": 128, "regularization": "1"}
    gate_sha, table_sha, contract_sha = "a"*64, "b"*64, "c"*64
    table = reconstruct_token_bytes(tokenizer_fixture())
    store, entries, attempts, decisions, runs, compact = ArtifactStore(root), [], [], [], [], {}
    packets = []
    def generate(packet, policy, position, slot, action, prior, ticket):
        nonlocal time_value
        _, row = raw_fixture(high_entropy=packet["packet_index"] % 2 == 0)
        row.update(schema="hepta.ndu.ascii-mask-decoded-output.v1", packet_index=packet["packet_index"],
            experimental_split="sealed_test", slot=slot, policy=policy, order_position=position, action=action,
            record_ordinal=2*slot+(action == "refine"), decision_ticket=ticket,
            input_sha256=packet["input_sha256"], raw_text_sha256=sha(row["raw_text"].encode()),
            token_table_sha256=table_sha, tokenizer_admission_contract_sha256=contract_sha,
            postprocessing_applied=False, projection_applied=False, score_stage=SCORE_STAGE,
            normalization_arithmetic=ARITHMETIC, output_ascii_bytes=5, effective_eos_token_ids=list(EOS_IDS),
            seed=(2026122900 if action == "initial" else 2026123900)+packet["packet_index"], input_token_count=100,
            generation_call_wall_seconds=0.02, cuda_event_span_milliseconds=5,
            score_reduction_wall_seconds=0.001, whole_output_validation_wall_seconds=0.001,
            execution_state={key: True for key in ("model_dispatch_started", "model_generate_returned", "synchronized_completed", "output_validated")})
        row["prompt"] = prompt(packet["damaged_text"], prior)
        for step in row["token_observations"]:
            step["score_stage"] = SCORE_STAGE
        row["termination_record"].update(mask_sha256=packet["input_sha256"], raw_text_sha256=row["raw_text_sha256"],
            token_table_sha256=table_sha, maximum_new_tokens=6, terminal_eos_id=row["terminal_eos_id"])
        entry = store.write_record(row["record_ordinal"], row)
        entries.append(entry)
        fields = ("packet_index", "experimental_split", "action", "slot", "policy", "order_position", "decision_ticket",
            "record_ordinal", "seed", "input_sha256", "maximum_new_tokens", "output_token_count", "output_token_ids",
            "raw_text_sha256", "score_reduction_wall_seconds", "whole_output_validation_wall_seconds", "cuda_event_span_milliseconds")
        attempt = {key: row[key] for key in fields}
        attempt.update(row["execution_state"], dispatch_intent_recorded=True, output_retained=True,
            wall_to_synchronization_seconds=0.01, output_persistence_wall_seconds=0.005,
            dispatch_elapsed_task_seconds=clock(), record_artifact=entry["record_artifact"])
        attempts.append(attempt)
        manifest = {part["name"]: part for part in entry["record_artifact"]["parts"]}
        restored = load_online_record(root, entry, manifest)
        compact[row["record_ordinal"]], _ = admit_raw_call(packet, restored, attempt, entry, table, table_sha, contract_sha, prior)
        time_value += 0.05
        return row, entry
    def commit_decision(decision):
        decisions.append(decision)
        prefix = {"schema": "hepta.ndu.constrained-online-decisions.v1", "decisions": decisions, "complete": False}
        (root / "DECISIONS.json").write_bytes(canonical_bytes(prefix))
        return {"slot": decision["slot"], "policy": decision["policy"], "packet_index": decision["packet_index"],
            "decision_index": len(decisions)-1, "decision_sha256": sha(canonical_bytes(decision)),
            "decisions_prefix_sha256": sha((root / "DECISIONS.json").read_bytes()),
            "durable_checkpoint_elapsed_task_seconds": clock()}
    for index in range(64, 96):
        damaged, _ = raw_fixture()
        packet = {"packet_index": index, "experimental_split": "sealed_test", "damaged_text": damaged,
                  "input_bytes": len(damaged), "input_sha256": sha(damaged.encode())}
        packets.append(packet)
        for position, policy in enumerate(order(index)):
            run_policy(packet, policy, position, gate, gate_sha, generate, commit_decision, runs.append, clock)
    values = {"INPUTS.json": {"packets": packets}, "ONLINE_GATE.json": gate,
        "DECISIONS.json": {"schema": "hepta.ndu.constrained-online-decisions.v1", "decisions": decisions, "complete": True},
        "POLICY_RUNS.json": {"policy_runs": runs, "complete": True}, "RUN_MANIFEST.json": {
            "wall_seconds": clock(), "load_seconds": 0, "preflight_seconds": 0, "download_and_preflight_seconds": 0,
            "generation_attempts": attempts, "dispatch_intents": len(entries), "synchronized_completed_calls": len(entries),
            "output_retained_calls": len(entries), "uncertain_physical_call_count": 0}}
    return values, compact, entries, gate_sha


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    checks, cases = [], []
    with tempfile.TemporaryDirectory(prefix="ndu-online-semantic-") as directory:
        for mode, expected_count in (("stop", 128), ("selective", 144), ("refine", 160)):
            values, indexed, entries, gate_sha = synthetic_run(Path(directory) / mode, mode)
            admitted = reconcile(values, indexed, entries, gate_sha)
            assert admitted["actual_batch"]["all_recorded_call_cost"]["call_count"] == expected_count
            checks.append("real flow and lossless/raw admission reconciled " + mode)
            cases.append({"mode": mode, "synthetic_calls": expected_count, "policy_runs": 96})
        mutations = [
            ("ticket prefix digest", lambda v, i, e: v["POLICY_RUNS.json"]["policy_runs"][0]["decision_ticket"].update(decisions_prefix_sha256="0"*64)),
            ("chosen action", lambda v, i, e: v["DECISIONS.json"]["decisions"][0].update(action="refine" if v["DECISIONS.json"]["decisions"][0]["action"] == "initial" else "initial")),
            ("unobserved selected branch", lambda v, i, e: i.pop(next(k for k in i if k % 2))),
            ("record order", lambda v, i, e: e.reverse()),
            ("underreported policy calls", lambda v, i, e: v["POLICY_RUNS.json"]["policy_runs"][0].update(actual_model_calls=0)),
            ("cost exceeds elapsed", lambda v, i, e: v["POLICY_RUNS.json"]["policy_runs"][0].update(policy_elapsed_before_receipt_write_seconds=0)),
            ("wrong rotation position", lambda v, i, e: v["DECISIONS.json"]["decisions"][0].update(order_position=2)),
            ("unknown physical effect", lambda v, i, e: v["RUN_MANIFEST.json"].update(uncertain_physical_call_count=1))]
        for label, mutate in mutations:
            changed_values, changed_indexed, changed_entries = copy.deepcopy(values), copy.deepcopy(indexed), copy.deepcopy(entries)
            mutate(changed_values, changed_indexed, changed_entries)
            try:
                reconcile(changed_values, changed_indexed, changed_entries, gate_sha)
            except (ValueError, KeyError):
                checks.append("reject " + label)
            else:
                raise AssertionError("accepted " + label)
    sources = [HERE / "constrained_controller" / name for name in ("online_record_io.py", "online_semantics.py", "online_reconcile.py", "verify_online_semantics.py")]
    sources += [HERE / "constrained_online_v1" / name for name in ("online_contract.py", "online_flow.py", "online_artifact_store.py")]
    write(args.out, {"schema": "hepta.ndu.raw-online-semantics-verification.v1", "passed": True,
        "checks": checks, "check_count": len(checks), "cases": cases, "real_model_calls": 0, "real_targets_read": False,
        "synthetic_tokenizer_and_call_receipts": True, "whole_live_manifest_admission_executed": False,
        "source_sha256": {str(path.relative_to(HERE)): sha(path.read_bytes()) for path in sources}})
    print(json.dumps({"passed": True, "checks": len(checks), "real_model_calls": 0, "real_targets_read": False}))


if __name__ == "__main__":
    main()
