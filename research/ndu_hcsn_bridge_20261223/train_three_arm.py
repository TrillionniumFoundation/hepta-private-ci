"""Development experiment: direct MLP, fixed phase body, and trained phase body."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import time
import zipfile

import numpy as np

from bridge import (TRAINABLE_BODY, WEIGHT_SHAPES, PhaseBridge, encode,
                    joint_terminal, select_weights, sigmoid, softmax)
from source_loader import load_reference

ARMS = ("plain_mlp", "phase_fixed", "phase_trainable")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def plain_forward(weights, x):
    first, hidden = encode(weights, np.asarray(x, np.float64))
    p = softmax(hidden @ weights["text_head.weight"].T+weights["text_head.bias"])
    image = sigmoid(hidden @ weights["image_head.weight"].T+weights["image_head.bias"])
    if not np.isfinite(p).all() or not np.isfinite(image).all():
        raise ArithmeticError("Nonfinite plain MLP output")
    work = dict(cell_rhs_evaluations=0, scalar_channel_evaluations=0,
                rk4_cell_substeps=0, registered_dense_forward_macs=len(x)*5792,
                phase_forward_calls=0)
    return first, hidden, p, image, work


def plain_loss_and_grad(weights, x, target, label):
    first, hidden, p, image, work = plain_forward(weights, x)
    loss, gl, gi, metrics = joint_terminal(p, image, target, label)
    grad = {"text_head.weight": gl.T @ hidden, "text_head.bias": gl.sum(0),
            "image_head.weight": gi.T @ hidden, "image_head.bias": gi.sum(0)}
    hidden_bar = gl @ weights["text_head.weight"]+gi @ weights["image_head.weight"]
    second_bar = hidden_bar*(1-hidden**2)
    grad["encoder.2.weight"], grad["encoder.2.bias"] = second_bar.T @ first, second_bar.sum(0)
    first_bar = (second_bar @ weights["encoder.2.weight"])*(1-first**2)
    grad["encoder.0.weight"], grad["encoder.0.bias"] = first_bar.T @ x, first_bar.sum(0)
    if not all(np.isfinite(value).all() for value in grad.values()):
        raise ArithmeticError("Nonfinite plain MLP gradient")
    metrics.update(forward_work=work,
                   adjoint_work=dict(cell_jacobian_transposes=0, affine_pullbacks=0))
    return loss, grad, {}, first_bar @ weights["encoder.0.weight"], metrics


def qualify_plain(bridge, weights, body, data):
    x, y, label = data["x"][:2], data["target"][:2], data["label"][:2]
    _, grad, _, _, _ = plain_loss_and_grad(weights, x, y, label)
    zero = bridge.forward(weights, body, x, steps=0)
    _, h, p, image, _ = plain_forward(weights, x)
    maximum = max(float(np.max(np.abs(a-b))) for a, b in
                  ((h, zero.latent), (p, zero.probabilities), (image, zero.image)))
    rng, records, step = np.random.Generator(np.random.PCG64(2026122309)), [], 2e-5
    for name in WEIGHT_SHAPES:
        direction = rng.standard_normal(weights[name].shape)
        direction /= np.linalg.norm(direction)
        values = []
        for sign in (1, -1):
            perturbed = dict(weights)
            perturbed[name] = weights[name]+sign*step*direction
            _, _, pp, ii, _ = plain_forward(perturbed, x)
            values.append(joint_terminal(pp, ii, y, label)[0])
        central, analytic = (values[0]-values[1])/(2*step), float(np.sum(grad[name]*direction))
        error = abs(central-analytic)/max(1, abs(central), abs(analytic))
        records.append(dict(name=name, central=central, analytic=analytic, scaled_error=error))
    passed = maximum <= 2e-13 and max(row["scaled_error"] for row in records) <= 2e-7
    return dict(passed=passed, zero_step_max_absolute=maximum, directions=records,
                direct_vectorized_no_phase_trace=True, training_rows=2,
                qualification_only=True)


def add_work(total, values):
    for key, value in values.items():
        total[key] = total.get(key, 0)+int(value)


def deadline(start, cap):
    if time.perf_counter()-start >= cap:
        raise TimeoutError("Frozen workload wall cap reached; incomplete results are not accepted")


def evaluate(bridge, arm, weights, body, data, config, start, cap):
    arrays = {key: [] for key in ("probabilities", "image", "quality", "mse", "correct_probability")}
    work, calls, forward_wall = {}, 0, 0.0
    extent = dict(endpoint_x_min=None, endpoint_x_max=None, endpoint_extension_count=0,
                  endpoint_x_count=0, stage_x_min=None, stage_x_max=None,
                  stage_extension_count=0, stage_x_count=0)
    began = time.perf_counter()
    for offset in range(0, len(data["x"]), config["evaluation_batch_size"]):
        deadline(start, cap)
        sl = slice(offset, offset+config["evaluation_batch_size"])
        model_start = time.perf_counter()
        if arm == "plain_mlp":
            _, _, p, image, one_work = plain_forward(weights, data["x"][sl])
            forward_wall += time.perf_counter()-model_start
        else:
            batch = bridge.forward(weights, body, data["x"][sl], steps=config["phase_steps"])
            forward_wall += time.perf_counter()-model_start
            p, image, one_work = batch.probabilities, batch.image, batch.work
            for trace in batch.traces:
                endpoints = np.concatenate([a[..., 0].ravel() for a in trace.states])
                stages = np.concatenate([s.stage_states[..., 0].ravel()
                                         for row in trace.steps for s in row])
                for prefix, values in (("endpoint", endpoints), ("stage", stages)):
                    low, high = prefix+"_x_min", prefix+"_x_max"
                    extent[low] = float(values.min()) if extent[low] is None else min(extent[low], float(values.min()))
                    extent[high] = float(values.max()) if extent[high] is None else max(extent[high], float(values.max()))
                    extent[prefix+"_extension_count"] += int(np.count_nonzero((values <= -.5) | (values >= 1.75)))
                    extent[prefix+"_x_count"] += int(values.size)
        add_work(work, one_work)
        target, label = data["target"][sl], data["label"][sl]
        pixel_weight = 1+3*target
        mse = np.sum(pixel_weight*(image-target)**2, axis=1)/pixel_weight.sum(axis=1)
        correct = p[np.arange(len(p)), label]
        values = (p, image, correct*(1-mse), mse, correct)
        for key, value in zip(arrays, values):
            arrays[key].append(np.asarray(value))
        calls += 1
    arrays = {key: np.concatenate(value) for key, value in arrays.items()}
    metrics = dict(rows=len(data["x"]), expected_joint_quality=float(arrays["quality"].mean()),
        expected_accuracy=float(arrays["correct_probability"].mean()),
        weighted_pixel_mse=float(arrays["mse"].mean()),
        argmax_accuracy=float(np.mean(arrays["probabilities"].argmax(1) == data["label"])),
        wall_seconds=time.perf_counter()-began, work=work, batched_forward_calls=calls,
        model_forward_wall_seconds=forward_wall,
        model_forward_seconds_per_row=forward_wall/len(data["x"]),
        phase_state_extent=extent if arm != "plain_mlp" else None)
    return metrics, arrays


def adam_update(parameters, gradients, first, second, update, config):
    norm = float(np.sqrt(sum(np.sum(g*g) for g in gradients.values())))
    factor = min(1, config["gradient_clip_l2"]/max(norm, 1e-300))
    beta1, beta2 = config["beta1"], config["beta2"]
    result = {}
    for name, value in parameters.items():
        g = gradients[name]*factor
        first[name] = beta1*first[name]+(1-beta1)*g
        second[name] = beta2*second[name]+(1-beta2)*g*g
        m, v = first[name]/(1-beta1**update), second[name]/(1-beta2**update)
        result[name] = value-config["learning_rate"]*m/(np.sqrt(v)+config["epsilon"])
        if not np.isfinite(result[name]).all():
            raise ArithmeticError("Nonfinite Adam parameter")
    return result, norm, factor


def train_arm(bridge, arm, seed, original, data, config, output, start, cap):
    weights = {key: np.array(value, copy=True) for key, value in select_weights(original).items()}
    initial_weights = {key: value.copy() for key, value in weights.items()}
    body = {key: value.copy() for key, value in bridge.initial_body(seed).items()}
    initial_body = {key: value.copy() for key, value in body.items()}
    parameters = dict(weights)
    if arm == "phase_trainable":
        parameters.update({"body/"+key: body[key] for key in TRAINABLE_BODY})
    first = {key: np.zeros_like(value) for key, value in parameters.items()}
    second = {key: np.zeros_like(value) for key, value in parameters.items()}
    ledger, checkpoints, best, update = {}, [], None, 0
    directory = output/"models"/f"seed_{seed}"/arm
    directory.mkdir(parents=True)
    for epoch in range(config["epochs"]+1):
        epoch_info = dict(epoch=epoch, optimizer_updates=0, training_rows=0,
                          body_projection_coordinates=0, gradient_norm_max=0.0,
                          clipped_updates=0, training_wall_seconds=0.0)
        if epoch:
            began = time.perf_counter()
            rng = np.random.Generator(np.random.PCG64(config["shuffle_seed_offset"]+seed+100003*epoch))
            order = rng.permutation(len(data["train"]["x"]))
            losses = 0.0
            for offset in range(0, len(order), config["batch_size"]):
                deadline(start, cap)
                index = order[offset:offset+config["batch_size"]]
                train = data["train"]
                if arm == "plain_mlp":
                    loss, gradient, _, _, metrics = plain_loss_and_grad(
                        weights, train["x"][index], train["target"][index], train["label"][index])
                else:
                    loss, gradient, body_gradient, _, metrics = bridge.loss_and_grad(
                        weights, body, train["x"][index], train["target"][index], train["label"][index],
                        steps=config["phase_steps"])
                    if arm == "phase_trainable":
                        gradient.update({"body/"+key: body_gradient[key] for key in TRAINABLE_BODY})
                update += 1
                parameters, norm, factor = adam_update(parameters, gradient, first, second,
                                                       update, config["optimizer"])
                if arm == "phase_trainable":
                    for name in TRAINABLE_BODY:
                        key, bound = "body/"+name, 1 if name == "U_1" else 4
                        proposal = parameters[key]
                        epoch_info["body_projection_coordinates"] += int(np.count_nonzero(np.abs(proposal) > bound))
                        parameters[key] = np.clip(proposal, -bound, bound)
                        body[name] = parameters[key]
                    bridge.check_body(body)
                weights = {key: parameters[key] for key in WEIGHT_SHAPES}
                add_work(ledger, metrics["forward_work"])
                add_work(ledger, metrics["adjoint_work"])
                epoch_info["optimizer_updates"] += 1
                epoch_info["training_rows"] += len(index)
                epoch_info["gradient_norm_max"] = max(epoch_info["gradient_norm_max"], norm)
                epoch_info["clipped_updates"] += int(factor < 1)
                losses += loss*len(index)
            epoch_info["training_wall_seconds"] = time.perf_counter()-began
            epoch_info["online_preupdate_mean_loss"] = losses/len(order)
        validation, _ = evaluate(bridge, arm, weights, body, data["validation"], config, start, cap)
        add_work(ledger, validation["work"])
        path = directory/f"epoch_{epoch}.npz"
        saved = dict(weights)
        if arm != "plain_mlp":
            saved.update({"body/"+key: value for key, value in body.items()})
        np.savez_compressed(path, **saved)
        record = dict(**epoch_info, validation=validation,
                      checkpoint=path.relative_to(output).as_posix(), checkpoint_sha256=sha(path.read_bytes()))
        checkpoints.append(record)
        write_json(directory/f"epoch_{epoch}.json", record)
        if best is None or validation["expected_joint_quality"] > best["record"]["validation"]["expected_joint_quality"]:
            best = dict(weights={key: value.copy() for key, value in weights.items()},
                        body={key: value.copy() for key, value in body.items()}, record=record)
    chosen_weights, chosen_body = best["weights"], best["body"]
    selected = {}
    for split in ("train", "test"):
        metrics, arrays = evaluate(bridge, arm, chosen_weights, chosen_body, data[split], config, start, cap)
        selected[split] = metrics
        add_work(ledger, metrics["work"])
        if split == "test":
            np.savez_compressed(directory/"test_predictions.npz", id=data[split]["id"], **arrays)
    delta = lambda left, right: float(np.sqrt(sum(np.sum((left[key]-right[key])**2) for key in left)))
    body_delta = delta(chosen_body, initial_body)
    if arm != "phase_trainable" and body_delta != 0:
        raise AssertionError("A frozen body changed")
    record = dict(arm=arm, generator_seed=seed, checkpoints=checkpoints,
        selected_epoch=best["record"]["epoch"], selected_checkpoint=best["record"]["checkpoint"],
        selected_checkpoint_sha256=best["record"]["checkpoint_sha256"],
        selected_validation=best["record"]["validation"], selected_evaluation=selected,
        total_optimizer_updates=update, training_rows=config["epochs"]*len(data["train"]["x"]),
        trainable_parameters=5914+(24 if arm == "phase_trainable" else 0),
        held_phase_body_parameters=24 if arm == "phase_fixed" else 0,
        phase_frozen_U0_parameters=4 if arm != "plain_mlp" else 0,
        selected_encoder_head_parameter_delta_l2=delta(chosen_weights, initial_weights),
        selected_body_parameter_delta_l2=body_delta,
        final_update_encoder_head_parameter_delta_l2=delta(weights, initial_weights),
        final_update_body_parameter_delta_l2=delta(body, initial_body),
        computed_body_adjoint_even_when_not_updated=arm == "phase_fixed",
        total_measured_work=ledger)
    write_json(directory/"summary.json", record)
    return record


def run(args, output, start):
    here = Path(__file__).resolve().parent
    protocol_raw = Path(args.protocol).read_bytes()
    protocol = json.loads(protocol_raw)
    if protocol["status"] != "frozen":
        raise ValueError("Freeze the protocol after the train-only remote timing pilot")
    config, cap = protocol["training"], protocol["workload_wall_cap_seconds"]
    if (tuple(protocol["arms"]) != ARMS or protocol["generator_seeds"] != [1103, 2207, 3301]
            or config["phase_steps"] != 4 or config["epochs"] < 1 or config["batch_size"] < 1):
        raise ValueError("The frozen bridge experiment profile differs")
    qualification_raw = (here/"evidence"/"qualification.json").read_bytes()
    sealed_qualification = json.loads(qualification_raw)
    if (sha(qualification_raw) != protocol["qualification_sha256"]
            or not sealed_qualification["passed"]
            or protocol["source_ref"] != sealed_qualification["source_ref"]):
        raise ValueError("Original bridge qualification seal differs")
    for name, digest in sealed_qualification["local_source_sha256"].items():
        if sha((here/name).read_bytes()) != digest:
            raise ValueError("A qualified bridge source changed: "+name)
    archive_raw = Path(args.archive).read_bytes()
    if sha(archive_raw) != protocol["archive_sha256"]:
        raise ValueError("Frozen data/checkpoint archive differs")
    source_files = ("bridge.py", "source_loader.py", "qualify_bridge.py", "train_three_arm.py",
                    "SOURCE_MANIFEST.json", "QUALIFICATION_PROTOCOL.json")
    write_json(output/"execution_inputs.json", dict(protocol=protocol,
        protocol_sha256=sha(protocol_raw), archive_sha256=sha(archive_raw),
        source_sha256={name: sha((here/name).read_bytes()) for name in source_files},
        python=platform.python_version(), numpy=np.__version__))
    import qualify_bridge
    qualification = qualify_bridge.run(args)
    write_json(output/"runtime_bridge_qualification.json", qualification)
    if not qualification["passed"]:
        raise ArithmeticError("Bridge qualification failed in the actual training runtime")
    archive = zipfile.ZipFile(io.BytesIO(archive_raw))
    identities, data, models = {}, {}, {}
    names = {"train": ("train",), "validation": ("validation_inputs", "validation_targets"),
             "test": ("test_inputs", "test_targets")}
    for split, members in names.items():
        data[split] = {}
        for member_split in members:
            member = f"old_bundle/data/{member_split}.npz"
            raw = archive.read(member)
            identities[member] = dict(bytes=len(raw), sha256=sha(raw))
            with np.load(io.BytesIO(raw), allow_pickle=False) as loaded:
                for key in loaded.files:
                    value = loaded[key].copy()
                    if key in data[split] and not np.array_equal(data[split][key], value):
                        raise ValueError("Input and target row identities differ")
                    data[split][key] = value
        for key in ("x", "target"):
            data[split][key] = data[split][key].astype(np.float64)
        if len(data[split]["x"]) != protocol["rows"][split]:
            raise ValueError("Original split size differs")
    for seed in protocol["generator_seeds"]:
        member = f"old_bundle/run/training/seed_{seed}/joint.npz"
        raw = archive.read(member)
        identities[member] = dict(bytes=len(raw), sha256=sha(raw))
        with np.load(io.BytesIO(raw), allow_pickle=False) as loaded:
            models[seed] = {key: loaded[key].copy() for key in loaded.files}
    write_json(output/"read_members.json", identities)
    bridge = PhaseBridge(load_reference(args.reference_root))
    plain = qualify_plain(bridge, select_weights(models[1103]), bridge.initial_body(1103), data["train"])
    write_json(output/"plain_qualification.json", plain)
    if not plain["passed"]:
        raise ArithmeticError("Direct plain MLP qualification failed")
    results = []
    for index, seed in enumerate(protocol["generator_seeds"]):
        order = ARMS[index:]+ARMS[:index]
        for arm in order:
            deadline(start, cap)
            record = train_arm(bridge, arm, seed, models[seed], data, config, output, start, cap)
            results.append(record)
            print(json.dumps(dict(event="arm_complete", seed=seed, arm=arm,
                selected_epoch=record["selected_epoch"],
                test_quality=record["selected_evaluation"]["test"]["expected_joint_quality"])), flush=True)
    comparisons = {}
    for left, right in (("phase_trainable", "plain_mlp"), ("phase_trainable", "phase_fixed"),
                        ("phase_fixed", "plain_mlp")):
        differences = []
        for seed in protocol["generator_seeds"]:
            lookup = {r["arm"]: r for r in results if r["generator_seed"] == seed}
            a, b = (lookup[arm]["selected_evaluation"]["test"] for arm in (left, right))
            differences.append(dict(seed=seed, expected_joint_quality=a["expected_joint_quality"]-b["expected_joint_quality"],
                expected_accuracy=a["expected_accuracy"]-b["expected_accuracy"],
                weighted_pixel_mse=a["weighted_pixel_mse"]-b["weighted_pixel_mse"]))
        comparisons[left+"_minus_"+right] = dict(seeds=differences,
            mean={key: float(np.mean([row[key] for row in differences]))
                  for key in ("expected_joint_quality", "expected_accuracy", "weighted_pixel_mse")})
    deadline(start, cap)
    return dict(schema="hepta.ndu.hcsn-bridge.three-arm-training.v1", completed=True,
                protocol_sha256=sha(protocol_raw), results=results, comparisons=comparisons,
                scope=protocol["scope"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "reference-root", "protocol", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    try:
        result = run(args, output, start)
    except Exception as error:
        message = str(error)
        for value, replacement in ((args.archive, "<archive>"), (args.reference_root, "<phase_source>"),
                                   (args.output, "<output>"), (args.protocol, "<protocol>")):
            message = message.replace(value, replacement)
        result = dict(schema="hepta.ndu.hcsn-bridge.three-arm-training.v1", completed=False,
                      error_type=type(error).__name__, error=message)
    result["workload_wall_seconds"] = time.perf_counter()-start
    write_json(output/"summary.json", result)
    manifest = {path.relative_to(output).as_posix(): dict(bytes=path.stat().st_size,
        sha256=sha(path.read_bytes())) for path in sorted(output.rglob("*")) if path.is_file()}
    write_json(output/"FILE_MANIFEST.json", manifest)
    print(json.dumps(dict(completed=result["completed"], summary_sha256=sha((output/"summary.json").read_bytes()),
                         wall_seconds=result["workload_wall_seconds"])), flush=True)
    if not result["completed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
