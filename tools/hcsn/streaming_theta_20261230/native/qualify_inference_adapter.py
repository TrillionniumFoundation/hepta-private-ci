"""Bounded real-model inference qualification using the existing HIA image."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
import traceback

import torch

from ..adapter import OriginalIntegratedHX, UPSTREAM_PATH
from .inference_adapter import IMAGE_SHA256, NativeMemoryInferenceHX, SCALE

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PROTOCOL = json.loads((HERE / "INFERENCE_PROTOCOL.json").read_text())
GENERATOR = torch.Generator().manual_seed(PROTOCOL["seed"])
MODELS = []
CHILD_NATIVE_CALLS = 0


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def flatten(value, prefix=""):
    if isinstance(value, dict):
        return {p: t for k, v in value.items() for p, t in flatten(v, f"{prefix}/{k}").items()}
    if isinstance(value, (tuple, list)):
        return {p: t for k, v in enumerate(value) for p, t in flatten(v, f"{prefix}/{k}").items()}
    if isinstance(value, torch.Tensor):
        return {prefix: value}
    raise TypeError("comparison requires tensor leaves")


def compare(actual, expected):
    left, right = flatten(actual), flatten(expected)
    if left.keys() != right.keys():
        raise AssertionError("returned keys differ")
    atol, rtol = PROTOCOL["acceptance_atol_rtol"]
    result = {}
    for key, a in left.items():
        b = right[key]
        if a.shape != b.shape or a.dtype != b.dtype or not bool(torch.isfinite(a).all() and torch.isfinite(b).all()):
            raise AssertionError(f"shape, dtype or finite-value mismatch: {key}")
        error = (a - b).abs()
        ratio = float((error / (atol + rtol * b.abs())).max())
        if ratio > 1:
            raise AssertionError(f"{key}: error/budget {ratio}")
        result[key] = {"max_abs_error": float(error.max()), "max_error_over_budget": ratio}
    return result


def native(image, width):
    model = NativeMemoryInferenceHX(image, width)
    MODELS.append(model)
    return model


def pair(image, width, dt):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(PROTOCOL["seed"] + width)
        reference, candidate = OriginalIntegratedHX(width), native(image, width)
    with torch.no_grad():
        reference.feature_mean.copy_(torch.linspace(-.15, .15, 4 * width, dtype=torch.float64))
        reference.feature_scale.copy_(torch.linspace(.2, 1.4, 4 * width, dtype=torch.float64))
    candidate.load_state_dict(reference.state_dict(), strict=True)
    reference.dt = candidate.dt = dt
    reference.eval()
    candidate.eval()
    return reference, candidate


def initial_state(batch, width, modes, kind):
    if kind == "default":
        return None
    state = tuple(torch.rand(shape, generator=GENERATOR, dtype=torch.float64) * .5 + .1
                  for shape in ((batch, width), (batch, width), (batch, width, modes)))
    if kind == "high_q":
        state = (*state[:2], state[2] - .1 + PROTOCOL["high_q_initial_range"][0])
    return state


def statistics(model):
    return {"valid_native_calls": model.native_calls, "max_export_requantize_word_delta": model.max_export_word_delta,
            "last_export_requantize_word_delta": model.last_export_word_delta,
            "max_export_requantize_physical_delta": model.max_export_word_delta / SCALE}


def full_case(image, batch, length, width, dt, state_kind):
    reference, candidate = pair(image, width, dt)
    tokens = torch.randint(256, (batch, length), generator=GENERATOR)
    state = initial_state(batch, width, len(reference.rates), state_kind)
    saved = None if state is None else tuple(v.clone() for v in state)
    with torch.no_grad():
        expected, actual = reference(tokens, state), candidate(tokens, state)
    if state is not None and any(not torch.equal(a, b) for a, b in zip(state, saved)):
        raise AssertionError("inference mutated supplied state")
    if candidate.native_calls != batch * length * width * 111:
        raise AssertionError("unexpected actual native call count")
    return {"comparison": compare(actual, expected), "statistics": statistics(candidate)}


def resume_child(args):
    data = torch.load(args.resume_checkpoint, weights_only=True)
    model = native(args.image, data["width"])
    model.load_state_dict(data["model_state"], strict=True)
    if any(not torch.equal(v, data["model_state"][k]) for k, v in model.state_dict().items()):
        raise AssertionError("child did not restore model state exactly")
    model.dt = data["dt"]
    model.eval()
    with torch.no_grad():
        result = model(data["tokens"], data["state"])
    receipt = {"pid": os.getpid(), "statistics": statistics(model), "image_sha256": digest(args.image),
               "checkpoint_sha256": digest(args.resume_checkpoint)}
    torch.save({"result": result, "receipt": receipt}, args.resume_output)
    print(json.dumps(receipt))


def resume_case(image):
    global CHILD_NATIVE_CALLS
    case = PROTOCOL["resume_case"]
    reference, candidate = pair(image, case["width"], case["dt"])
    tokens = torch.randint(256, (case["batch"], case["time"]), generator=GENERATOR)
    state = initial_state(case["batch"], case["width"], len(reference.rates), case["state"])
    prefix_model = native(image, case["width"])
    prefix_model.load_state_dict(reference.state_dict(), strict=True)
    prefix_model.dt = case["dt"]
    prefix_model.eval()
    split = case["prefix_steps"]
    with torch.no_grad():
        expected, full = reference(tokens, state), candidate(tokens, state)
        prefix = prefix_model(tokens[:, :split], state)
    with tempfile.TemporaryDirectory(prefix="hepta-native-resume-") as directory:
        checkpoint, output = Path(directory) / "checkpoint.pt", Path(directory) / "suffix.pt"
        torch.save({"model_state": prefix_model.state_dict(), "state": prefix["state"], "width": case["width"],
                    "dt": case["dt"], "tokens": tokens[:, split:]}, checkpoint)
        process = subprocess.run([sys.executable, "-m", "tools.hcsn.streaming_theta_20261230.native.qualify_inference_adapter",
            "--image", str(image.resolve()), "--resume-checkpoint", str(checkpoint), "--resume-output", str(output)],
            cwd=ROOT, capture_output=True, text=True, timeout=30)
        if process.returncode != 0:
            raise AssertionError({"child_returncode": process.returncode, "stdout": process.stdout, "stderr": process.stderr})
        child = torch.load(output, weights_only=True)
        CHILD_NATIVE_CALLS += child["receipt"]["statistics"]["valid_native_calls"]
        if child["receipt"]["pid"] == os.getpid() or child["receipt"]["checkpoint_sha256"] != digest(checkpoint):
            raise AssertionError("fresh child/checkpoint identity mismatch")
        suffix = child["result"]
        composed = {key: suffix[key] if key == "state" else torch.cat((prefix[key], suffix[key]), dim=1) for key in prefix}
        return {"monolithic_vs_original": compare(full, expected), "resumed_vs_original": compare(composed, expected),
                "resumed_vs_monolithic": compare(composed, full), "parent_pid": os.getpid(),
                "child_returncode": process.returncode, "child_receipt": child["receipt"],
                "checkpoint_bytes": checkpoint.stat().st_size, "checkpoint_output_sha256": digest(output),
                "monolithic_statistics": statistics(candidate), "prefix_statistics": statistics(prefix_model)}


def rejection_case(model, original_buffers, name):
    with torch.no_grad():
        model.load_state_dict(original_buffers, strict=True)
        model.dt = .125
        drive = torch.full((1, 1, 1), .25, dtype=torch.float64)
        initial = torch.zeros(1, 1, len(model.rates), dtype=torch.float64)
        fragment, expected_calls = "", 0
        if name == "grad_enabled": fragment = "requires explicit no_grad"
        elif name == "float32": drive, fragment = drive.float(), "F64 CPU"
        elif name == "non_cpu": drive, fragment = drive.to("meta"), "F64 CPU"
        elif name == "wrong_initial_shape": initial, fragment = initial[..., :-1], "shape mismatch"
        elif name == "nonfinite_drive": drive.fill_(float("nan")); fragment = "finite inputs"
        elif name == "negative_q": initial.fill_(-.01); fragment = "q must lie"
        elif name == "q_above_bound": initial.fill_(4096.01); fragment = "q must lie"
        elif name == "negative_drive": drive.fill_(-.01); fragment = "drive must lie"
        elif name == "drive_above_bound": drive.fill_(1.01); fragment = "drive must lie"
        elif name == "zero_rate": model.rates.zero_(); fragment = "rates must be positive"
        elif name == "nonfinite_weight": model.weights[0] = float("inf"); fragment = "finite inputs"
        elif name == "zero_dt": model.dt, fragment = 0., "finite positive Python scalar"
        elif name == "gain_above_one": model.dt, fragment = 2., "coefficients must lie"
        elif name in ("first_step_output_bound", "later_step_output_bound"):
            model.rates.fill_(1e-30)
            model.dt, fragment = 1., "next quantized state exceeds"
            initial.fill_(4096. if name == "first_step_output_bound" else 4095.5)
            drive = torch.tensor([1.] if name == "first_step_output_bound" else [.25, .5], dtype=torch.float64).reshape(1, -1, 1)
            expected_calls = 0 if name == "first_step_output_bound" else 111
        else: raise ValueError("unknown rejection case")
    before, saved = model.native_calls, initial.clone()
    try:
        with torch.enable_grad() if name == "grad_enabled" else torch.no_grad():
            model.memory(drive, initial)
    except (ValueError, RuntimeError) as error:
        if fragment not in str(error): raise
        if model.native_calls - before != expected_calls or not torch.equal(initial, saved):
            raise AssertionError("rejection called invalid native arguments or mutated input")
        return {"rejected": True, "message": str(error), "valid_native_calls_before_rejection": model.native_calls - before}
    raise AssertionError("invalid request accepted")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--resume-checkpoint", type=Path)
    parser.add_argument("--resume-output", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    if args.resume_checkpoint:
        resume_child(args)
        return 0
    if args.output is None: parser.error("--output is required for qualification")
    args.output.mkdir(parents=True, exist_ok=False)
    sources = [HERE / name for name in ("inference_adapter.py", "qualify_inference_adapter.py", "INFERENCE_PROTOCOL.json",
               "build_source.py", "validate_native.py", "theta_mode_q48.hepta", "README.md", "RESULT.json")]
    sources.extend((UPSTREAM_PATH, HERE.parent / "adapter.py", HERE.parent / "memory.py"))
    hashes = {str(path.relative_to(ROOT)): digest(path) for path in sources}
    (args.output / "sources").mkdir()
    for path in sources[:3]: (args.output / "sources" / path.name).write_bytes(path.read_bytes())
    result = {"schema": "hepta.theta-mode-q48.inference-consumer.qualification.v1", "python": platform.python_version(),
              "torch": torch.__version__, "platform": platform.platform(), "seed": PROTOCOL["seed"],
              "image_sha256": digest(args.image), "source_sha256": hashes,
              "acceptance_atol_rtol": PROTOCOL["acceptance_atol_rtol"], "checks": []}
    started = time.monotonic()

    def record(name, action):
        entry = {"name": name}
        try: entry.update(passed=True, details=action())
        except Exception as error: entry.update(passed=False, error=str(error), traceback=traceback.format_exc())
        result["checks"].append(entry)
        (args.output / "RESULT.partial.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")

    for row in PROTOCOL["full_cases_batch_time_width_dt_state"]:
        record("full_" + "_".join(map(str, row)), lambda values=row: full_case(args.image, *values))
    record("fresh_process_f64_checkpoint_continuation", lambda: resume_case(args.image))
    guard_model = native(args.image, 1)
    saved = {k: v.clone() for k, v in guard_model.state_dict().items()}
    for name in PROTOCOL["host_rejections"]:
        record("host_reject_" + name, lambda n=name: rejection_case(guard_model, saved, n))
    result["valid_native_calls_in_parent"] = sum(model.native_calls for model in MODELS)
    result["valid_native_calls_in_child"] = CHILD_NATIVE_CALLS
    result["valid_native_calls_total"] = result["valid_native_calls_in_parent"] + CHILD_NATIVE_CALLS
    result["sources_unchanged"] = hashes == {str(path.relative_to(ROOT)): digest(path) for path in sources}
    result["image_unchanged"] = digest(args.image) == result["image_sha256"] == IMAGE_SHA256
    result["wall_seconds_including_original_and_new_process"] = time.monotonic() - started
    result["passed"] = (all(c["passed"] for c in result["checks"]) and result["sources_unchanged"] and result["image_unchanged"]
        and len(result["checks"]) == PROTOCOL["planned_check_count"]
        and result["valid_native_calls_total"] == PROTOCOL["expected_valid_native_calls"])
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]), "native_calls": result["valid_native_calls_total"],
                      "failures": [c["name"] for c in result["checks"] if not c["passed"]]}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
