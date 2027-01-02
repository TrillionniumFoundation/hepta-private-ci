"""One frozen, train-fitted last-decoder edit with explicit development selection."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
from readout_runtime import Evidence, frozen, identity, cpu_environment

NATURAL = "research/ndu_portfolio_continuation_20261229/natural_inputs"


def main():
    parser = argparse.ArgumentParser()
    for name in ("repo", "inputs", "manifest-sha256", "source-freeze",
                 "source-freeze-sha256", "output", "expected-python", "expected-torch", "expected-numpy"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        if os.environ.get(key) != "1":
            raise RuntimeError("one-thread BLAS environment required before scientific imports")
    repo = Path(args.repo).resolve()
    source = frozen(repo, args.source_freeze, args.source_freeze_sha256)
    evidence = Evidence(args.output)
    try:
        for name in ("content_ndu_gradient_v1", "global_ndu_training_round_v1"):
            sys.path.insert(0, str(repo/NATURAL/name))
        env = cpu_environment(args.expected_python, args.expected_torch, args.expected_numpy)
        import numpy as np
        import torch
        from model_data import module_types
        from training_data import load, unchanged
        from training_models import pair, value_identity
        from readout_math import (RIDGES, losses, gain_fit, fit_heads, predict,
                                  common_value, retained, choose)
        # The detailed invocation/environment remain private; only versions are public here.
        environment_path = evidence.root/"private"/"ENVIRONMENT.json"
        environment_path.write_text(json.dumps(env, sort_keys=True, indent=2)+"\n")
        loaded = load(args.inputs, args.manifest_sha256)
        predictors, metadata = pair(loaded, "original", module_types(repo))
        before = value_identity(predictors)
        speech = predictors["speech"].model
        datasets = loaded["datasets"]
        cached = {}

        def collect(kind, split, phase, capture=False):
            model = predictors[kind].model
            data = datasets[split][kind]
            predictions, hidden = [], []
            hook = None
            if capture:
                hook = model.decoder[1].register_forward_hook(
                    lambda module, inputs, output: hidden.append(output.detach().cpu().numpy().copy()))
            try:
                with torch.no_grad():
                    for start in range(0, 64, 8):
                        detail = dict(kind=kind, split=split, phase=phase, first_row=start,
                            rows=8, macs_per_row=312832 if kind == "image" else 925696)
                        evidence.event("model.begin", detail)
                        x = data["source"][start:start+8]
                        out = model(x) if kind == "image" else model(x, data["lengths"][start:start+8])
                        predictions.append(out["reconstruction"].detach().cpu().numpy().copy())
                        evidence.event("model.end", detail)
            finally:
                if hook is not None:
                    hook.remove()
            result = np.concatenate(predictions)
            if not np.isfinite(result).all():
                raise ArithmeticError("nonfinite actual model output")
            return result, np.concatenate(hidden) if capture else None

        def summary(split, prediction):
            data = datasets[split]["speech"]
            ls = losses(prediction, data["target"].numpy(), data["lengths"].numpy())
            return dict(speech_mean_mse=float(ls.mean()), per_example_mse=ls.tolist(),
                common_ndu=common_value(cached[split]["image_losses"], ls))

        def cache_original(split):
            image, _ = collect("image", split, "original")
            original, hidden = collect("speech", split, "original", capture=True)
            image_loss = ((image-datasets[split]["image"]["target"].numpy())**2).reshape(64, -1).mean(1)
            cached[split] = dict(original=original, hidden=hidden, image_losses=image_loss)
            cached[split]["original_summary"] = summary(split, original)
            cached[split]["silence_summary"] = summary(split, np.zeros_like(original))

        # Test bytes are integrity-loaded by the original loader; no test forward/scoring yet.
        for split in ("train", "validation"):
            cache_original(split)
        if value_identity(predictors) != before:
            raise ValueError("feature extraction mutated the model")
        train = datasets["train"]["speech"]
        fitted_gain = gain_fit(cached["train"]["original"], train["target"].numpy(),
                              train["lengths"].numpy())
        heads, fit = fit_heads(cached["train"]["hidden"], train["target"].numpy(),
                              train["lengths"].numpy(), work=evidence.event)
        parameters = {"original": (speech.decoder[2].weight.detach().numpy().copy(),
                                   speech.decoder[2].bias.detach().numpy().copy()),
                      "silence": (np.zeros((4096, 64)), np.zeros(4096))}
        parameters.update({"ridge_"+str(ridge): head for ridge, head in zip(RIDGES, heads)})
        rows, candidate_predictions = [], {}
        for name, params in parameters.items():
            row = dict(name=name)
            candidate_predictions[name] = {}
            for split in ("train", "validation"):
                if name == "original":
                    prediction = cached[split]["original"]
                elif name == "silence":
                    prediction = np.zeros_like(cached[split]["original"])
                else:
                    evidence.event("head.begin", dict(candidate=name, split=split, rows=64))
                    prediction = predict(cached[split]["hidden"], params)
                candidate_predictions[name][split] = prediction
                row[split] = summary(split, prediction)
                ceiling = min(cached[split][x]["speech_mean_mse"]
                              for x in ("original_summary", "silence_summary"))
                row[split+"_ceiling"] = ceiling
                row[split+"_retained"] = retained(row[split]["speech_mean_mse"], ceiling)
            rows.append(row)
        selected = choose(rows)
        selection = dict(schema="hepta.analytic-speech-readout-selection.v1", selected=selected,
            validation_used_for_selection=True, test_used_for_selection=False,
            candidates=rows, selected_before_any_test_forward=True)
        selection_identity = evidence.document("SELECTION.json", selection)
        evidence.event("selection.committed", dict(selected=selected, identity=selection_identity))
        if selected is None:
            if value_identity(predictors) != before or not unchanged(loaded):
                raise ValueError("rejection must preserve the original model and inputs")
            frozen(repo, args.source_freeze, args.source_freeze_sha256)
            evidence.document("RESULT.json", dict(schema="hepta.analytic-speech-readout.v1",
                status="COMPLETED_NO_ELIGIBLE_CANDIDATE", selected=None, candidates=rows,
                source_freeze_sha256=args.source_freeze_sha256,
                input_manifest_sha256=args.manifest_sha256, selection_identity=selection_identity,
                fit=fit, train_gain_diagnostic=fitted_gain, test_scored=False,
                changed_parameter_names=[], production_adoption_authorized=False,
                work=dict(evidence.counts), elapsed_seconds=time.monotonic()-evidence.start))
            print(json.dumps(dict(status="COMPLETED_NO_ELIGIBLE_CANDIDATE", selected=None)))
            return
        # All candidates and selection are fixed; now expose original and selected test values.
        cache_original("test")
        if selected.startswith("ridge_"):
            evidence.event("head.begin", dict(candidate=selected, split="test", rows=64))
            expected_test = predict(cached["test"]["hidden"], parameters[selected])
        elif selected == "silence":
            expected_test = np.zeros_like(cached["test"]["original"])
        else:
            expected_test = cached["test"]["original"]
        candidate_predictions[selected]["test"] = expected_test
        # Apply exactly two weight tensors to the actual original decoder, without BP.
        weight, bias = parameters[selected]
        with torch.no_grad():
            speech.decoder[2].weight.copy_(torch.from_numpy(weight))
            speech.decoder[2].bias.copy_(torch.from_numpy(bias))
        after = value_identity(predictors)
        changed = [name for name in before if before[name] != after[name]]
        if not set(changed) <= {"speech.decoder.2.weight", "speech.decoder.2.bias"}:
            raise ValueError("edit escaped the last decoder")
        final, parity = {}, {}
        for split in ("train", "validation", "test"):
            actual, _ = collect("speech", split, "selected_actual_weights")
            expected = candidate_predictions[selected][split]
            error = float(np.max(np.abs(actual-expected)))
            parity[split] = error
            if not np.allclose(actual, expected, atol=2e-12, rtol=2e-10):
                raise ArithmeticError("folded head differs from actual model forward")
            final[split] = summary(split, actual)
            torch.save(dict(reconstruction=torch.from_numpy(actual),
                lengths=datasets[split]["speech"]["lengths"],
                source_manifest_sha256=args.manifest_sha256, selected=selected),
                evidence.root/"private"/("SELECTED."+split+".pt"))
        checkpoint = evidence.root/"private"/"SELECTED.speech.pt"
        torch.save(speech.state_dict(), checkpoint)
        if value_identity(predictors) != after or not unchanged(loaded):
            raise ValueError("end-of-run model/input identity")
        actual_gates = {split: retained(final[split]["speech_mean_mse"], min(
            cached[split][x]["speech_mean_mse"] for x in ("original_summary", "silence_summary")))
            for split in ("train", "validation")}
        actual_accepted = all(actual_gates.values())
        if not actual_accepted:
            original_weight, original_bias = parameters["original"]
            with torch.no_grad():
                speech.decoder[2].weight.copy_(torch.from_numpy(original_weight))
                speech.decoder[2].bias.copy_(torch.from_numpy(original_bias))
            if value_identity(predictors) != before:
                raise ValueError("actual gate rejection failed exact rollback")
        frozen(repo, args.source_freeze, args.source_freeze_sha256)
        if identity(evidence.root/"SELECTION.json") != selection_identity:
            raise ValueError("selection changed after test exposure")
        gain_diagnostic = dict(train_fit=fitted_gain, eligible_for_weight_adoption=False)
        for split in ("train", "validation", "test"):
            gain_diagnostic[split] = summary(split, fitted_gain["gain"]*cached[split]["original"])
        baselines = {split: {key: cached[split][key] for key in
                     ("original_summary", "silence_summary")} for split in cached}
        quality = actual_accepted and all(final[s]["speech_mean_mse"] < baselines[s]["silence_summary"]["speech_mean_mse"]-2e-12
                      for s in ("validation", "test")) and selected != "silence"
        result = dict(schema="hepta.analytic-speech-readout.v1",
            status="COMPLETED" if actual_accepted else "COMPLETED_REJECTED_ACTUAL_GATE",
            source_freeze_sha256=args.source_freeze_sha256, input_manifest_sha256=args.manifest_sha256,
            versions=dict(python=sys.version.split()[0], torch=str(torch.__version__), numpy=np.__version__),
            selected=selected, selection_identity=selection_identity, candidates=rows,
            fit=fit, gain_diagnostic=gain_diagnostic, baselines=baselines, final=final,
            folded_head_forward_max_errors=parity, changed_parameter_names=changed,
            before_parameter_identities=before, after_parameter_identities=after,
            final_in_memory_parameter_identities=value_identity(predictors),
            actual_admission_gates=actual_gates, actual_candidate_accepted=actual_accepted,
            candidate_rejected_and_rolled_back=not actual_accepted,
            private_checkpoint=identity(checkpoint), private_checkpoint_is_candidate=True, backward_calls=0,
            speech_development_mse_below_silence=bool(quality),
            speech_perceptual_or_semantic_quality_tested=False,
            pristine_confirmation=False, production_adoption_authorized=False,
            selection_feasible_set_changed_from_prior_training=True,
            validation_common_ndu_retained=final["validation"]["common_ndu"]["value"] >=
                baselines["validation"]["original_summary"]["common_ndu"]["value"],
            source_files=len(source["files"]), work=dict(evidence.counts),
            elapsed_seconds=time.monotonic()-evidence.start,
            cost_scope="Forward dense products and explicitly counted ridge products; excludes solve/SVD, bias, elementwise, I/O and overhead from MAC totals; wall time includes the whole science run.")
        evidence.document("RESULT.json", result)
        evidence.event("run.completed", dict(selected=selected, quality=bool(quality)))
        print(json.dumps(dict(status=result["status"], selected=selected,
            quality=bool(quality), work=result["work"]), sort_keys=True))
    except BaseException as error:
        evidence.document("FAILURE.json", dict(status="FAILED", type=type(error).__name__,
            message=str(error)[:2048], traceback=traceback.format_exc()[-8192:],
            work=evidence.counts, elapsed_seconds=time.monotonic()-evidence.start,
            failed_work_not_assumed_zero=True, automatic_scientific_retry=False))
        raise


if __name__ == "__main__":
    main()
