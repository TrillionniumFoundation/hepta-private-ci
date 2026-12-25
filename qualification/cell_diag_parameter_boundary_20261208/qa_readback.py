"""Inspect preserved bytes, arrays and FD sign journals; never import a model."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def packed(value):
    value = np.ascontiguousarray(value)
    return {"shape": list(value.shape), "dtype": value.dtype.str, "hex": value.tobytes().hex()}


def unpacked(value):
    return np.frombuffer(bytes.fromhex(value["hex"]), dtype=value["dtype"]).reshape(value["shape"])


def npz(path):
    with np.load(path, allow_pickle=False) as values:
        return {name: values[name].copy() for name in values.files}


def boundary_snapshot(path):
    outer = json.loads(path.read_text())
    descriptor = json.loads(bytes.fromhex(outer["boundary_hex"]))
    state = json.loads(bytes.fromhex(outer["state_hex"]))
    assert outer["global_ordinal"] == outer["offset"] + state["ordinal"]
    return descriptor, state, outer


def main():
    root = Path(sys.argv[1]).resolve()
    source = root / "cloud/originals/source"
    results = source / "results"
    freeze = json.loads((root / "FROZEN_BUNDLE.json").read_text())
    assert sha((source / "PLAN.json").read_bytes()) == freeze["plan_sha256"]
    assert sha((source / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_bytes()) == freeze["manifest_sha256"]
    manifest = json.loads((source / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
    for name, meta in manifest["files"].items():
        raw = (source / name).read_bytes()
        assert sha(raw) == meta["sha256"] and len(raw) == meta["bytes"]
        assert raw == (root / "source" / name).read_bytes()
    artifacts = json.loads((results / "ARTIFACT_MANIFEST.json").read_text())
    assert set(artifacts) == {str(p.relative_to(results)) for p in results.rglob("*") if p.is_file() and p.name != "ARTIFACT_MANIFEST.json"}
    for name, meta in artifacts.items():
        raw = (results / name).read_bytes()
        assert sha(raw) == meta["sha256"] and len(raw) == meta["bytes"]
    plan = json.loads((source / "PLAN.json").read_text())
    report = json.loads((results / "report.json").read_text())
    bootstrap = json.loads((root / "cloud/originals/bootstrap.json").read_text())
    assert sha((results / "report.json").read_bytes()) == bootstrap["report_sha256"]
    assert bootstrap["attempted_campaigns"] == bootstrap["completed_campaigns"] == 1 and bootstrap["returncode"] == 0
    assert report["all_checks_passed"] and report["attempted_cases"] == report["completed_cases"] == report["passed_cases"] == 3
    assert report["plan_sha256"] == freeze["plan_sha256"] and report["new_independent_tasks"] == 0
    assert (root / "cloud/originals/experiment.stderr").read_bytes() == b""
    checks, refusal_ids, fd_calls, actual_fit_steps = [], [], 0, 0
    for spec, row in zip(plan["cases"], report["cases"], strict=True):
        assert spec["id"] == row["id"] and row["passed"] and row["completed"]
        directory = results / spec["id"]
        before, after = npz(directory / "update_before.npz"), npz(directory / "update_after.npz")
        assert all(not np.count_nonzero(value) for name, value in before.items() if name.startswith(("m_", "v_")))
        record = json.loads((directory / "actual_update.json").read_text())
        actual_fit_steps += record["step_after"]-record["step_before"]
        config = spec["config"]
        parameter_record = {name[2:]: packed(value) for name, value in after.items() if name.startswith("p_")}
        descriptor = {"source_sha256": plan["operator_sha256"], "config": config,
                      "runtime_dimensions": [1, 1, 2, 1], "optimizer_steps": record["step_after"], "parameters": parameter_record}
        assert sha(canonical(descriptor)) == record["new_identity"]["model_digest"]
        encoder_equal = all(before["p_"+name].tobytes() == after["p_"+name].tobytes() for name in ("Wx", "bx", "decay"))
        assert encoder_equal == spec["encoder_bytes_equal"] == row["encoder_bytes_equal"]
        origin_bytes = (directory / "origin.snapshot").read_bytes()
        origin = json.loads(origin_bytes)
        assert origin["identity"] == spec["old_identity"] and origin["ordinal"] == 1
        snapshots = {}
        names = ("replay", "detach", "readout_only") if encoder_equal else ("replay", "detach")
        for name in names:
            initial_d, initial, initial_o = boundary_snapshot(directory / (name+"_initial.snapshot"))
            terminal_d, terminal, terminal_o = boundary_snapshot(directory / (name+"_terminal.snapshot"))
            assert initial_d == terminal_d and initial_d["origin_snapshot_digest"] == sha(origin_bytes)
            assert initial_d["new_identity"] == record["new_identity"] and initial_d["global_cutoff"] == 1
            assert initial_o["global_ordinal"] == 1 and terminal_o["global_ordinal"] == 2
            if name != "replay":
                assert initial["h"] == origin["h"]
                assert (initial["e"] == origin["e"]) if name == "readout_only" else not np.count_nonzero(unpacked(initial["e"]))
            snapshots[name] = terminal
            proposal = json.loads((directory / (name+".proposal")).read_text())
            assert proposal["boundary_hex"] == terminal_o["boundary_hex"]
            assert proposal["boundary_digest"] == sha(bytes.fromhex(proposal["boundary_hex"]))
            assert proposal["global_terminal_ordinal"] == 2
        if encoder_equal:
            assert snapshots["readout_only"]["h"] == snapshots["replay"]["h"]
            assert snapshots["readout_only"]["e"] == snapshots["replay"]["e"]
        diagnostics = npz(directory / "diagnostics.npz")
        coordinates = [(name, tuple(index)) for name, index in json.loads((directory / "coordinates.json").read_text())]
        assert len(coordinates) == 10
        tol = plan["tolerances"]
        np.testing.assert_allclose(diagnostics["replay_gradient"], diagnostics["bptt"], atol=tol["analytic_atol"], rtol=tol["analytic_rtol"])
        if encoder_equal:
            np.testing.assert_allclose(diagnostics["readout_only_gradient"], diagnostics["bptt"], atol=tol["analytic_atol"], rtol=tol["analytic_rtol"])
        np.testing.assert_allclose(diagnostics["e"]-diagnostics["detach_e"], diagnostics["old_e"]*diagnostics["alpha"], atol=tol["analytic_atol"], rtol=tol["analytic_rtol"])
        for name in ("replay", "detach"):
            for fd in diagnostics[name+"_fd"]:
                np.testing.assert_allclose(fd, diagnostics[name+"_gradient"], atol=tol["fd_atol"], rtol=tol["fd_rtol"])
        journal = [json.loads(line) for line in (directory / "fd-events.jsonl").read_text().splitlines()]
        assert len(journal) == 120
        seen = {(item["mode"], item["grid"], item["parameter"], tuple(item["index"]), item["sign"]): item for item in journal}
        assert len(seen) == len(journal)
        for mode in ("replay", "detach"):
            for grid, epsilon in enumerate(plan["finite_difference_relative_steps"]):
                reconstructed = []
                for name, index in coordinates:
                    original = float(after["p_"+name][index])
                    step = epsilon*max(1.0, abs(original))
                    losses = []
                    for sign in (1, -1):
                        event = seen[(mode, grid, name, index, sign)]
                        assert event["step_hex"] == step.hex() and event["value_hex"] == (original+sign*step).hex()
                        losses.append(float.fromhex(event["loss_hex"]))
                    reconstructed.append((losses[0]-losses[1])/(2*step))
                assert np.array_equal(np.array(reconstructed), diagnostics[mode+"_fd"][grid])
        fd_calls += len(journal)
        refusal_ids.extend(item["id"] for item in row["refusals"])
        assert all(item["origin_unchanged"] and item["source_calls"] == 0 for item in row["refusals"])
        checks.append({"case": spec["id"], "encoder_bytes_equal": encoder_equal, "fit_steps": record["step_after"],
                       "fd_sign_evaluations_reconstructed": len(journal), "coordinates_per_objective": 10,
                       "max_replay_error_vs_source_bptt": float(np.max(np.abs(diagnostics["replay_gradient"]-diagnostics["bptt"]))),
                       "max_stale_error_vs_source_bptt": float(np.max(np.abs(diagnostics["stale_invalid"]-diagnostics["bptt"]))),
                       "max_fd_errors": {name: float(np.max(np.abs(diagnostics[name+"_fd"]-diagnostics[name+"_gradient"]))) for name in ("replay", "detach")}})
    assert fd_calls == 360 and actual_fit_steps == 2 and sorted(refusal_ids) == sorted(plan["refusal_cases"])
    for name, count in plan["budget"]["source_calls"].items():
        observed = report["source_calls"][name]
        assert observed["attempted"] == observed["returned"] == count
        assert observed["nonnull_returned"] == (0 if name == "__init__" else count)
    result = {"schema": "hepta.parameter-boundary.readback-qa.v1", "all_checks_passed": True,
              "frozen_files_verified": len(manifest["files"]), "result_artifacts_verified": len(artifacts),
              "checks": checks, "fd_sign_evaluations_reconstructed": fd_calls, "actual_optimizer_steps": actual_fit_steps,
              "refusals_verified": len(refusal_ids), "source_count_gate": True,
              "scope": "Read-only byte/array/journal verification; zero Model import/construction/forward/backward/optimizer or new FD objective execution"}
    with (root / "QA.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False); stream.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
