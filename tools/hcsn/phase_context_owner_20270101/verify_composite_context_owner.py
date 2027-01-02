"""Mechanical source/ownership checks on existing histories; no task labels."""
import argparse
from dataclasses import asdict, replace
import importlib.util
import json
from pathlib import Path
import sys

from context_owner import canonical, digest
from composite_context_owner import make_composite_owner


def load_module(name, path, expected):
    if digest(path.read_bytes()) != expected:
        raise ValueError("source identity mismatch: " + name)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("protocol", "histories", "artifacts", "model-source", "gate-source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    raw_protocol = args.protocol.read_bytes()
    protocol = json.loads(raw_protocol)
    history_bytes = args.histories.read_bytes()
    assert digest(history_bytes) == protocol["histories_sha256"]
    histories = json.loads(history_bytes)
    assert len(histories) == 12 and all(set(row) == {"replay_id", "observations", "pending", "delay"} for row in histories)
    model = load_module("composite_replay_model", args.model_source, protocol["model_source_sha256"])
    gate_module = load_module("composite_replay_gate", args.gate_source, protocol["gate_source_sha256"])
    composite = args.protocol.with_name("COMPOSITE_ARTIFACT.json").read_bytes()
    assert digest(composite) == protocol["composite_artifact_sha256"] == protocol["gate_id"]
    artifacts = tuple((args.artifacts / name).read_bytes() for name in ("parent.json", "candidate.json"))
    old_adoption = (args.artifacts / "ADOPTION_RESULT.json").read_bytes()
    assert digest(old_adoption) == protocol["old_adoption_sha256"]
    assert json.loads(old_adoption)["status"] == "NoUpdate"
    kwargs = {"expected_gate_source_sha256": protocol["gate_source_sha256"],
              "expected_owner_source_sha256": protocol["context_owner_sha256"]}
    handle = make_composite_owner(model, gate_module, protocol["owner_id"], protocol["contexts"],
                                  composite, artifacts, **kwargs)
    owner, direct = handle.owner, handle.gate
    comparisons, outputs, latest = 0, [], {}
    first_retry = None
    for row in histories:
        tokens, states = {}, {}
        for binding in handle.bindings:
            context = binding.context_id
            tokens[context] = owner.open_stream(context, row["replay_id"],
                expected_artifact_sha256=binding.artifact_sha256, epoch=1)
            states[context] = direct.initial()
        for index, (observed, sensor, elapsed) in enumerate(row["observations"]):
            for context in protocol["contexts"]:
                other = next(key for key in protocol["contexts"] if key != context)
                other_before = owner.checkpoint(tokens[other])
                old_token = tokens[context]
                receipt = owner.observe(old_token, observed, sensor, elapsed, operation_id=f"event_{index}")
                states[context], evidence = direct.observe(states[context], observed, sensor, elapsed)
                tokens[context] = receipt.token
                assert receipt.evidence == evidence
                assert json.loads(owner.checkpoint(receipt.token))["model_checkpoint"] == json.loads(direct.checkpoint(states[context]))
                assert owner.checkpoint(tokens[other]) == other_before
                comparisons += 1
                if first_retry is None:
                    first_retry = (old_token, observed, sensor, elapsed, receipt)
        for context in protocol["contexts"]:
            before = owner.checkpoint(tokens[context])
            prediction = owner.forecast(tokens[context], row["pending"], row["delay"])
            expected = direct.forecast(states[context], row["pending"], row["delay"])
            assert prediction == expected
            assert owner.checkpoint(tokens[context]) == before
            outputs.append({"replay_id": row["replay_id"], "context_id": context,
                            "prediction": asdict(prediction), "owner_state_digest": tokens[context].state_digest})
            latest[(context, row["replay_id"])] = tokens[context]
    counts = owner.call_counts()
    checks = {"all_12_histories_both_contexts": len(outputs) == 24,
              "568_exact_evidence_and_checkpoint_comparisons": comparisons == 568,
              "24_exact_gate_forecasts": counts["forecast_successes"] == 24,
              "other_context_unchanged_after_every_update": True,
              "forecast_does_not_mutate_state": True,
              "posterior_changes_from_neutral_prior_using_observations": any(
                  row["prediction"]["context_probabilities"] != (.5, .5) for row in outputs)}
    token = next(iter(latest.values()))
    before = owner.checkpoint(token)
    other_context = next(key for key in protocol["contexts"] if key != token.context_id)
    try:
        owner.forecast(replace(token, context_id=other_context), 0)
    except ValueError:
        checks["wrong_context_rejected_even_with_identical_composite_identity"] = owner.checkpoint(token) == before
    else:
        checks["wrong_context_rejected_even_with_identical_composite_identity"] = False
    old_token, observed, sensor, elapsed, original_receipt = first_retry
    assert owner.observe(old_token, observed, sensor, elapsed, operation_id="event_0") == original_receipt
    checks["late_exact_retry_has_no_new_gate_update"] = owner.call_counts()["observe_successes"] == counts["observe_successes"]
    for name, changed_artifact, changed_cells, changed_kwargs in (
        ("wrong_ordered_cells", composite, artifacts[::-1], kwargs),
        ("wrong_gate_source", composite, artifacts, dict(kwargs, expected_gate_source_sha256="0" * 64)),
        ("wrong_owner_source", composite, artifacts, dict(kwargs, expected_owner_source_sha256="0" * 64)),
        ("single_model_is_not_composite", artifacts[0], artifacts, kwargs),
        ("changed_prior_rejected", canonical(dict(json.loads(composite), prior_exact=["1/4", "3/4"])), artifacts, kwargs),
        ("context_label_gate_rejected", canonical(dict(json.loads(composite), source_context_used_as_cell_label=True)), artifacts, kwargs),
    ):
        try:
            make_composite_owner(model, gate_module, "reject-test", protocol["contexts"],
                                 changed_artifact, changed_cells, **changed_kwargs)
        except ValueError:
            checks[name] = True
        else:
            checks[name] = False
    checks["two_F32_artifacts_unchanged"] = all((args.artifacts / name).read_bytes() == raw
        for name, raw in zip(("parent.json", "candidate.json"), artifacts))
    checks["old_NoUpdate_unchanged"] = (args.artifacts / "ADOPTION_RESULT.json").read_bytes() == old_adoption
    result = {"schema": "hepta.phase-context.composite-mechanical-result.v1",
              "protocol_sha256": digest(raw_protocol), "checks": checks, "check_count": len(checks),
              "all_passed": all(checks.values()), "identity_kind": handle.identity_kind,
              "legacy_token_model_id_semantics": "composite gate_id; not a single model weight identity",
              "gate_id": direct.gate_id, "composite_runtime_id": handle.composite_runtime_id,
              "owner_gate_call_counts": counts, "component_state_advances": 2 * comparisons,
              "existing_histories": 12, "independent_new_task_samples": 0,
              "old_single_context_decision": "NoUpdate", "quality_claim": "None; mechanical replay",
              "outputs": outputs, "source_sha256": {name: digest(Path(__file__).with_name(name).read_bytes())
                 for name in ("composite_context_owner.py", "verify_composite_context_owner.py", "context_owner.py")}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as handle_out:
        handle_out.write(canonical(result) + b"\n")
    print(json.dumps({key: result[key] for key in ("all_passed", "check_count", "owner_gate_call_counts",
                                                  "component_state_advances", "independent_new_task_samples")}, indent=2))
    assert result["all_passed"]


if __name__ == "__main__":
    main()
