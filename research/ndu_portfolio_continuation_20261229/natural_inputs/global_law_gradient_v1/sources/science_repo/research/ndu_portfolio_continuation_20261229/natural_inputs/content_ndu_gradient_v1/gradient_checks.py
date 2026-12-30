"""Complete real-model first-order and fixed directional finite-difference checks."""
import math
import sys
import torch
from model_data import EXPECTED, GROUPS, batch, group
from qualification_io import tensor_summary
from qualified_implicit_ndu import Profile, ndu_backup

PROFILE = Profile(1., .02, .005, .1, 4., .02)
STEPS = (2. ** -10, 2. ** -12)
SEEDS = {"image": (3101, 3102, 3103), "speech": (3111, 3112, 3113)}
CHAIN_ATOL, CHAIN_RTOL = 2e-12, 2e-10
FD_ATOL, FD_RTOL = 2e-8, 2e-4


def restore(model, original):
    with torch.no_grad():
        for name, value in model.state_dict().items():
            value.copy_(original[name])


def exact_state(model, original):
    current = model.state_dict()
    return set(current) == set(original) and all(torch.equal(current[k], v) for k, v in original.items())


def snapshot_output(output):
    return dict(reconstruction=output["reconstruction"].detach().clone(),
                latent=output["latent"].detach().clone(),
                states=[v.detach().clone() for v in output["states"]],
                encoded=output["encoded"].detach().clone())


def exact_output(first, second):
    return (all(torch.equal(first[k], second[k]) for k in ("reconstruction", "latent", "encoded")) and
            len(first["states"]) == len(second["states"]) == 4 and
            all(torch.equal(a, b) for a, b in zip(first["states"], second["states"])))


def directions(model, kind):
    result = {}
    for key, seed in zip(GROUPS, SEEDS[kind]):
        generator = torch.Generator(device="cpu").manual_seed(seed)
        values = {name: torch.randn(value.shape, generator=generator, dtype=torch.float64)
                  for name, value in sorted(model.named_parameters())
                  if value.requires_grad and group(name) == key}
        norm = torch.sqrt(sum(value.square().sum() for value in values.values()))
        if not bool(torch.isfinite(norm)) or float(norm) <= 0:
            raise ValueError("fixed direction norm")
        result[key] = {name: value / norm for name, value in values.items()}
    return result


def forward_value(model, kind, source, target, lengths, evidence, label):
    evidence.emit(kind + "." + label + ".enter")
    output = model(source, trace=True) if kind == "image" else model(source, lengths, trace=True)
    reconstruction = output["reconstruction"]
    if kind == "image":
        losses = (reconstruction-target).square().reshape(4, -1).mean(dim=1)
        y = -.25-losses
        expected_shape, low = (4, 28, 28), -1.25
    else:
        mask = torch.arange(4096)[None, :] < lengths[:, None]
        losses = ((reconstruction-target).square()*mask).sum(dim=1)/lengths
        y = -.25-.5*losses
        expected_shape, low = (4, 4096), -2.25
    artifact = evidence.save_tensors(kind + "." + label + ".pt",
        dict(output=output, continuation=y, per_example_loss=losses))
    values = [reconstruction, output["latent"], output["encoded"], *output["states"], y]
    expected_encoded = (4, EXPECTED[kind]["tokens"], 32)
    if (tuple(reconstruction.shape) != expected_shape or
            tuple(output["latent"].shape) != (4, 128) or
            tuple(output["encoded"].shape) != expected_encoded or
            len(output["states"]) != 4 or any(tuple(v.shape) != (4, 32) for v in output["states"]) or
            any(v.dtype != torch.float64 or v.device.type != "cpu" or
                not bool(torch.isfinite(v).all()) for v in values) or
            not bool(((y >= low) & (y <= -.25)).all())):
        raise ValueError("actual output graph shape, dtype, finiteness or continuation domain")
    u = ndu_backup(y, torch.zeros(4, dtype=torch.float64),
                   torch.tensor(0., dtype=torch.float64), PROFILE, evidence.trace)
    evidence.emit(kind + "." + label + ".complete",
                  dict(utility=float(u.detach()), continuation=y.detach().tolist(), artifact=artifact))
    return u, output, y


def gradient_records(active, gradients):
    by_name = {}
    squared = {key: 0. for key in GROUPS}
    complete = True
    for (name, _), value in zip(active, gradients):
        record = dict(present=value is not None)
        if value is not None:
            record.update(tensor_summary(value))
        by_name[name] = record
        if value is None or not record.get("finite") or record.get("squared_l2") is None:
            complete = False
        elif squared[group(name)] is not None:
            total = squared[group(name)] + record["squared_l2"]
            squared[group(name)] = total if math.isfinite(total) else None
            complete = complete and math.isfinite(total)
    return dict(tensors=by_name, squared_l2_by_group=squared,
                all_active_present_finite=complete,
                all_three_groups_nonzero=complete and all(v is not None and v > 0 for v in squared.values()))


def compare_gradients(active, first, second):
    records = []
    groups = {key: dict(tensor_count=0, all_differences_finite=True,
                        max_abs_diff=0., l2_diff=0.) for key in GROUPS}
    for (name, _), left, right in zip(active, first, second):
        valid = left is not None and right is not None
        if valid:
            valid = bool(torch.isfinite(left).all() and torch.isfinite(right).all())
        maximum = norm = None
        if valid:
            difference = left-right
            if bool(torch.isfinite(difference).all()):
                maximum = float(difference.abs().max())
                norm = (maximum * math.sqrt(float((difference/maximum).square().sum()))
                        if maximum > 0 else 0.)
                if not math.isfinite(norm):
                    norm = None
        records.append(dict(name=name, passed=valid and torch.allclose(left, right, atol=CHAIN_ATOL, rtol=CHAIN_RTOL),
                            max_absolute_error=maximum, l2_diff=norm))
        row = groups[group(name)]
        row["tensor_count"] += 1
        if maximum is None or norm is None or not row["all_differences_finite"]:
            row.update(all_differences_finite=False, max_abs_diff=None, l2_diff=None)
        else:
            combined = math.hypot(row["l2_diff"], norm)
            if not math.isfinite(combined):
                row.update(all_differences_finite=False, max_abs_diff=None, l2_diff=None)
            else:
                row["max_abs_diff"] = max(row["max_abs_diff"], maximum)
                row["l2_diff"] = combined
    return dict(atol=CHAIN_ATOL, rtol=CHAIN_RTOL, tensors=records, by_group=groups,
                group_summaries_add_no_new_threshold_or_model_call=True,
                passed=all(row["passed"] for row in records))


def run_modality(model, kind, loaded, evidence, metadata):
    source, target, lengths = batch(kind, loaded)
    original = {name: value.detach().clone() for name, value in model.state_dict().items()}
    original_flags = {name: p.requires_grad for name, p in model.named_parameters()}
    active = [(name, value) for name, value in sorted(model.named_parameters()) if value.requires_grad]
    record = dict(kind=kind, model=metadata, status="STARTED", fd_sides=[], directions=[],
                  optimizer_steps=0, gradient_storage="autograd.grad returned tensors; parameter .grad buffers unused",
                  exact_parameters_restored=None, backward_calls=dict(implicit_attempts=0, implicit_completed=0, chain_attempts=0, chain_completed=0))
    evidence.live[kind] = record
    try:
        evidence.save_tensors(kind + ".INITIAL.pt",
            dict(model_state=original, input=source, target=target, lengths=lengths))
        fixed_directions = directions(model, kind)
        evidence.save_tensors(kind + ".DIRECTIONS.pt",
            dict(directions=fixed_directions, seeds=list(SEEDS[kind])))
        u, output, y = forward_value(model, kind, source, target, lengths, evidence, "base")
        base_u, base_y, base_output = u.detach().clone(), y.detach().clone(), snapshot_output(output)
        paths = [("input", source), ("reconstruction", output["reconstruction"]),
                 ("encoded", output["encoded"]), ("latent", output["latent"])]
        paths += [("state." + str(i), value) for i, value in enumerate(output["states"])]
        paths += [("continuation", y)]
        targets = [value for _, value in active] + [value for _, value in paths]
        evidence.emit(kind + ".implicit_backward.enter")
        record["backward_calls"]["implicit_attempts"] += 1
        ad = torch.autograd.grad(u, targets, retain_graph=True, allow_unused=True)
        record["backward_calls"]["implicit_completed"] += 1
        ad_parameters, ad_paths = ad[:len(active)], ad[len(active):]
        evidence.save_tensors(kind + ".AD_GRADIENTS.pt",
            dict(parameters={name: value for (name, _), value in zip(active, ad_parameters)},
                 paths={name: value for (name, _), value in zip(paths, ad_paths)}))
        record["parameter_gradients"] = gradient_records(active, ad_parameters)
        record["path_gradients"] = {name: dict(present=value is not None,
            **(tensor_summary(value) if value is not None else {})) for (name, _), value in zip(paths, ad_paths)}
        record["inactive_parameter_grad_buffers_empty"] = all(
            parameter.grad is None for name, parameter in model.named_parameters() if not original_flags[name])
        p = torch.full_like(base_y, .25)
        mean = torch.sum(p * base_y)
        variance = torch.sum(p * (base_y-mean).square())
        alpha = p * (1-.1*(base_y-mean)/torch.sqrt(1+variance))/(1.02+.005*torch.tanh(base_u))
        evidence.emit(kind + ".explicit_chain_backward.enter")
        record["backward_calls"]["chain_attempts"] += 1
        chain = torch.autograd.grad(torch.sum(alpha.detach()*y), [value for _, value in active], allow_unused=True)
        record["backward_calls"]["chain_completed"] += 1
        evidence.save_tensors(kind + ".CHAIN_GRADIENTS.pt",
                              {name: value for (name, _), value in zip(active, chain)})
        record["chain"] = compare_gradients(active, ad_parameters, chain)
        y_gradient = ad_paths[-1]
        y_gradient_valid = y_gradient is not None and bool(torch.isfinite(y_gradient).all())
        record["continuation_derivative_formula"] = dict(
            passed=y_gradient_valid and torch.allclose(y_gradient, alpha, atol=CHAIN_ATOL, rtol=CHAIN_RTOL),
            expected=alpha.tolist(), actual=y_gradient.tolist() if y_gradient_valid else None)
        path_ok = all(r["present"] and r.get("finite") and r.get("squared_l2") is not None
                      for r in record["path_gradients"].values())
        path_positive = all((record["path_gradients"][key].get("squared_l2") or 0) > 0
                            for key in ("input", "reconstruction", "encoded", "latent"))
        state_positive = sum(record["path_gradients"]["state."+str(i)].get("squared_l2") or 0
                             for i in range(4)) > 0
        record["actual_graph_paths_passed"] = path_ok and path_positive and state_positive
        if kind == "speech" and path_ok:
            mask = torch.arange(4096)[None, :] < lengths[:, None]
            record["padding_input_and_output_derivatives_zero"] = bool(
                (ad_paths[0][~mask] == 0).all() and (ad_paths[1][~mask] == 0).all())
        evidence.write_json(kind + ".BASE_GRADIENTS.json", record)
        evidence.emit(kind + ".gradient_evidence_retained")
        if not record["parameter_gradients"]["all_active_present_finite"] or not path_ok:
            raise AssertionError("missing or nonfinite real graph gradients")
        gradient_map = dict(zip((name for name, _ in active), ad_parameters))
        parameters = dict(model.named_parameters())
        for group_index, key in enumerate(GROUPS):
            direction = fixed_directions[key]
            derivative = sum(float((gradient_map[name] * value).sum()) for name, value in direction.items())
            item = dict(group=key, seed=SEEDS[kind][group_index], autodiff=derivative, steps=[])
            record["directions"].append(item)
            for step_index, step in enumerate(STEPS):
                sides = {}
                for sign, suffix in ((1, "plus"), (-1, "minus")):
                    label = "fd_" + str(group_index) + "_" + str(step_index) + "_" + suffix
                    try:
                        with torch.no_grad():
                            for name, value in direction.items():
                                parameters[name].copy_(original[name] + sign * step * value)
                            fd_u, _, _ = forward_value(model, kind, source, target, lengths, evidence, label)
                        sides[suffix] = float(fd_u)
                        record["fd_sides"].append(dict(label=label, step=step, sign=sign, utility=sides[suffix]))
                    finally:
                        previous_error = sys.exc_info()[1]
                        try:
                            restore(model, original)
                        except BaseException as error:
                            evidence.retention_errors.append(dict(stage=kind+"."+label+".restore",
                                error_type=type(error).__name__, error=str(error)[:512]))
                            if previous_error is None:
                                raise
                fd = (sides["plus"]-sides["minus"])/(2*step)
                error = abs(derivative-fd)
                tolerance = FD_ATOL+FD_RTOL*max(abs(derivative), abs(fd))
                item["steps"].append(dict(step=step, step_hex=step.hex(), finite_difference=fd,
                    absolute_error=error, tolerance=tolerance, passed=error <= tolerance,
                    weak_direction=max(abs(derivative), abs(fd)) < 1e-7, sides=sides))
                evidence.emit(kind + ".fd_pair_retained", dict(group=key, **item["steps"][-1]))
        with torch.no_grad():
            restored_u, restored_output, restored_y = forward_value(
                model, kind, source, target, lengths, evidence, "restored")
        record["restored_forward_bitwise"] = (torch.equal(restored_u, base_u) and
            torch.equal(restored_y, base_y) and exact_output(restored_output, base_output))
        record["fixed_direction_checks"] = 6
        record["passed"] = (record["parameter_gradients"]["all_three_groups_nonzero"] and
            record["actual_graph_paths_passed"] and record["inactive_parameter_grad_buffers_empty"] and
            record["chain"]["passed"] and record["continuation_derivative_formula"]["passed"] and
            record.get("padding_input_and_output_derivatives_zero", True) and
            record["restored_forward_bitwise"] and
            all(step["passed"] for item in record["directions"] for step in item["steps"]))
        record.update(status="COMPLETED", utility=float(base_u), continuation=base_y.tolist())
    finally:
        original_error = sys.exc_info()[1]
        try:
            restore(model, original)
            record["exact_parameters_restored"] = exact_state(model, original)
            record["active_flags_unchanged"] = original_flags == {
                name: value.requires_grad for name, value in model.named_parameters()}
            evidence.save_tensors(kind + ".RESTORED_STATE.pt", dict(model_state=model.state_dict()))
            if not record["exact_parameters_restored"] or not record["active_flags_unchanged"]:
                raise AssertionError("exact original state/flags restoration failed")
        except BaseException as error:
            evidence.retention_errors.append(dict(stage=kind+".finally", error_type=type(error).__name__,
                                                 error=str(error)[:512]))
            if original_error is None:
                raise
    evidence.write_json(kind + ".QUALIFICATION.json", record)
    evidence.completed.append(kind)
    evidence.emit(kind + ".complete", dict(passed=record["passed"]))
    return record
