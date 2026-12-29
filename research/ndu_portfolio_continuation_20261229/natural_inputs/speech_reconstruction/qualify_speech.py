"""Fresh-process real PCM/state/decoder path, reload and finite interventions."""
import argparse
import json
from pathlib import Path
import time

import torch

from speech_data import canonical, sha, tensors
from speech_models import changes, gradients, make_model, masked_mse, pinned_types, valid_mask


def squared_gradient(tensor):
    return None if tensor.grad is None else float(tensor.grad.detach().double().square().sum())


def main():
    parser = argparse.ArgumentParser()
    for name in ("repo","subset","subset-sha256","config","config-sha256","checkpoint","reference","reference-sha256","output"):
        parser.add_argument("--"+name,required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise ValueError("new speech qualification output required")
    started = time.perf_counter()
    torch.set_num_threads(2); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
    config_raw = Path(args.config).read_bytes()
    if sha(config_raw) != args.config_sha256:
        raise ValueError("speech configuration identity mismatch")
    config = json.loads(config_raw)
    if config["schema"] != "hepta.speech-reconstruction-checkpoint.v1" or config["subset_sha256"] != args.subset_sha256:
        raise ValueError("speech checkpoint contract mismatch")
    checkpoint = Path(args.checkpoint)
    if checkpoint.name != config["checkpoint"]["file"] or checkpoint.stat().st_size != config["checkpoint"]["bytes"]:
        raise ValueError("speech checkpoint path/size mismatch")
    if sha(checkpoint.read_bytes()) != config["checkpoint"]["sha256"] or sha(Path(args.reference).read_bytes()) != args.reference_sha256:
        raise ValueError("speech weight/reference hash mismatch")
    types = pinned_types(args.repo)
    torch.manual_seed(config["seed"])
    model = make_model(config["model"]["kind"], types)
    if model.configuration != config["model"]:
        raise ValueError("speech full configuration mismatch")
    initial = {name:value.detach().clone() for name,value in model.named_parameters()}
    model.load_state_dict(torch.load(checkpoint,map_location="cpu",weights_only=True),strict=True)
    changed = changes(model,initial)
    _, data = tensors(args.subset,args.subset_sha256)
    signals, lengths = data["train"][0][:8].clone().requires_grad_(True), data["train"][1][:8]
    model.eval()
    result = model(signals,lengths,trace=True)
    result["encoded"].retain_grad()
    for state in result["states"]:
        state.retain_grad()
    loss = masked_mse(result["reconstruction"],signals.detach(),lengths)
    loss.backward()
    gradient = gradients(model)
    input_gradient, encoded_gradient = squared_gradient(signals), squared_gradient(result["encoded"])
    state_gradients = [squared_gradient(state) for state in result["states"]]
    derivative_tensors = [signals.grad,result["encoded"].grad]+[state.grad for state in result["states"]]
    finite = all(x is not None and bool(torch.isfinite(x).all()) for x in derivative_tensors)
    finite = finite and all(bool(torch.isfinite(x).all()) for x in result["states"]+[result["reconstruction"]])
    reference = torch.load(args.reference,map_location="cpu",weights_only=True)
    if set(reference) != {"reconstruction"} or reference["reconstruction"].shape != (8,4096):
        raise ValueError("speech reload reference shape mismatch")
    with torch.no_grad():
        normal, latent = result["reconstruction"], result["latent"]
        manual, zero, swapped = model.decode(latent), model.decode(torch.zeros_like(latent)), model.decode(latent.roll(1,dims=0))
        mask = valid_mask(signals,lengths)
        reverse_indices = (lengths[:,None]-1-torch.arange(4096)[None,:]).clamp_min(0)
        reversed_signals = signals.detach().gather(1,reverse_indices)*mask
        reversed_result = model(reversed_signals,lengths)
        # An independently fixed shorter natural prefix guarantees a nonempty padding test.
        padding_lengths = lengths.clamp_max(2048)
        padding_mask = valid_mask(signals,padding_lengths)
        prefix = model(signals.detach(),padding_lengths)
        changed_padding = model(torch.where(padding_mask,signals.detach(),torch.full_like(signals,.75)),padding_lengths)
        diagnostics = dict(independent_reload_max_abs_error=float((normal-reference["reconstruction"]).abs().max()),
            state_only_decode_max_abs_error=float((normal-manual).abs().max()),
            zero_state_output_max_abs_change=float((normal-zero).abs().max()),
            zero_state_across_input_output_spread=float((zero-zero[:1]).abs().max()),
            swapped_state_output_max_abs_change=float((normal-swapped).abs().max()),
            swap_matches_donor_output_max_abs_error=float((swapped-normal.roll(1,dims=0)).abs().max()),
            time_reversal_state_max_abs_change=float((latent-reversed_result["latent"]).abs().max()),
            time_reversal_output_max_abs_change=float((normal-reversed_result["reconstruction"]).abs().max()),
            invalid_padding_state_max_abs_error=float((prefix["latent"]-changed_padding["latent"]).abs().max()),
            invalid_padding_output_max_abs_error=float((prefix["reconstruction"]-changed_padding["reconstruction"]).abs().max()),
            padding_probe_valid_lengths=padding_lengths.tolist(),padding_probe_ignored_samples=int((~padding_mask).sum()),
            original_padding_input_gradient_max_abs=float((signals.grad*(~mask)).abs().max()))
    positive = input_gradient is not None and input_gradient > 0 and encoded_gradient is not None and encoded_gradient > 0
    positive = positive and all(x is not None and x > 0 for x in state_gradients)
    gates = dict(active_gradients=gradient["passed"],finite_actual_path=finite,nonzero_actual_path_derivatives=positive,
        selected_checkpoint_trained=config["selected_step"] > 0 and changed["all_active_groups_updated"],
        inactive_parameters_unchanged=changed["inactive_unchanged"], independent_reload=diagnostics["independent_reload_max_abs_error"] <= 1e-6,
        state_only_decoder=diagnostics["state_only_decode_max_abs_error"] <= 1e-6,
        zero_intervention=diagnostics["zero_state_output_max_abs_change"] > 0 and diagnostics["zero_state_across_input_output_spread"] <= 1e-6,
        swap_intervention=diagnostics["swapped_state_output_max_abs_change"] > 0 and diagnostics["swap_matches_donor_output_max_abs_error"] <= 1e-6,
        actual_input_intervention=diagnostics["time_reversal_state_max_abs_change"] > 0 and diagnostics["time_reversal_output_max_abs_change"] > 0,
        padding_independence=diagnostics["padding_probe_ignored_samples"] > 0 and diagnostics["invalid_padding_state_max_abs_error"] <= 1e-6
            and diagnostics["invalid_padding_output_max_abs_error"] <= 1e-6 and diagnostics["original_padding_input_gradient_max_abs"] == 0)
    report = dict(schema="hepta.real-speech-state-qualification.v1",passed=all(gates.values()),gates=gates,
        configuration_sha256=args.config_sha256,checkpoint_sha256=config["checkpoint"]["sha256"],reference_sha256=args.reference_sha256,
        subset_sha256=args.subset_sha256,kind=config["model"]["kind"],input_split="first eight frozen training recordings; no selection",
        input_tensor_sha256=sha(signals.detach().numpy().tobytes()),valid_lengths=lengths.tolist(),target_detached_for_input_derivative=True,
        actual_state_detached=False,actual_state_shapes=[list(x.shape) for x in result["states"]],
        input_gradient_squared_l2=input_gradient,encoded_gradient_squared_l2=encoded_gradient,actual_state_gradient_squared_l2=state_gradients,
        active_gradient_receipt=gradient,trained_parameter_changes=changed,mse=float(loss.detach()),diagnostics=diagnostics,
        torch=torch.__version__,elapsed_seconds=time.perf_counter()-started,
        limitations=["Natural short-waveform functional reconstruction; no intelligibility, speaker-identity or full-utterance quality claim.",
            "Zero/swap/time-reversal/padding are predeclared diagnostic interventions; not replacement training data."])
    output.write_bytes(canonical(report))
    print(json.dumps(dict(passed=report["passed"],kind=report["kind"],elapsed_seconds=report["elapsed_seconds"])))
    if not report["passed"]:
        raise ValueError("speech qualification failed; all diagnostics retained")


if __name__ == "__main__":
    main()
