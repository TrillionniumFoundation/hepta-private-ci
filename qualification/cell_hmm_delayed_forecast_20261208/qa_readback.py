"""Read original artifacts only: no Model imports, RNG, forward or optimizer calls."""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unpack(value):
    return np.frombuffer(bytes.fromhex(value["hex"]), dtype=value["dtype"]).reshape(value["shape"])


def json_file(path):
    return json.loads(path.read_text())


def verify_manifest(directory, manifest):
    for name, expected in manifest.items():
        relative = Path(name)
        assert not relative.is_absolute() and ".." not in relative.parts
        raw = (directory / relative).read_bytes()
        assert expected == {"bytes": len(raw), "sha256": digest(raw)}, name
    return len(manifest)


def maximum_difference(left, right):
    return float(np.max(np.abs(left-right)))


def scalar_adam(before, after, gradients, controls):
    count = int(before["steps"]) + 1
    assert int(after["steps"]) == count
    norm = math.hypot(*(float(x) for value in gradients.values() for x in value.flat))
    cap, rate = controls["gradient_cap"], controls["learning_rate"]
    largest = max(abs(float(x)) for value in gradients.values() for x in value.flat)
    assert largest > 0
    residual = {"p": 0.0, "m": 0.0, "v": 0.0}
    for key, values in gradients.items():
        for index in np.ndindex(values.shape):
            gradient = float(values[index])
            if norm > cap:
                gradient = gradient / norm * cap
            first = .9 * float(before["m_"+key][index]) + .1 * gradient
            second = .999 * float(before["v_"+key][index]) + .001 * gradient * gradient
            parameter = float(before["p_"+key][index]) - rate * (first/(1-.9**count)) / (math.sqrt(second/(1-.999**count))+1e-8)
            for prefix, expected in (("p", parameter), ("m", first), ("v", second)):
                residual[prefix] = max(residual[prefix], abs(float(after[prefix+"_"+key][index])-expected))
    return residual


def main():
    root = Path(__file__).resolve().parent
    source = Path(sys.argv[1]).resolve()
    results = source / "results"
    plan = json_file(source / "PLAN.json")
    source_manifest = json_file(source / "PRE_EXECUTION_SOURCE_MANIFEST.json")["files"]
    artifacts = json_file(results / "ARTIFACT_MANIFEST.json")
    report = json_file(results / "report.json")
    qa = {"schema": "hepta.hmm.offline-raw-readback.v1", "model_imports": 0, "model_calls": 0,
          "data_rng_calls": 0, "optimizer_calls": 0, "new_independent_tasks": 0,
          "source_files_verified": verify_manifest(source, source_manifest),
          "artifacts_verified": verify_manifest(results, artifacts),
          "original_report_sha256": digest((results / "report.json").read_bytes()),
          "original_report_all_checks_passed": report["all_checks_passed"],
          "repetitions": [], "scientific_inference": None}
    frozen = json_file(root / "source/PRE_EXECUTION_SOURCE_MANIFEST.json")["files"]
    assert source_manifest == frozen
    # A failed final mechanical gate is never relabeled as an accepted campaign.
    # Fully retained repetitions can still be examined without rerunning operators.
    if report["passed_repetitions"] != 2:
        qa["scope"] = "Partial campaign retained; no rerun, no changed acceptance gate."
        (root / "QA.json").write_text(json.dumps(qa, indent=2)+"\n")
        print(json.dumps(qa, indent=2))
        return
    audit = json_file(results / "source-audit/audit.json")
    cold = json_file(results / "cold-report.json")
    exceptions = audit["source_exceptions"] + cold["audit"]["source_exceptions"]
    grouped = {}
    for row in exceptions:
        key = row["function"] + ":" + row["type"] + ":" + row["message"]
        grouped[key] = grouped.get(key, 0) + 1
    qa["original_exception_events"] = grouped
    qa["original_auxiliary_budget"] = {}
    for name, expected in plan["budget"]["auxiliary_exact_calls"].items():
        main_value = audit["auxiliary_calls"].get(name, {})
        cold_value = cold["audit"]["auxiliary_calls"].get(name, {})
        qa["original_auxiliary_budget"][name] = {"expected": expected,
            **{field: main_value.get(field, 0)+cold_value.get(field, 0)
               for field in ("attempted", "returned", "exceptions")}}
    gradients = {row["scope"]: row["file"] for row in audit["source_bptt_gradient_events"]}
    error = {"p": 0.0, "m": 0.0, "v": 0.0}
    physical = 0
    for row in audit["physical_transitions"]:
        index = row["index"]
        prefix = results / "source-audit"
        gradfile = prefix / (gradients[row["scope"]] if row["source"] == "original.fit_step"
                             else "transition-"+str(index)+"-gradients.npz")
        with np.load(prefix / ("transition-"+str(index)+"-before.npz"), allow_pickle=False) as before, \
             np.load(prefix / ("transition-"+str(index)+"-after.npz"), allow_pickle=False) as after, \
             np.load(gradfile, allow_pickle=False) as values:
            current = scalar_adam(before, after, {k: values[k] for k in values.files}, plan["controls"])
        for key, value in current.items():
            error[key] = max(error[key], value)
        physical += 1
    qa.update(independent_scalar_adam_transitions=physical, scalar_adam_max_abs_error=error)
    for spec in plan["repetitions"]:
        directory = results / ("repeat-"+str(spec["repeat"]))
        item = {"repeat": spec["repeat"], "gradient_coordinates_checked": 0,
                "max_gradient_pair_error": 0.0, "max_state_pair_error": 0.0, "scores": {}}
        with np.load(directory / "control-data.npz", allow_pickle=False) as data:
            for split in ("training", "evaluation"):
                observed = data[split+"_observed"]
                latent = data[split+"_latent"]
                target = data[split+"_target"]
                assert observed.shape[1:] == (8, 1) and latent.shape == (len(observed), 9)
                assert np.array_equal(target, latent[:, 8])
                assert np.isin(observed, (-1, 1)).all() and np.isin(latent, (0, 1)).all()
            for episode in range(plan["task"]["training_episodes"]):
                for arm in (*plan["arms"], "bayes", "memoryless"):
                    record = json_file(directory / "training-chronology/forecasts" / arm / (str(episode).zfill(3)+".json"))
                    assert np.array_equal(unpack(record["history"]), data["training_observed"][episode:episode+1])
                    assert record["observation_cutoff"] == 8 and record["target_time"] == 9
                    assert not {"target_value", "target_digest", "allowed", "body_digest"}.intersection(record)
                scope = "repeat-"+str(spec["repeat"])+":bptt_replay:update:"+str(episode)
                proposal = json_file(directory / "trace_replay/updates" / str(episode).zfill(3) / "raw-proposal.json")
                with np.load(results / "source-audit" / gradients[scope], allow_pickle=False) as original:
                    for key in original.files:
                        actual = original[key]
                        counterpart = unpack(proposal["gradients"][key])
                        np.testing.assert_allclose(actual, counterpart, **plan["equivalence_tolerance"])
                        item["gradient_coordinates_checked"] += actual.size
                        item["max_gradient_pair_error"] = max(item["max_gradient_pair_error"], maximum_difference(actual, counterpart))
                relative = "updates/"+str(episode).zfill(3)+"/model.npz"
                with np.load(directory / "bptt_replay" / relative, allow_pickle=False) as a, \
                     np.load(directory / "trace_replay" / relative, allow_pickle=False) as b:
                    assert a.files == b.files and int(a["steps"]) == int(b["steps"])
                    for name in a.files:
                        if name.startswith(("p_", "m_", "v_")):
                            np.testing.assert_allclose(a[name], b[name], **plan["equivalence_tolerance"])
                            item["max_state_pair_error"] = max(item["max_state_pair_error"], maximum_difference(a[name], b[name]))
            with np.load(directory / "scores.npz", allow_pickle=False) as scores:
                assert np.array_equal(scores["evaluation_targets"], data["evaluation_target"])
                for arm in (*plan["arms"], "bayes", "memoryless"):
                    logits = scores[arm+"_evaluation_logits"]
                    gap = logits[:, 1]-logits[:, 0]
                    nll = np.logaddexp(0, np.where(scores["evaluation_targets"] == 1, -gap, gap))
                    np.testing.assert_allclose(nll, scores[arm+"_evaluation_nll"], atol=0, rtol=0)
                    delta = nll-scores["memoryless_evaluation_nll"]
                    item["scores"][arm] = {"nll": float(nll.mean()),
                        "paired_minus_memoryless_mean": float(delta.mean()),
                        "conditional_pair_sample_se": float(delta.std(ddof=1)/math.sqrt(len(delta)))}
        qa["repetitions"].append(item)
    qa["scope"] = "Raw-array verification and descriptive rescoring only. No new execution of source operators; scalar Adam is an independent arithmetic readback, not an optimizer invocation."
    (root / "QA.json").write_text(json.dumps(qa, indent=2)+"\n")
    print(json.dumps(qa, indent=2))


if __name__ == "__main__":
    main()
