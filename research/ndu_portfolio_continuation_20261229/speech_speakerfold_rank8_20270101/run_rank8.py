"""One train-speaker-fold rank-eight readout candidate; no gradient training."""
import argparse
import json
import os
from pathlib import Path
import sys
import traceback

from rank8_runtime import (
    ALLOWED_ENVIRONMENTS, BASIS_SHA256, INPUT_MANIFEST_SHA256, RESULT_SCHEMA,
    RELATIVE, Evidence, arm_scientific_alarm, frozen, identity)

NATURAL = "research/ndu_portfolio_continuation_20261229/natural_inputs"
ORIGINAL_READOUT = "research/ndu_portfolio_continuation_20261229/analytic_speech_readout_20270101"


def main():
    parser = argparse.ArgumentParser()
    for name in ("repo", "inputs", "manifest-sha256", "source-freeze",
                 "source-freeze-sha256", "output", "expected-python",
                 "expected-torch", "expected-numpy"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    arm_scientific_alarm()
    if args.manifest_sha256 != INPUT_MANIFEST_SHA256:
        raise ValueError("same original fourteen inputs required")
    expected = (args.expected_python, args.expected_torch, args.expected_numpy)
    if expected not in ALLOWED_ENVIRONMENTS:
        raise ValueError("one predeclared exact CPU environment tuple required")
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        if os.environ.get(key) != "1":
            raise RuntimeError("one-thread BLAS environment before imports")
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "-1":
        raise RuntimeError("CPU-only visibility before imports")
    repo = Path(args.repo).resolve()
    if Path(__file__).resolve() != repo / RELATIVE / "run_rank8.py":
        raise ValueError("executed entry must be the declared frozen source")
    source = frozen(repo, args.source_freeze, args.source_freeze_sha256)
    evidence = Evidence(args.output)
    predictors = None
    original_parameters = None
    before = None
    try:
        for name in ("content_ndu_gradient_v1", "global_ndu_training_round_v1"):
            sys.path.insert(0, str(repo/NATURAL/name))
        sys.path.insert(0, str(repo/ORIGINAL_READOUT))
        from readout_runtime import cpu_environment
        env = cpu_environment(*expected)
        import numpy as np
        import torch
        from model_data import module_types
        from training_data import load, unchanged
        from training_models import pair, value_identity
        from readout_math import losses, common_value, retained, choose
        from rank8_math import (
            RIDGES, fit_subspace, fit_head, predict_and_check,
            speaker_folds, choose_lambda, digest)
        for module_name, relative in (("rank8_math", RELATIVE),
                                      ("rank8_runtime", RELATIVE),
                                      ("readout_math", ORIGINAL_READOUT),
                                      ("readout_runtime", ORIGINAL_READOUT)):
            if Path(sys.modules[module_name].__file__).resolve() != repo/relative/(module_name+".py"):
                raise ValueError("scientific module path identity")

        evidence.phase = "input_identity"
        evidence.document("ENVIRONMENT.private.json", env, private=True)
        loaded = load(args.inputs, args.manifest_sha256)
        folds = speaker_folds(loaded["manifest"])
        predictors, metadata = pair(loaded, "original", module_types(repo))
        before = value_identity(predictors)
        if any(row["dtype"] != "torch.float64" or row["device"] != "cpu"
               for row in before.values()):
            raise ValueError("actual original model tensors must be FP64 CPU")
        speech = predictors["speech"].model
        if (tuple(speech.decoder[2].weight.shape) != (4096, 64)
                or tuple(speech.decoder[2].bias.shape) != (4096,)):
            raise ValueError("original final decoder shape")
        original_parameters = (
            speech.decoder[2].weight.detach().numpy().copy(),
            speech.decoder[2].bias.detach().numpy().copy())
        datasets = loaded["datasets"]
        cached, private_artifacts, hidden_extractions = {}, {}, {}
        cv_selection_identity = None
        selection_identity = None

        def save_array(name, array):
            path = evidence.root/"private"/name
            with path.open("xb") as stream:
                np.save(stream, array, allow_pickle=False)
                stream.flush(); os.fsync(stream.fileno())
            private_artifacts[name] = evidence.private_identity(name)

        def permit_split(split):
            if split == "validation" and cv_selection_identity is None:
                raise ValueError("validation cannot precede train-only lambda seal")
            if split == "test" and selection_identity is None:
                raise ValueError("test cannot precede final selection seal")

        def collect(kind, split, phase, capture=False):
            permit_split(split)
            model, data = predictors[kind].model, datasets[split][kind]
            predictions, hidden = [], []
            extraction_operations = []
            hook = None
            if capture:
                if kind != "speech":
                    raise ValueError("speech hidden hook only")
                def retain_hidden(module, inputs, output):
                    if (output.dtype != torch.float64 or output.device.type != "cpu"
                            or tuple(output.shape) != (8, 64)):
                        raise ValueError("actual bounded FP64 hidden hook")
                    hidden.append(output.detach().numpy().copy())
                hook = model.decoder[1].register_forward_hook(retain_hidden)
            try:
                with torch.no_grad():
                    for start in range(0, 64, 8):
                        token = evidence.begin("model", dict(
                            kind=kind, split=split, phase=phase, first_row=start, rows=8))
                        x = data["source"][start:start+8]
                        out = model(x) if kind == "image" else model(
                            x, data["lengths"][start:start+8])
                        tensor = out["reconstruction"]
                        if tensor.dtype != torch.float64 or tensor.device.type != "cpu":
                            raise ValueError("actual FP64 CPU output")
                        predictions.append(tensor.detach().numpy().copy())
                        evidence.end(token, {})
                        if capture:
                            extraction_operations.append(token)
            finally:
                if hook is not None:
                    hook.remove()
            result = np.concatenate(predictions)
            features = np.concatenate(hidden) if capture else None
            if (not np.isfinite(result).all()
                    or (features is not None and (
                        features.shape != (64, 64) or not np.isfinite(features).all()
                        or np.any(np.abs(features) > 1)))):
                raise ArithmeticError("finite bounded actual model/hidden output")
            if capture:
                hidden_extractions[split] = dict(
                    capture_count=len(hidden), model_batches_completed=len(extraction_operations),
                    model_rows=64, operation_tokens=extraction_operations,
                    model_dense_macs=64*925696, model_phase=phase)
            return result, features

        def summary(split, prediction, label):
            permit_split(split)
            data = datasets[split]["speech"]
            ls = losses(prediction, data["target"].numpy(), data["lengths"].numpy())
            token = evidence.begin("ndu", dict(
                atoms=128, bisections=80, split=split, label=label))
            u = common_value(cached[split]["image_losses"], ls)
            evidence.end(token, dict(root_absolute_residual=u["root_absolute_residual"]))
            if u["root_absolute_residual"] > 2e-12:
                raise ArithmeticError("original common-value root residual")
            return dict(speech_mean_mse=float(ls.mean()), per_example_mse=ls.tolist(),
                        common_ndu=u)

        def cache_original(split):
            image, _ = collect("image", split, "original")
            original, hidden = collect("speech", split, "original", capture=True)
            image_loss = ((image-datasets[split]["image"]["target"].numpy())**2).reshape(64, -1).mean(1)
            cached[split] = dict(original=original, hidden=hidden, image_losses=image_loss)
            cached[split]["original_summary"] = summary(split, original, "original")
            cached[split]["silence_summary"] = summary(
                split, np.zeros_like(original), "silence")
            save_array("HIDDEN."+split+".npy", hidden)
            metadata_name = "HIDDEN."+split+".META.private.json"
            records = loaded["manifest"]["speech"]["split_records"][split]["selected_records"]
            metadata_identity = evidence.document(metadata_name, dict(
                schema="hepta.speech-speakerfold-rank8-hidden-cache.v1",
                split=split, shape=list(hidden.shape), dtype=str(hidden.dtype),
                hidden_file="HIDDEN."+split+".npy",
                hidden_identity=private_artifacts["HIDDEN."+split+".npy"],
                input_manifest_sha256=args.manifest_sha256,
                scientific_source_freeze_sha256=args.source_freeze_sha256,
                original_checkpoint_identity=loaded["before"]["speech.pt"],
                original_parameter_identities={k:v for k,v in before.items() if k.startswith("speech.")},
                extraction=hidden_extractions[split],
                rows=[dict(local_row=i, source_row=r["source_row"],
                           valid_samples=r["valid_samples"],
                           canonical_original_record_sha256=r["canonical_original_record_sha256"],
                           pcm_prefix_sha256=r["pcm_prefix_sha256"])
                      for i,r in enumerate(records)]), private=True)
            private_artifacts[metadata_name] = metadata_identity

        evidence.phase = "original_training_features"
        cache_original("train")
        if value_identity(predictors) != before:
            raise ValueError("original training extraction mutated the model")
        train = datasets["train"]["speech"]
        train_target = train["target"].numpy()
        train_lengths = train["lengths"].numpy()
        train_hidden = cached["train"]["hidden"]
        immutable_train_identity = (digest(train_hidden), digest(train_target),
                                    digest(train_lengths))
        oof = {ridge: np.full((64, 4096), np.nan) for ridge in RIDGES}
        covered = {ridge: np.zeros(64, dtype=np.int64) for ridge in RIDGES}
        fold_records = []

        evidence.phase = "training_speaker_folds"
        for fold_index, (training, held) in enumerate(folds):
            ti, hi = np.asarray(training), np.asarray(held)
            state = fit_subspace(train_hidden[ti].copy(), training, evidence)
            fitted = []
            for ridge in RIDGES:
                head = fit_head(state, train_target[ti].copy(),
                                train_lengths[ti].copy(), ridge, evidence)
                prediction, parity = predict_and_check(
                    train_hidden[hi].copy(), head, evidence)
                oof[ridge][hi] = prediction
                covered[ridge][hi] += 1
                fitted.append(dict(ridge=ridge, head=head.record, parity=parity))
            fold_records.append(dict(
                fold=fold_index, training_rows=list(training), held_rows=list(held),
                training_speakers=3, held_speakers=1, subspace=state.record,
                fits=fitted))
        if immutable_train_identity != (digest(train_hidden), digest(train_target),
                                        digest(train_lengths)):
            raise ValueError("training cache changed during fold fitting")
        oof_rows = []
        for index, ridge in enumerate(RIDGES):
            if not np.all(covered[ridge] == 1) or not np.isfinite(oof[ridge]).all():
                raise ValueError("exactly one out-of-fold prediction per train row")
            row = dict(ridge=ridge, summary=summary("train", oof[ridge], "oof_"+str(index)))
            oof_rows.append(row)
            save_array("OOF."+str(index)+".npy", oof[ridge])
        chosen_ridge = choose_lambda(oof_rows)
        cv_selection = dict(
            schema="hepta.speech-speakerfold-rank8-cv-selection.v1",
            selected_ridge=chosen_ridge, rank=8, candidates=oof_rows, folds=fold_records,
            criterion="maximum training-speaker-OOF common NDU; tie by ascending lambda",
            validation_used=False, test_used=False,
            actual_speaker_membership_verified=True, speakers=4,
            encoder_pretrained_on_original_training_speakers=True,
            qualification_scope="head generalization conditional on the frozen pretrained encoder",
            label_values_fed_to_model=False,
            speaker_metadata_used_only_for_training_fold_assignment=True)
        cv_selection_identity = evidence.document("CV_SELECTION.json", cv_selection)
        evidence.event("cv_selection.committed", dict(
            ridge=chosen_ridge, identity=cv_selection_identity))

        evidence.phase = "one_full_training_refit"
        full_space = fit_subspace(train_hidden.copy(), tuple(range(64)), evidence)
        candidate_head = fit_head(full_space, train_target.copy(),
                                  train_lengths.copy(), chosen_ridge, evidence)
        full_predictions, full_parity = {}, {}
        full_predictions["train"], full_parity["train"] = predict_and_check(
            train_hidden, candidate_head, evidence)
        full_train = summary("train", full_predictions["train"], "rank8_refit")
        for name, value in (
                ("CANDIDATE.weight.npy", candidate_head.weight),
                ("CANDIDATE.bias.npy", candidate_head.bias),
                ("CANDIDATE.coefficients.npy", candidate_head.coefficients),
                ("CANDIDATE.mean.npy", full_space.mean),
                ("CANDIDATE.projection.npy", full_space.projection),
                ("CANDIDATE.scale.npy", full_space.scale)):
            save_array(name, value)

        evidence.phase = "development_validation_gate"
        cache_original("validation")
        full_predictions["validation"], full_parity["validation"] = predict_and_check(
            cached["validation"]["hidden"], candidate_head, evidence)
        full_validation = summary("validation", full_predictions["validation"], "rank8_refit")
        if value_identity(predictors) != before:
            raise ValueError("readout fitting or validation mutated original predictors")
        rows = []
        for name in ("original", "silence", "rank8"):
            row = dict(name=name)
            for split in ("train", "validation"):
                if name == "rank8":
                    row[split] = full_train if split == "train" else full_validation
                else:
                    row[split] = cached[split][name+"_summary"]
                ceiling = min(cached[split][k]["speech_mean_mse"]
                              for k in ("original_summary", "silence_summary"))
                row[split+"_ceiling"] = ceiling
                row[split+"_retained"] = bool(retained(row[split]["speech_mean_mse"], ceiling))
            rows.append(row)
        selected = choose(rows)
        selection = dict(
            schema="hepta.speech-speakerfold-rank8-selection.v1", selected=selected,
            candidates=rows, selected_ridge=chosen_ridge,
            cv_selection_identity=cv_selection_identity,
            lambda_selected_on_training_oof_only=True,
            validation_used_for_fixed_adoption_gate=True,
            validation_used_for_lambda_or_rank=False,
            test_used_for_selection=False, selected_before_any_test_forward=True,
            old_validation_and_test_previously_exposed=True, pristine_confirmation=False)
        selection_identity = evidence.document("SELECTION.json", selection)
        evidence.event("selection.committed", dict(selected=selected, identity=selection_identity))
        baselines = lambda: {split: {key: cached[split][key] for key in
                                   ("original_summary", "silence_summary")} for split in cached}
        common_result = dict(
            schema=RESULT_SCHEMA, source_freeze_sha256=args.source_freeze_sha256,
            basis_source_freeze_sha256=BASIS_SHA256,
            input_manifest_sha256=args.manifest_sha256, source_files=len(source["files"]),
            versions=dict(python=sys.version.split()[0], torch=str(torch.__version__),
                          numpy=np.__version__), selected=selected, selected_ridge=chosen_ridge,
            cv_selection_identity=cv_selection_identity, selection_identity=selection_identity,
            candidates=rows, full_fit=dict(subspace=full_space.record, head=candidate_head.record),
            before_parameter_identities=before, production_adoption_authorized=False,
            pristine_confirmation=False, validation_test_previously_exposed=True,
            speech_perceptual_or_semantic_quality_tested=False, backward_calls=0,
            separate_execution_from_previous_9915839=True,
            protocol_informed_by_previously_exposed_development_results=True)

        if selected is None:
            if value_identity(predictors) != before or not unchanged(loaded):
                raise ValueError("no-eligible result must preserve original model and inputs")
            frozen(repo, args.source_freeze, args.source_freeze_sha256)
            if (identity(evidence.root/"CV_SELECTION.json") != cv_selection_identity
                    or identity(evidence.root/"SELECTION.json") != selection_identity):
                raise ValueError("sealed selection changed")
            evidence.event("computation.finished", dict(status="no_eligible_candidate"))
            work = evidence.complete()
            evidence.document("RESULT.json", dict(
                **common_result, status="COMPLETED_NO_ELIGIBLE_CANDIDATE",
                test_scored=False, actual_candidate_accepted=False,
                candidate_rejected_and_rolled_back=False,
                speech_development_mse_below_silence=False,
                changed_parameter_names=[], final_in_memory_parameter_identities=before,
                baselines=baselines(), reduced_folded_parity=full_parity,
                private_artifacts=private_artifacts, work=work))
            print(json.dumps(dict(status="COMPLETED_NO_ELIGIBLE_CANDIDATE", selected=None)))
            return

        evidence.phase = "sealed_development_test_evaluation"
        cache_original("test")
        if selected == "rank8":
            full_predictions["test"], full_parity["test"] = predict_and_check(
                cached["test"]["hidden"], candidate_head, evidence)
            parameters = (candidate_head.weight, candidate_head.bias)
            expected_predictions = full_predictions
        elif selected == "silence":
            parameters = (np.zeros((4096, 64)), np.zeros(4096))
            expected_predictions = {s: np.zeros_like(cached[s]["original"]) for s in cached}
        else:
            parameters = original_parameters
            expected_predictions = {s: cached[s]["original"] for s in cached}
        with torch.no_grad():
            speech.decoder[2].weight.copy_(torch.from_numpy(np.array(parameters[0], copy=True)))
            speech.decoder[2].bias.copy_(torch.from_numpy(np.array(parameters[1], copy=True)))
        after = value_identity(predictors)
        changed = [name for name in before if before[name] != after[name]]
        if not set(changed) <= {"speech.decoder.2.weight", "speech.decoder.2.bias"}:
            raise ValueError("weight edit escaped the original last decoder")
        final, torch_parity = {}, {}
        evidence.phase = "actual_selected_weight_evaluation"
        for split in ("train", "validation", "test"):
            actual, _ = collect("speech", split, "selected_actual_weights")
            expected_prediction = expected_predictions[split]
            error = float(np.max(np.abs(actual-expected_prediction)))
            torch_parity[split] = error
            if not np.allclose(actual, expected_prediction, atol=2e-12, rtol=2e-10):
                raise ArithmeticError("actual Torch selected head differs from cached prediction")
            final[split] = summary(split, actual, "actual_selected")
            save_array("SELECTED."+split+".npy", actual)
        checkpoint = evidence.root/"private"/"SELECTED_PROVISIONAL.speech.pt"
        torch.save(speech.state_dict(), checkpoint)
        with checkpoint.open("rb") as stream:
            os.fsync(stream.fileno())
        private_artifacts[checkpoint.name] = evidence.private_identity(checkpoint.name)
        if value_identity(predictors) != after or not unchanged(loaded):
            raise ValueError("actual evaluation changed source model or input identity")
        gates = {s: bool(retained(final[s]["speech_mean_mse"], min(
                    cached[s][k]["speech_mean_mse"] for k in
                    ("original_summary", "silence_summary"))))
                 for s in ("train", "validation")}
        accepted = all(gates.values())
        if not accepted:
            with torch.no_grad():
                speech.decoder[2].weight.copy_(torch.from_numpy(original_parameters[0]))
                speech.decoder[2].bias.copy_(torch.from_numpy(original_parameters[1]))
            if value_identity(predictors) != before:
                raise ValueError("actual gate rejection failed exact rollback")
        frozen(repo, args.source_freeze, args.source_freeze_sha256)
        if (identity(evidence.root/"CV_SELECTION.json") != cv_selection_identity
                or identity(evidence.root/"SELECTION.json") != selection_identity):
            raise ValueError("selection changed after test exposure")
        quality = bool(accepted and selected == "rank8" and all(
            final[s]["speech_mean_mse"] < cached[s]["silence_summary"]["speech_mean_mse"]-2e-12
            for s in ("validation", "test")))
        status = "COMPLETED" if accepted else "COMPLETED_REJECTED_ACTUAL_GATE"
        evidence.event("computation.finished", dict(status=status, selected=selected, quality=quality))
        work = evidence.complete()
        evidence.document("RESULT.json", dict(
            **common_result, status=status, test_scored=True, baselines=baselines(), final=final,
            actual_admission_gates=gates, actual_candidate_accepted=accepted,
            candidate_rejected_and_rolled_back=not accepted,
            speech_development_mse_below_silence=quality,
            changed_parameter_names=changed, after_parameter_identities=after,
            final_in_memory_parameter_identities=value_identity(predictors),
            reduced_folded_parity=full_parity, selected_actual_torch_parity=torch_parity,
            private_artifacts=private_artifacts,
            retained_checkpoint_is_provisional_selected_candidate=True,
            validation_common_ndu_retained=bool(final["validation"]["common_ndu"]["value"] >=
                cached["validation"]["original_summary"]["common_ndu"]["value"]), work=work))
        print(json.dumps(dict(status=status, selected=selected, ridge=chosen_ridge,
                              quality=quality, work=work["counters"]), sort_keys=True))
    except BaseException as error:
        rollback = "not_applicable"
        if predictors is not None and original_parameters is not None and before is not None:
            try:
                import torch
                from training_models import value_identity
                with torch.no_grad():
                    predictors["speech"].model.decoder[2].weight.copy_(
                        torch.from_numpy(original_parameters[0]))
                    predictors["speech"].model.decoder[2].bias.copy_(
                        torch.from_numpy(original_parameters[1]))
                rollback = "exact_original" if value_identity(predictors) == before else "identity_mismatch"
            except BaseException:
                rollback = "rollback_failed"
        evidence.document("FAILURE.private.json", dict(
            status="FAILED", phase=evidence.phase, type=type(error).__name__,
            message=str(error)[:4096], traceback=traceback.format_exc()[-16384:],
            exception_rollback=rollback, work=evidence.snapshot(),
            automatic_scientific_retry=False), private=True)
        evidence.document("FAILURE.json", dict(
            schema=RESULT_SCHEMA, status="FAILED", phase=evidence.phase,
            type=type(error).__name__, exception_rollback=rollback,
            details_retained_privately=True, work=evidence.snapshot(),
            automatic_scientific_retry=False, production_adoption_authorized=False))
        raise


if __name__ == "__main__":
    main()
