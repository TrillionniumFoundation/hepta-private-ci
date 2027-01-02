"""Replay frozen old histories through explicit contexts, without labels."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

from context_contract_checks import check_contract
from context_owner import ContextBinding, PhaseContextOwner, canonical, digest


def load_source(path, expected_sha):
    if digest(path.read_bytes()) != expected_sha:
        raise ValueError("consumer source mismatch")
    spec = importlib.util.spec_from_file_location("frozen_phase_context_model", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--model-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol_raw = (args.frozen / "CONTEXT_PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    history_raw = (args.frozen / "HISTORIES.json").read_bytes()
    assert digest(history_raw) == protocol["histories_sha256"]
    histories = json.loads(history_raw)
    assert len(histories) == protocol["history_count"] == 12
    assert all(set(row) == set(protocol["prediction_input_fields"]) for row in histories)
    original_adoption = (args.artifacts / "ADOPTION_RESULT.json").read_bytes()
    assert digest(original_adoption) == protocol["old_adoption_sha256"]
    assert json.loads(original_adoption)["status"] == "NoUpdate"
    module = load_source(args.model_source, protocol["contexts"][0]["runtime_id"])
    entries, paths, direct = [], [], {}
    for item in protocol["contexts"]:
        binding = ContextBinding(**{key: item[key] for key in ContextBinding.__dataclass_fields__})
        path = args.artifacts / item["artifact_file"]
        raw = path.read_bytes()
        assert digest(raw) == binding.artifact_sha256
        entries.append((binding, raw))
        paths.append((path, raw))
        direct[binding.context_id] = module.Model.loads(raw)
    owner = PhaseContextOwner(module, protocol["owner_id"], entries)
    checks, outputs = {}, []
    exact_states, exact_evidence, exact_forecasts = 0, 0, 0
    # The owner/models receive no source, group, law or terminal-label metadata.
    for row in histories:
        tokens, states = {}, {}
        for binding, _ in entries:
            context = binding.context_id
            tokens[context] = owner.open_stream(context, row["replay_id"],
                expected_artifact_sha256=binding.artifact_sha256, epoch=1)
            states[context] = direct[context].initial()
        contexts = [entry[0].context_id for entry in entries]
        for index, (observed, sensor, elapsed) in enumerate(row["observations"]):
            for context in contexts:
                other = next(key for key in contexts if key != context)
                other_before = owner.checkpoint(tokens[other])
                receipt = owner.observe(tokens[context], observed, sensor, elapsed,
                                        operation_id=f"event_{index}")
                tokens[context] = receipt.token
                states[context], evidence = direct[context].observe(states[context], observed, sensor, elapsed)
                assert receipt.evidence == evidence
                exact_evidence += 1
                checkpoint = json.loads(owner.checkpoint(receipt.token))["model_checkpoint"]
                assert checkpoint == json.loads(direct[context].checkpoint(states[context]))
                exact_states += 1
                assert owner.checkpoint(tokens[other]) == other_before
        for context in contexts:
            before = owner.checkpoint(tokens[context])
            observed = owner.forecast(tokens[context], row["pending"], row["delay"])
            expected = direct[context].forecast(states[context], row["pending"], row["delay"])
            assert observed.probabilities.tobytes() == expected.probabilities.tobytes()
            assert observed.physical_time == expected.physical_time
            assert owner.checkpoint(tokens[context]) == before
            exact_forecasts += 1
            outputs.append({"replay_id": row["replay_id"], "context_id": context,
                            "artifact_sha256": tokens[context].artifact_sha256,
                            "probability_plus": observed.probability_plus,
                            "state_digest": tokens[context].state_digest,
                            "original_model_checkpoint_sha256": digest(direct[context].checkpoint(states[context]))})
    checks["all_histories_replayed_in_both_explicit_contexts"] = len(outputs) == 24
    checks["exact_model_states"] = exact_states == 568
    checks["exact_model_evidence"] = exact_evidence == 568
    checks["exact_model_forecasts"] = exact_forecasts == 24
    checks["interleaved_contexts_and_readonly_forecasts_preserve_other_state"] = True
    replay_counts = owner.call_counts()
    negative_checks, negative_counts = check_contract(module, entries, histories[0]["observations"][0])
    checks.update(negative_checks)
    checks["artifacts_unchanged"] = all(path.read_bytes() == raw for path, raw in paths)
    checks["original_NoUpdate_unchanged"] = (args.artifacts / "ADOPTION_RESULT.json").read_bytes() == original_adoption
    result = {"schema": "hepta.phase-context.mechanical-result.v1", "protocol_sha256": digest(protocol_raw),
              "checks": checks, "all_passed": all(checks.values()), "check_count": len(checks),
              "existing_history_count": 12, "independent_new_task_samples": 0,
              "replay_success_counts": replay_counts, "negative_and_retry_test_counts": negative_counts,
              "exact_state_comparisons": exact_states, "exact_evidence_comparisons": exact_evidence,
              "exact_forecast_comparisons": exact_forecasts, "outputs": outputs,
              "native_HeptaCell_integration": False, "production_modified": False,
              "old_single_context_adoption": "NoUpdate", "quality_claim": "None; mechanical reuse of existing histories",
              "source_sha256": {name: digest(Path(__file__).with_name(name).read_bytes()) for name in
                                  ("context_owner.py", "context_contract_checks.py", "verify_context_owner.py")}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as handle:
        handle.write(canonical(result) + b"\n")
    print(json.dumps({key: result[key] for key in
                     ("all_passed", "check_count", "replay_success_counts", "independent_new_task_samples")}, indent=2))
    assert result["all_passed"]


if __name__ == "__main__":
    main()
