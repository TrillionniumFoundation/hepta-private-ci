"""Fresh-process trained-image checkpoint, actual-state gradients and causal interventions."""
import argparse
import json
from pathlib import Path
import time

import torch

from fashion_data import canonical, sha, tensors
from image_models import changes, gradients, make_model, pinned_types


def squared_gradient(tensor):
    return None if tensor.grad is None else float(tensor.grad.detach().double().square().sum())


def main():
    parser = argparse.ArgumentParser()
    for name in ("repo", "subset", "subset-sha256", "config", "config-sha256", "checkpoint", "reference", "reference-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise ValueError("new qualification output required")
    started = time.perf_counter()
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    config_raw = Path(args.config).read_bytes()
    if sha(config_raw) != args.config_sha256:
        raise ValueError("configuration identity mismatch")
    config = json.loads(config_raw)
    if config["schema"] != "hepta.image-reconstruction-checkpoint.v1" or config["subset_sha256"] != args.subset_sha256:
        raise ValueError("checkpoint contract mismatch")
    checkpoint = Path(args.checkpoint)
    if checkpoint.name != config["checkpoint"]["file"] or checkpoint.stat().st_size != config["checkpoint"]["bytes"]:
        raise ValueError("checkpoint path or size mismatch")
    if sha(checkpoint.read_bytes()) != config["checkpoint"]["sha256"]:
        raise ValueError("checkpoint digest mismatch")
    if sha(Path(args.reference).read_bytes()) != args.reference_sha256:
        raise ValueError("saved reload-reference digest mismatch")
    types = pinned_types(args.repo)
    torch.manual_seed(config["seed"])
    model = make_model(config["model"]["kind"], types)
    if model.configuration != config["model"]:
        raise ValueError("full architecture/configuration mismatch")
    initial = {name: parameter.detach().clone() for name, parameter in model.named_parameters()}
    model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True), strict=True)
    changed = changes(model, initial)
    _, data = tensors(args.subset, args.subset_sha256)
    images = data["train"][0][:8].clone().requires_grad_(True)
    model.eval()
    result = model(images, trace=True)
    result["encoded"].retain_grad()
    for state in result["states"]:
        state.retain_grad()
    # Detach the target so input derivatives cannot use the direct MSE target path.
    loss = (result["reconstruction"] - images.detach()).square().mean()
    loss.backward()
    gradient = gradients(model)
    state_gradients = [squared_gradient(state) for state in result["states"]]
    input_gradient, encoded_gradient = squared_gradient(images), squared_gradient(result["encoded"])
    gradient_tensors = [images.grad, result["encoded"].grad] + [state.grad for state in result["states"]]
    finite = all(value is not None and bool(torch.isfinite(value).all()) for value in gradient_tensors)
    reference = torch.load(args.reference, map_location="cpu", weights_only=True)
    if set(reference) != {"reconstruction"} or reference["reconstruction"].shape != (8, 28, 28):
        raise ValueError("saved reference schema mismatch")
    with torch.no_grad():
        normal, latent = result["reconstruction"], result["latent"]
        manual = model.decode(latent)
        zero = model.decode(torch.zeros_like(latent))
        swapped = model.decode(latent.roll(1, dims=0))
        perturbed = model(images.detach().flip(1))
        diagnostics = dict(
            independent_reload_max_abs_error=float((normal-reference["reconstruction"]).abs().max()),
            state_only_decode_max_abs_error=float((normal-manual).abs().max()),
            zero_state_output_max_abs_change=float((normal-zero).abs().max()),
            zero_state_across_input_output_spread=float((zero-zero[:1]).abs().max()),
            swapped_state_output_max_abs_change=float((normal-swapped).abs().max()),
            swap_matches_donor_output_max_abs_error=float((swapped-normal.roll(1, dims=0)).abs().max()),
            vertical_flip_state_max_abs_change=float((latent-perturbed["latent"]).abs().max()),
            vertical_flip_output_max_abs_change=float((normal-perturbed["reconstruction"]).abs().max()))
    positive_paths = input_gradient is not None and input_gradient > 0 and encoded_gradient is not None and encoded_gradient > 0
    positive_paths = positive_paths and all(value is not None and value > 0 for value in state_gradients)
    gates = dict(active_gradients=gradient["passed"], finite_intermediate_derivatives=finite, nonzero_intermediate_derivatives=positive_paths,
                 selected_checkpoint_trained=config["selected_step"] > 0 and changed["all_active_groups_updated"],
                 inactive_parameters_unchanged=changed["inactive_unchanged"],
                 independent_reload=diagnostics["independent_reload_max_abs_error"] <= 1e-6,
                 state_only_decoder=diagnostics["state_only_decode_max_abs_error"] <= 1e-6,
                 zero_intervention=diagnostics["zero_state_output_max_abs_change"] > 0 and diagnostics["zero_state_across_input_output_spread"] <= 1e-6,
                 swap_intervention=diagnostics["swapped_state_output_max_abs_change"] > 0 and diagnostics["swap_matches_donor_output_max_abs_error"] <= 1e-6,
                 actual_input_intervention=diagnostics["vertical_flip_state_max_abs_change"] > 0 and diagnostics["vertical_flip_output_max_abs_change"] > 0)
    report = dict(schema="hepta.real-image-state-qualification.v1", passed=all(gates.values()), gates=gates,
                  configuration_sha256=args.config_sha256, checkpoint_sha256=config["checkpoint"]["sha256"],
                  reference_sha256=args.reference_sha256, subset_sha256=args.subset_sha256, kind=config["model"]["kind"],
                  input_split="first eight frozen training examples; no configuration selection",
                  input_tensor_sha256=sha(images.detach().numpy().tobytes()), raw_pixel_target_detached_for_input_derivative=True,
                  actual_state_detached=False, actual_state_shapes=[list(state.shape) for state in result["states"]],
                  input_gradient_squared_l2=input_gradient, encoded_intermediate_gradient_squared_l2=encoded_gradient,
                  actual_state_gradient_squared_l2=state_gradients, active_gradient_receipt=gradient, trained_parameter_changes=changed,
                  mse=float(loss.detach()), diagnostics=diagnostics, torch=torch.__version__,
                  elapsed_seconds=time.perf_counter()-started,
                  limitations=["Functional checkpoint and state-path qualification; not a semantic or cross-modal quality result.",
                               "Zero, swap and vertical flip are diagnostic interventions; not replacement training data."])
    output.write_bytes(canonical(report))
    print(json.dumps(dict(passed=report["passed"], kind=report["kind"], elapsed_seconds=report["elapsed_seconds"])))
    if not report["passed"]:
        raise ValueError("image qualification failed; complete report retained")


if __name__ == "__main__":
    main()
