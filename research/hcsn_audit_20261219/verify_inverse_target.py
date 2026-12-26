"""Independent read-only audit; never import the trained algorithm modules."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.integrate import quad
from scipy.special import expit, logsumexp, ndtr


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def raw_physical(parameters, horizon, reset):
    x, sigma, refractory, kappa = (parameters[:, i] for i in range(4))
    duration = horizon - refractory
    w = x / (sigma * np.sqrt(horizon))
    v = (x + reset) / (sigma * np.sqrt(duration))
    phi_w = np.exp(-w * w / 2) / np.sqrt(2 * np.pi)
    phi_v = np.exp(-v * v / 2) / np.sqrt(2 * np.pi)
    return np.stack((kappa * x * x,
                     2 * ((1 - w * w) * ndtr(-w) + w * phi_w),
                     2 * (ndtr(-w) + ndtr(-v)),
                     w * phi_w / horizon + v * phi_v / duration), axis=1)


def evaluate(encoder, inputs, readout, bias, protocol):
    groups = protocol["dimensions"]["populations"]
    low = np.asarray(protocol["physical_box"]["lower"])[None, :, None]
    high = np.asarray(protocol["physical_box"]["upper"])[None, :, None]
    latent = encoder @ inputs
    physical = low + (high - low) * expit(latent.reshape(groups, 4, -1))
    raw = raw_physical(physical, protocol["physics"]["horizon"],
                       protocol["physics"]["reset_margin"]).reshape(4 * groups, -1)
    return latent, physical, raw, readout @ raw + bias[:, None]


def metrics(logits, labels):
    losses = logsumexp(logits, axis=0) - logits[labels, np.arange(len(labels))]
    predictions = logits.argmax(axis=0)
    confusion = np.zeros((len(logits), len(logits)), dtype=np.int64)
    np.add.at(confusion, (labels, predictions), 1)
    denominator = confusion.sum(0) + confusion.sum(1)
    f1 = np.divide(2 * confusion.diagonal(), denominator,
                   out=np.zeros(len(logits)), where=denominator > 0)
    return {"mean_ce": float(losses.mean()), "accuracy": float((labels == predictions).mean()),
            "macro_f1": float(f1.mean()), "confusion": confusion.tolist()}, losses


def verify(run, protocol_path, manifest_path, output):
    started = time.perf_counter()
    protocol = json.loads(protocol_path.read_text())
    summary = json.loads((run / "summary.json").read_text())
    cost = json.loads((run / "completion_receipt.json").read_text())
    manifest = json.loads(manifest_path.read_text())
    failures, maxima, reports, scientific_gates = [], {}, [], []
    totals, checks = Counter(), 0

    def require(condition, label, detail=None):
        nonlocal checks
        checks += 1
        if not bool(condition):
            failures.append({"check": label, "detail": detail})

    def close(actual, expected, label, atol=2e-11, rtol=2e-10):
        actual, expected = np.asarray(actual), np.asarray(expected)
        error = float(np.max(np.abs(actual - expected), initial=0))
        maxima[label] = max(maxima.get(label, 0), error)
        require(actual.shape == expected.shape and np.allclose(actual, expected, atol=atol, rtol=rtol), label, error)

    require(summary["protocol_sha256"] == digest(protocol_path), "protocol identity")
    require(summary["manifest_sha256"] == digest(manifest_path), "manifest identity")
    require(manifest_path.resolve() == (protocol_path.parent / protocol["source_manifest"]).resolve(), "declared manifest")
    for entry in manifest["files"]:
        path = protocol_path.parent / entry["path"]
        require(path.stat().st_size == entry["bytes"] and digest(path) == entry["sha256"], "source identity", entry["path"])
    require(summary["sources_unchanged"] and not summary["torch_imported"], "source and no-torch receipt")
    expected_names = {f"seed_{seed}_{case}" for seed in protocol["seeds"] for case in protocol["cases"]}
    require({entry["name"] for entry in summary["cases"]} == expected_names, "complete frozen case set")
    require(len(summary["cases"]) == len(expected_names) and not summary["seed_errors"], "no duplicated or lost case")
    settings = protocol["algorithm"]
    lower = np.asarray(protocol["physical_box"]["lower"])[None, :, None]
    upper = np.asarray(protocol["physical_box"]["upper"])[None, :, None]
    for entry in summary["cases"]:
        directory = run / entry["name"]
        require(digest(directory / "summary.json") == entry["summary_sha256"], "root case summary hash", entry["name"])
        require(digest(directory / "arrays.npz") == entry["arrays_sha256"], "root case arrays hash", entry["name"])
        record = json.loads((directory / "summary.json").read_text())
        require(record.get("arrays_sha256") == digest(directory / "arrays.npz"), "case JSON/NPZ paired", entry["name"])
        require(entry["execution_status"] == "complete", "case execution completed", entry["name"])
        totals.update(entry["closed_ledger"]["counts"])
        if entry["execution_status"] != "complete":
            reports.append({"name": entry["name"], "error": entry.get("error")})
            scientific_gates.append(False)
            continue
        with np.load(directory / "arrays.npz", allow_pickle=False) as arrays:
            readout, bias, inputs, labels, protected = (arrays[k] for k in ("B_initial", "b_initial", "X", "labels", "Q"))
            initial, final = arrays["A_initial"], arrays["A_final"]
            unchanged = np.array_equal(readout, arrays["B_final"]) and np.array_equal(bias, arrays["b_final"])
            require(unchanged, "fixed readout and bias")
            close(protected.T @ protected, np.eye(protected.shape[1]), "protected orthogonality")
            projected = (np.eye(inputs.shape[0]) - protected @ protected.T) @ inputs
            inverse = np.linalg.pinv(projected, rcond=settings["svd_relative_rank_threshold"])
            close(inverse, arrays["projected_input_pseudoinverse"], "projected pseudoinverse")
            direction = (np.linalg.pinv(readout, rcond=settings["svd_relative_rank_threshold"])[:, labels]
                         if record["target_mode"] == "orthogonal_pseudoinverse" else readout.T[:, labels] / 400)
            close(direction, arrays["raw_direction"], "raw target direction")
            for state, encoder in (("initial", initial), ("final", final)):
                latent, physical, raw, logits = evaluate(encoder, inputs, readout, bias, protocol)
                for key, value in (("latent", latent), ("raw", raw), ("logits", logits)):
                    close(value, arrays[state + "_train_" + key], "train " + key)
                scores, losses = metrics(logits, labels)
                close(losses, arrays[state + "_train_losses"], "train losses")
                for key in scores:
                    close(scores[key], record[state + "_train"][key], "train metric " + key)
                hold_logits = evaluate(encoder, arrays["heldout_X"], readout, bias, protocol)[-1]
                close(hold_logits, arrays["heldout_" + state + "_logits"], "heldout logits")
                hold_scores, hold_losses = metrics(hold_logits, arrays["heldout_labels"])
                close(hold_losses, arrays["heldout_" + state + "_losses"], "heldout losses")
                for key in hold_scores:
                    close(hold_scores[key], record["heldout_" + state][key], "heldout metric " + key)
                w = physical[:, 0, 0] / (physical[:, 1, 0] * np.sqrt(protocol["physics"]["horizon"]))
                for group, value in enumerate(w):
                    risk_integral = quad(lambda z: 4 * z * ndtr(-z), float(value), np.inf,
                                         epsabs=1e-12, epsrel=1e-12)[0]
                    close(risk_integral, raw[4 * group + 1, 0], "risk positive integral")
            current = initial.copy()
            accepted = candidates = inverse_calls = inverse_completed = inverse_box = 0
            minimum_ce_drop, rowspace_rejections = None, 0
            for step in record["steps"]:
                step_index = step["step"]
                close(current, arrays[f"step_{step_index:02d}_A_before"], "step before")
                old_latent, _, old_raw, old_logits = evaluate(current, inputs, readout, bias, protocol)
                _, old_losses = metrics(old_logits, labels)
                require([item["exponent"] for item in step["candidates"]] == list(range(len(step["candidates"]))), "fixed step-size order")
                accepted_here = 0
                for candidate in step["candidates"]:
                    candidates += 1
                    exponent, eta = candidate["exponent"], candidate["eta"]
                    require(eta == 2.0 ** (-exponent), "fixed candidate eta")
                    prefix = f"step_{step_index:02d}_candidate_{exponent:02d}_"
                    target, ideal = old_raw + eta * direction, old_logits + eta * readout @ direction
                    close(target, arrays[prefix + "raw_target"], "candidate raw target")
                    close(ideal, arrays[prefix + "ideal_logits"], "ideal logits")
                    close(metrics(ideal, labels)[1], arrays[prefix + "ideal_losses"], "ideal losses")
                    inverse_calls += len(candidate["inverse_records"])
                    inverse_completed += sum(item["physical_inverse_completed"] for item in candidate["inverse_records"])
                    inverse_box += sum(item["box_feasible"] for item in candidate["inverse_records"])
                    recovered, available = arrays[prefix + "inverse_parameters"], arrays[prefix + "inverse_available"]
                    for group, sample in np.argwhere(available):
                        actual = raw_physical(recovered[group:group + 1, :, sample:sample + 1],
                            protocol["physics"]["horizon"], protocol["physics"]["reset_margin"]).reshape(4)
                        close(actual, target[4 * group:4 * group + 4, sample], "inverse forward replay")
                    if prefix + "latent_target" in arrays:
                        target_latent = arrays[prefix + "latent_target"]
                        change = target_latent - old_latent
                        residual = change @ (inverse @ projected) - change
                        close(residual, arrays[prefix + "rowspace_residual"], "row-space residual")
                    rowspace_rejections += candidate["status"] == "rowspace_incompatible"
                    if candidate["status"] == "accepted":
                        accepted += 1
                        accepted_here += 1
                        require(candidate is step["candidates"][-1], "first accept ends search")
                        require(all(type(value) is bool and value for value in candidate["gates"].values()), "serialized accepted gates")
                        require(np.all(available) and np.all(recovered > lower) and np.all(recovered < upper), "accepted physical box")
                        update = change @ inverse
                        close(update, arrays[prefix + "delta_A"], "minimum norm update")
                        proposed = current + update
                        close(proposed, arrays[prefix + "proposed_A"], "proposed encoder")
                        latent, _, raw, logits = evaluate(proposed, inputs, readout, bias, protocol)
                        close(raw, arrays[prefix + "actual_raw"], "accepted raw")
                        close(logits, arrays[prefix + "actual_logits"], "accepted logits")
                        _, losses = metrics(logits, labels)
                        close(losses, arrays[prefix + "actual_losses"], "accepted losses")
                        guard = 64 * np.finfo(float).eps * max(1.0, float(old_losses.mean()))
                        require(float(old_losses.mean() - losses.mean()) > guard, "actual mean CE decreases")
                        require(np.linalg.norm(latent - target_latent) / np.linalg.norm(change) <= settings["relative_latent_target_residual_tolerance"], "accepted latent tolerance")
                        require(np.linalg.norm(raw - target) / np.linalg.norm(target - old_raw) <= settings["relative_raw_target_residual_tolerance"], "accepted raw tolerance")
                        require(np.linalg.norm(logits - ideal) / np.linalg.norm(eta * readout @ direction) <= settings["relative_logit_target_residual_tolerance"], "accepted logit tolerance")
                        require(np.linalg.norm(update @ protected) / np.linalg.norm(update) <= settings["relative_protection_residual_tolerance"], "per-edit preservation")
                        drop = float(np.min(old_losses - losses))
                        minimum_ce_drop = drop if minimum_ce_drop is None else min(minimum_ce_drop, drop)
                        current = proposed
                require(accepted_here <= 1, "at most one update per step")
                if not accepted_here:
                    require(len(step["candidates"]) == 31 and step is record["steps"][-1], "stall consumes grid and ends")
                close(current, arrays[f"step_{step_index:02d}_A_after"], "step after")
            close(current, final, "final encoder chain")
            counts = entry["closed_ledger"]["counts"]
            for name, observed in (("candidate_attempts", candidates), ("candidate_accepted", accepted),
                                   ("candidate_rejected", candidates - accepted), ("inverse_attempts", inverse_calls),
                                   ("inverse_completed", inverse_completed), ("inverse_box_feasible", inverse_box),
                                   ("inverse_rejected", inverse_calls - inverse_box)):
                require(counts.get(name, 0) == observed, "operation count " + name, entry["name"])
            require(accepted == record["updates_completed"] == entry["updates_completed"], "accepted update count")
            change_norm = np.linalg.norm(final - initial)
            preservation = np.linalg.norm((final - initial) @ protected) / change_norm if change_norm else 0.0
            negative = record["case"] in ("duplicate_conflict", "protected_collision")
            scientific = ((accepted == 0 and change_norm == 0 and record["status"] == "stalled" and rowspace_rejections > 0)
                          if negative else (accepted == settings["maximum_updates"] and change_norm > 0
                          and preservation <= settings["relative_protection_residual_tolerance"]))
            scientific_gates.append(bool(scientific and unchanged))
            require(scientific_gates[-1] == record["scientific_gate_passed"] == entry["scientific_gate_passed"], "independent scientific case gate")
            reports.append({"name": entry["name"], "accepted_updates": accepted, "candidates": candidates,
                            "inverse_attempts": inverse_calls, "minimum_actual_example_ce_drop": minimum_ce_drop,
                            "train_initial": record["initial_train"], "train_final": record["final_train"],
                            "heldout_initial": record["heldout_initial"], "heldout_final": record["heldout_final"],
                            "protection_relative_residual": float(preservation)})
        ledger = entry["closed_ledger"]
        require(all(v >= 0 for v in ledger["phase_seconds"].values()) and ledger["unclassified_seconds"] >= -1e-8, "disjoint case times")
        require(ledger == cost["case_ledgers"][entry["name"]], "closed ledger receipt")
    close(sum(entry["closed_ledger"]["elapsed_seconds"] for entry in summary["cases"]), cost["case_elapsed_sum_seconds"], "case time sum")
    require(cost["unclassified_global_seconds"] >= -1e-8, "disjoint global times")
    require(summary["scientific_gate_passed"] == all(scientific_gates), "independent overall scientific gate")
    result = {"schema": "hcsn.inverse-target.independent-raw-audit.v1", "integrity_passed": not failures,
              "scientific_gate_passed": all(scientific_gates), "checks": checks, "failures": failures,
              "max_absolute_errors": maxima, "totals": dict(totals), "cases": reports,
              "protocol_sha256": digest(protocol_path), "manifest_sha256": digest(manifest_path),
              "root_summary_sha256": digest(run / "summary.json"), "verifier_sha256": digest(Path(__file__)),
              "verifier_wall_seconds": time.perf_counter() - started, "scientific_execution_performed": False,
              "scope": "read-only saved-data replay; no algorithm imports, training, seed retries or protocol changes"}
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"integrity_passed": not failures, "scientific_gate_passed": all(scientific_gates),
                      "checks": checks, "failures": failures[:10], "output": str(output)}))
    return 0 if not failures else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("run", "protocol", "manifest", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    raise SystemExit(verify(args.run, args.protocol, args.manifest, args.output))
