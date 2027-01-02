"""Execute the frozen training-only integer kernel router with full cost receipts."""
import argparse
import itertools
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dense-retention-20261130"))
from run_public_digits import digest, native_child, native_eval, read_source, save

def run(args):
    started = time.perf_counter()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    for name in ("commands", "fits", "evaluations"):
        (root / name).mkdir()
    protocol_path = Path(__file__).with_name("PROTOCOL.json")
    protocol = json.loads(protocol_path.read_bytes())
    save(root / "PROTOCOL.json", protocol)
    values = read_source(args.source_gzip)
    order = {
        label: sorted((i for i, row in enumerate(values) if row[-1] == label),
                      key=lambda i: digest(f"hepta-digits-retention-v1|20261130|{i}".encode()))
        for label in range(10)
    }
    position = dict.fromkeys(range(10), 0)
    layout = [("parent", range(5), 25), ("training", range(10), 16),
              ("anchors", range(5), 12), ("development_new", range(5, 10), 12),
              ("development_old", range(5), 20)]
    indices, rows = {}, {}
    for name, labels, count in layout:
        indices[name] = []
        for label in labels:
            start = position[label]
            selected = order[label][start:start + count]
            if len(selected) != count:
                raise ValueError("split capacity")
            indices[name].extend(selected)
            position[label] += count
        rows[name] = [dict(index=i, label=values[i][-1], pixels=values[i][:64])
                      for i in indices[name]]
    joined = list(itertools.chain.from_iterable(indices.values()))
    if len(joined) != len(set(joined)):
        raise ValueError("split overlap")
    save(root / "SPLIT_INDICES.json", indices)
    save(root / "FROZEN_ROWS.json", rows)
    parent_data, child_data, router_data, evaluation_data, baseline_data = (
        root / name for name in ("parent-input.json", "child-input.json",
                                "router-training.json", "evaluation.json", "baseline-evaluation.json"))
    save(parent_data, dict(parent=rows["parent"], dev=rows["parent"]))
    save(child_data, dict(schema="hepta.digits-retention-fit.v1", anchor_weight=0.0,
                         training=rows["training"],
                         anchors=[{k: row[k] for k in ("index", "pixels")} for row in rows["anchors"]]))
    save(router_data, dict(schema="hepta.digits-router.training.v1", rows=rows["training"]))
    labels_training = root / "training-labels-permuted.json"
    shifted_training = root / "training-indices-shifted.json"
    save(labels_training, dict(schema="hepta.digits-router.training.v1",
        rows=[dict(row, label=(row["label"] + 3) % 10) for row in rows["training"]]))
    save(shifted_training, dict(schema="hepta.digits-router.training.v1",
        rows=[dict(row, index=row["index"] + 10000000) for row in rows["training"]]))
    evaluation_rows = rows["development_new"] + rows["development_old"]
    save(evaluation_data, dict(schema="hepta.digits-router.evaluation.v1", rows=evaluation_rows))
    save(baseline_data, dict(heldout=rows["development_new"], retention=rows["development_old"]))
    save(root / "INPUTS_FROZEN.json", dict(
        protocol_sha256=digest(protocol_path.read_bytes()),
        inputs={p.name: digest(p.read_bytes()) for p in root.iterdir() if p.is_file()},
        binaries={p.name: digest(p.read_bytes()) for p in (args.compare, args.retained, args.router)},
        final_loaded=False, final_scored=False))
    parent = root / "fits/parent/artifact.json"
    child = root / "fits/child/artifact.json"
    if native_child(root, "fit-parent", [args.compare, "parent", parent_data, "unused",
                                        "unused", parent.parent, "fit"]):
        raise RuntimeError("fresh parent fit failed")
    if native_child(root, "fit-child", [args.retained, child_data, parent, child.parent]):
        raise RuntimeError("fresh source child fit failed")
    pins = protocol["expected_artifacts"]
    if digest(parent.read_bytes()) != pins["parent_sha256"] or digest(child.read_bytes()) != pins["source_child_sha256"]:
        raise ValueError("fresh parent/source child differs from frozen native identity")
    def verify_cost(cost, distance_terms, integer_divisions, forward_calls):
        for key, expected_value in (("distance_terms", distance_terms),
                                    ("integer_divisions", integer_divisions),
                                    ("forward_calls", forward_calls)):
            if type(cost.get(key)) is not int or cost[key] != expected_value:
                raise ValueError("native encoder operation count: " + key)
        if type(cost.get("elapsed_nanos")) is not int or cost["elapsed_nanos"] < 0:
            raise ValueError("native encoder elapsed time")
    encoders, preparations = {}, {}
    for name, data in (("encoder", router_data), ("encoder-label-control", labels_training),
                       ("encoder-index-control", shifted_training)):
        directory = root / name
        if native_child(root, "prepare-" + name, [args.router, "prepare", data, directory]):
            raise RuntimeError("native encoder preparation failed")
        result = json.loads((directory / "RESULT.json").read_bytes())
        artifact = directory / "encoder.json"
        encoder_hash = digest(artifact.read_bytes())
        if (result["schema"] != "hepta.digits-kernel-router.prepare.v1"
            or result["encoder_sha256"] != encoder_hash or result["encoder_digest"] != encoder_hash
            or result["center_word_bytes"] != 32768):
            raise ValueError("prepared encoder identity")
        verify_cost(result["encoder_preparation"], 645120, 0, 0)
        verify_cost(result["encoder_cold_decode"], 129024, 0, 0)
        encoders[name], preparations[name] = artifact, result
    encoder = encoders["encoder"]
    encoder_sha = digest(encoder.read_bytes())
    if encoder.read_bytes() != encoders["encoder-label-control"].read_bytes():
        raise ValueError("training labels influenced encoder")
    if encoder.read_bytes() == encoders["encoder-index-control"].read_bytes():
        raise ValueError("encoder failed to bind source row identity")
    noncanonical_encoder = root / "encoder-noncanonical.json"
    noncanonical_encoder.write_bytes(encoder.read_bytes() + b" ")
    def verify_encoder_identity(result):
        if (result["encoder_sha256"] != encoder_sha or result["encoder_digest"] != encoder_sha
            or result["center_word_bytes"] != 32768):
            raise ValueError("prediction/fit encoder identity")
    baseline = {}
    for name, artifact in (("parent", parent), ("child", child)):
        result = native_eval(root, args.compare, name + "-baseline", artifact, baseline_data)
        if result.get("refused"):
            raise RuntimeError("native baseline refused")
        baseline[name] = {p["index"]: p for group in ("heldout", "retention")
                          for p in result[group]["predictions"]}
    expected = {row["index"]: row for row in evaluation_rows}
    def validate(result, variant, mode, router_sha, threshold):
        verify_encoder_identity(result)
        verify_cost(result["encoder_cold_decode"], 129024, 0, 0)
        verify_cost(result["router_encoder"], 655360, 10240, 160)
        if (result["schema"] != "hepta.digits-kernel-router.predictions.v1"
            or result["authority"] != "DENY_ALL"
            or result["input_sha256"] != digest(evaluation_data.read_bytes())
            or result["parent_sha256"] != pins["parent_sha256"]
            or result["child_sha256"] != pins["source_child_sha256"]
            or result["router_sha256"] != router_sha
            or result["variant"] != variant or result["intervention"] != mode
            or result["threshold_q24"] != threshold):
            raise ValueError("prediction artifact/protocol identity")
        predictions = result["predictions"]
        if len(predictions) != 160 or {p["index"] for p in predictions} != set(expected):
            raise ValueError("prediction row coverage")
        for p in predictions:
            if p["actual"] != expected[p["index"]]["label"] or p["parent"] != baseline["parent"][p["index"]]["predicted"]:
                raise ValueError("prediction labels or original native parent differ")
            if variant == "full" and p["child"] != baseline["child"][p["index"]]["predicted"]:
                raise ValueError("full child differs from original native evaluation")
            if variant == "new_only" and not 5 <= p["child"] < 10:
                raise ValueError("child mask domain")
            if mode == "cut_child" and p["predicted"] != p["parent"]:
                raise ValueError("cut child failed")
            if mode == "cut_parent" and p["predicted"] != p["child"]:
                raise ValueError("cut parent failed")
        return predictions
    def score(predictions):
        old = [p for p in predictions if p["actual"] < 5]
        new = [p for p in predictions if p["actual"] >= 5]
        regressions = sum(p["parent"] == p["actual"] and p["predicted"] != p["actual"] for p in old)
        correct = sum(p["predicted"] == p["actual"] for p in new)
        return dict(old_rows=len(old), new_rows=len(new),
                    old_correct=sum(p["predicted"] == p["actual"] for p in old),
                    new_correct=correct, old_regressions=regressions,
                    eligible=regressions == 0 and correct >= 48)
    attempts, fits = [], []
    for ridge in protocol["training"]["ridge"]:
        fit_name = "ridge-" + str(ridge).replace(".", "p")
        fit_dir = root / "fits" / fit_name
        code = native_child(root, fit_name, [args.router, "fit", router_data, encoder, fit_dir, ridge])
        fits.append(dict(name=fit_name, ridge=ridge, exit_code=code))
        if code:
            save(root / (fit_name + "-FIT.json"), fits[-1])
            raise RuntimeError("native router fit failed")
        fit_result = json.loads((fit_dir / "RESULT.json").read_bytes())
        if fit_result["schema"] != "hepta.digits-kernel-router.fit.v1":
            raise ValueError("native kernel fit schema")
        verify_encoder_identity(fit_result)
        verify_cost(fit_result["encoder_preparation"], 645120, 0, 0)
        verify_cost(fit_result["encoder_cold_decode"], 129024, 0, 0)
        verify_cost(fit_result["router_encoder"], 655360, 10240, 160)
        fits[-1].update(native_result_sha256=digest((fit_dir / "RESULT.json").read_bytes()),
            encoder_preparation=fit_result["encoder_preparation"],
            encoder_cold_decode=fit_result["encoder_cold_decode"],
            router_encoder=fit_result["router_encoder"])
        save(root / (fit_name + "-FIT.json"), fits[-1])
        artifact = fit_dir / "artifact.json"
        router_sha = digest(artifact.read_bytes())
        for threshold, variant in itertools.product(protocol["candidates"]["threshold_q24"],
                                                     protocol["candidates"]["child_variant"]):
            name = fit_name + "-t" + str(threshold) + "-" + variant
            attempt = dict(name=name, ridge=ridge, threshold_q24=threshold, variant=variant,
                           router_artifact_sha256=router_sha, encoder_sha256=encoder_sha, modes={})
            for mode in ("intact", "cut_parent", "cut_child", "mismatch"):
                command_name = name + "-" + mode
                out = root / "evaluations" / command_name
                code = native_child(root, command_name, [args.router, "predict", evaluation_data,
                    parent, child, artifact, encoder, variant, threshold, mode, out])
                if code:
                    save(root / (name + "-EXECUTION_FAILURE.json"),
                         dict(attempt=attempt, mode=mode, exit_code=code))
                    raise RuntimeError("native circuit execution failed")
                result = json.loads((out / "RESULT.json").read_bytes())
                predictions = validate(result, variant, mode, router_sha, threshold)
                attempt["modes"][mode] = dict(score=score(predictions),
                    result_path=str((out / "RESULT.json").relative_to(root)),
                    result_sha256=digest((out / "RESULT.json").read_bytes()),
                    native_inner_nanos=result["total_before_result_write_nanos"],
                    encoder_cold_decode=result["encoder_cold_decode"],
                    router_encoder=result["router_encoder"])
            attempt["eligible"] = attempt["modes"]["intact"]["score"]["eligible"]
            attempts.append(attempt)
            save(root / (name + "-ATTEMPT.json"), attempt)
    if len(attempts) != protocol["candidates"]["count"]:
        raise ValueError("candidate coverage")
    # Keep labels from influencing route computation: perturb only report labels
    # for one prespecified candidate and compare every actual route/prediction.
    control_name = "labels-permuted"
    control_data = root / (control_name + ".json")
    control_rows = [dict(row, label=(row["label"] + 3) % 10) for row in evaluation_rows]
    save(control_data, dict(schema="hepta.digits-router.evaluation.v1", rows=control_rows))
    first = next(a for a in attempts if a["ridge"] == .01 and a["threshold_q24"] == 0 and a["variant"] == "full")
    control_out = root / "evaluations" / control_name
    first_router = root / "fits/ridge-0p01/artifact.json"
    code = native_child(root, control_name, [args.router, "predict", control_data, parent, child,
                        first_router, encoder, "full", 0, "intact", control_out])
    if code:
        raise RuntimeError("label isolation control refused")
    original = json.loads((root / first["modes"]["intact"]["result_path"]).read_bytes())["predictions"]
    changed = json.loads((control_out / "RESULT.json").read_bytes())["predictions"]
    keys = ("index", "child_selected", "parent", "child", "predicted", "route_margin_q24")
    if [{k: p[k] for k in keys} for p in original] != [{k: p[k] for k in keys} for p in changed]:
        raise ValueError("evaluation labels influenced prediction")
    refusals = []
    for name, replacement, reason in (
        ("encoder-identity-substitution", encoders["encoder-index-control"],
         "kernel router encoder identity"),
        ("encoder-noncanonical", noncanonical_encoder, "kernel canonical profile")):
        output = root / "evaluations" / name
        code = native_child(root, name, [args.router, "predict", evaluation_data, parent, child,
                            first_router, replacement, "full", 0, "intact", output])
        stderr = (root / "commands" / (name + ".stderr")).read_text()
        if code != 1 or reason not in stderr or (output / "RESULT.json").exists():
            raise ValueError("expected specific native encoder refusal: " + name)
        refusals.append(dict(name=name, exit_code=code, reason=reason,
            replacement_sha256=digest(replacement.read_bytes()), result_published=False))
    eligible = [a for a in attempts if a["eligible"]]
    selected = min(eligible, key=lambda a: (-a["modes"]["intact"]["score"]["new_correct"], a["name"])) if eligible else None
    selection = dict(selected=selected["name"] if selected else None,
        eligible_names=[a["name"] for a in eligible],
        attempts_sha256={a["name"]: digest((root / (a["name"] + "-ATTEMPT.json")).read_bytes()) for a in attempts},
        final_loaded=False, final_scored=False, reselected_after_final=False)
    save(root / "SELECTION.json", selection)
    if selected:
        save(root / "CIRCUIT.json", dict(schema="hepta.digits-kernel-router.circuit.v1",
            parent_sha256=pins["parent_sha256"], child_sha256=pins["source_child_sha256"],
            router_sha256=selected["router_artifact_sha256"], encoder_sha256=encoder_sha,
            threshold_q24=selected["threshold_q24"], child_variant=selected["variant"],
            authored_topology=True, native_family="three CellHeadV1 artifacts with typed Q24 routing",
            authority="DENY_ALL", selection_sha256=digest((root / "SELECTION.json").read_bytes())))
    result = dict(schema="hepta.digits-kernel-router.result.v1", execution_complete=True,
        fits=fits, attempts=attempts, selection=selection,
        development_gate_passed=selected is not None,
        final=dict(scored=False, reason="separate final-only source/selection freeze required"),
        label_isolation_control_passed=True, training_label_isolation_control_passed=True,
        encoder_sha256=encoder_sha, encoder_preparations=preparations,
        encoder_refusals=refusals, parent_and_child_refitted=True,
        all_failed_candidates_retained=True, adoption=False, reward=False,
        complete_wall_seconds=time.perf_counter()-started)
    save(root / "RESULT.json", result)
    print(json.dumps(dict(selection=selection, development_gate_passed=selected is not None,
        grid=[dict(name=a["name"], **a["modes"]["intact"]["score"]) for a in attempts],
        final=result["final"]), indent=2), flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("compare", "retained", "router", "source-gzip", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
