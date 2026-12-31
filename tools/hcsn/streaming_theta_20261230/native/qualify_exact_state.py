"""New exact-state ABI qualification; prior suites are never invoked."""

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
from .exact_inference_adapter import ExactNativeMemoryInferenceHX
from .exact_state import ExactQ48State, SCALE, MAX_STATE
from .exact_qualification_cases import boundary_profile, cap_case, codec_roundtrip, codec_rejection, consumer_rejection

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PROTOCOL = json.loads((HERE / "EXACT_PROTOCOL.json").read_text())
GENERATOR = torch.Generator().manual_seed(PROTOCOL["seed"])
MODELS, CHILD_CALLS = [], []


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def native(image, width):
    model = ExactNativeMemoryInferenceHX(image, width)
    model.eval()
    MODELS.append(model)
    return model


def physical(state):
    return torch.tensor(state.words, dtype=torch.float64).reshape(state.shape) / SCALE


def flatten(value, prefix=""):
    if isinstance(value, dict):
        return {p: t for k, v in value.items() for p, t in flatten(v, f"{prefix}/{k}").items()}
    if isinstance(value, (tuple, list)):
        return {p: t for k, v in enumerate(value) for p, t in flatten(v, f"{prefix}/{k}").items()}
    return {prefix: physical(value) if type(value) is ExactQ48State else value}


def compare(actual, expected):
    left, right = flatten(actual), flatten(expected)
    if left.keys() != right.keys(): raise AssertionError("output keys differ")
    atol, rtol = PROTOCOL["acceptance_atol_rtol_for_f64_views"]
    details = {}
    for key, a in left.items():
        b = right[key]
        if a.shape != b.shape or a.dtype != b.dtype or not bool(torch.isfinite(a).all() and torch.isfinite(b).all()):
            raise AssertionError(f"shape/dtype/finite mismatch: {key}")
        error = (a - b).abs()
        ratio = float((error / (atol + rtol * b.abs())).max())
        if ratio > 1: raise AssertionError(f"F64 view error/budget {key}: {ratio}")
        details[key] = {"max_abs_error": float(error.max()), "max_error_over_budget": ratio}
    return details


def pair(image, width, dt):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(PROTOCOL["seed"] + width)
        original, candidate = OriginalIntegratedHX(width), native(image, width)
    with torch.no_grad():
        original.feature_mean.copy_(torch.linspace(-.15, .15, 4 * width, dtype=torch.float64))
        original.feature_scale.copy_(torch.linspace(.2, 1.4, 4 * width, dtype=torch.float64))
    candidate.load_state_dict(original.state_dict(), strict=True)
    original.dt = candidate.dt = dt
    original.eval()
    return original, candidate


def initial(model, batch, kind):
    if kind == "default": return None
    profile = model.memory_profile()
    count = batch * model.width * len(profile.mode_ids)
    base = 2048 * SCALE if kind == "high" else 3 * SCALE // 8
    q = ExactQ48State(profile, batch, model.width, tuple(base + 256 * i for i in range(count)))
    z = torch.full((batch, model.width), .375, dtype=torch.float64)
    return z, z.clone(), q


def original_state(state):
    return None if state is None else (*state[:2], physical(state[2]))


def full_case(image, batch, length, width, dt, kind):
    original, model = pair(image, width, dt)
    tokens = torch.randint(256, (batch, length), generator=GENERATOR)
    state = initial(model, batch, kind)
    before = None if state is None else state[2].encode()
    with torch.no_grad():
        expected, actual = original(tokens, original_state(state)), model(tokens, state)
    if state is not None and state[2].encode() != before: raise AssertionError("input words mutated")
    return {"comparison": compare(actual, expected), "native_calls": model.native_calls,
            "returned_type": type(actual["state"][2]).__name__, "final_codec_sha256": hashlib.sha256(actual["state"][2].encode()).hexdigest()}


def child_sources():
    paths = [HERE / name for name in ("exact_state.py", "exact_inference_adapter.py", "exact_qualification_cases.py",
             "qualify_exact_state.py", "EXACT_PROTOCOL.json", "inference_adapter.py")]
    paths.extend((UPSTREAM_PATH, HERE.parent / "adapter.py", HERE.parent / "memory.py"))
    return {str(p.relative_to(ROOT)): digest(p) for p in paths}


def child_run(args):
    before, image_before = child_sources(), digest(args.image)
    directory = args.child_directory
    data = torch.load(directory / "fixture.pt", weights_only=True)
    model = native(args.image, data["width"])
    if data["boundary"]: boundary_profile(model)
    model.load_state_dict(data["model_state"], strict=True)
    if any(not torch.equal(v, data["model_state"][k]) for k, v in model.state_dict().items()):
        raise AssertionError("child model-state restoration differs")
    model.dt = data["dt"]
    encoded = (directory / "q.bin").read_bytes()
    q = ExactQ48State.decode(encoded, expected_profile=model.memory_profile(), expected_shape=tuple(data["shape"]))
    if q.encode() != encoded: raise AssertionError("child codec roundtrip changed bytes")
    with torch.no_grad():
        if data["boundary"]:
            value, final = model.memory(data["drive"], q)
        else:
            value = model(data["tokens"], (data["z"], data["ready"], q))
            final = value["state"][2]
            value["state"] = value["state"][:2]
    if before != child_sources() or image_before != digest(args.image) or image_before != PROTOCOL["image_sha256"]:
        raise AssertionError("child source or image identity changed")
    (directory / "final.bin").write_bytes(final.encode())
    receipt = {"pid": os.getpid(), "native_calls": model.native_calls, "profile": q.profile.fingerprint,
               "input_codec_sha256": digest(directory / "q.bin"), "output_codec_sha256": digest(directory / "final.bin"),
               "source_sha256": before, "sources_unchanged": True, "image_sha256": image_before,
               "image_unchanged": True, "fixture_sha256": digest(directory / "fixture.pt")}
    torch.save({"value": value, "receipt": receipt}, directory / "answer.pt")
    print(json.dumps(receipt))


def new_process(image, model, q, data):
    with tempfile.TemporaryDirectory(prefix="hepta-exact-state-") as temporary:
        directory = Path(temporary)
        data = dict(data, model_state=model.state_dict(), width=model.width, dt=model.dt, shape=list(q.shape))
        torch.save(data, directory / "fixture.pt")
        (directory / "q.bin").write_bytes(q.encode())
        process = subprocess.run([sys.executable, "-m", "tools.hcsn.streaming_theta_20261230.native.qualify_exact_state",
            "--image", str(image.resolve()), "--child-directory", str(directory)], cwd=ROOT,
            capture_output=True, text=True, timeout=30)
        if process.returncode != 0:
            raise AssertionError({"returncode": process.returncode, "stdout": process.stdout, "stderr": process.stderr})
        answer = torch.load(directory / "answer.pt", weights_only=True)
        receipt = answer["receipt"]
        CHILD_CALLS.append(receipt["native_calls"])
        if (receipt["pid"] == os.getpid() or receipt["input_codec_sha256"] != digest(directory / "q.bin") or
                receipt["fixture_sha256"] != digest(directory / "fixture.pt") or receipt["source_sha256"] != child_sources() or
                receipt["image_sha256"] != PROTOCOL["image_sha256"] or receipt["output_codec_sha256"] != digest(directory / "final.bin")):
            raise AssertionError("child/checkpoint/source identity differs")
        final = ExactQ48State.decode((directory / "final.bin").read_bytes(), expected_profile=model.memory_profile(), expected_shape=q.shape)
        receipt.update(returncode=process.returncode, parent_pid=os.getpid())
        return answer["value"], final, receipt


def boundary_case(image):
    model = native(image, 1)
    boundary_profile(model)
    state = ExactQ48State(model.memory_profile(), 1, 1, (MAX_STATE,))
    drives = torch.tensor([281337571303426 / SCALE, 1.], dtype=torch.float64).reshape(1, 2, 1)
    with torch.no_grad():
        _, whole = model.memory(drives, state)
        _, prefix = model.memory(drives[:, :1], state)
    if prefix.words != (MAX_STATE - 1,) or whole.words != (MAX_STATE,):
        raise AssertionError("exact native boundary trajectory differs")
    _, resumed, receipt = new_process(image, model, prefix, {"boundary": True, "drive": drives[:, 1:]})
    if resumed.encode() != whole.encode(): raise AssertionError("boundary resume changed exact state")
    return {"initial_word": MAX_STATE, "prefix_word": prefix.words[0], "resumed_word": resumed.words[0],
            "exact_codec_equality": True, "parent_native_calls": model.native_calls, "child_receipt": receipt}


def full_resume_case(image):
    c = PROTOCOL["full_resume"]
    original, monolithic = pair(image, c["width"], c["dt"])
    staged = native(image, c["width"])
    staged.load_state_dict(original.state_dict(), strict=True)
    staged.dt = c["dt"]
    tokens = torch.randint(256, (c["batch"], c["time"]), generator=GENERATOR)
    state = initial(staged, c["batch"], c["state"])
    with torch.no_grad():
        expected, whole = original(tokens, original_state(state)), monolithic(tokens, state)
        prefix = staged(tokens[:, :c["split"]], state)
        suffix_control = staged(tokens[:, c["split"]:], prefix["state"])
    suffix, final, receipt = new_process(image, staged, prefix["state"][2], {"boundary": False,
        "tokens": tokens[:, c["split"]:], "z": prefix["state"][0], "ready": prefix["state"][1]})
    suffix["state"] = (*suffix["state"], final)
    if final.encode() != suffix_control["state"][2].encode():
        raise AssertionError("same-partition new-process words changed")
    composed = {k: suffix[k] if k == "state" else torch.cat((prefix[k], suffix[k]), dim=1) for k in prefix}
    return {"whole_vs_original": compare(whole, expected), "resumed_vs_original": compare(composed, expected),
            "resumed_vs_monolithic": compare(composed, whole), "same_partition_child_vs_parent": compare(suffix, suffix_control),
            "same_partition_exact_codec_equality": True, "child_receipt": receipt,
            "monolithic_vs_partition_max_word_delta": max(abs(a - b) for a, b in zip(whole["state"][2].words, final.words))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--child-directory", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    if args.child_directory:
        child_run(args)
        return 0
    if args.output is None: parser.error("--output required")
    args.output.mkdir(parents=True, exist_ok=False)
    sources = [HERE / n for n in ("exact_state.py", "exact_inference_adapter.py", "exact_qualification_cases.py",
               "qualify_exact_state.py", "EXACT_PROTOCOL.json", "inference_adapter.py", "qualify_inference_adapter.py",
               "INFERENCE_PROTOCOL.json", "theta_mode_q48.hepta")]
    sources.extend((UPSTREAM_PATH, HERE.parent / "adapter.py", HERE.parent / "memory.py"))
    hashes = {str(p.relative_to(ROOT)): digest(p) for p in sources}
    (args.output / "sources").mkdir()
    for p in sources[:5]: (args.output / "sources" / p.name).write_bytes(p.read_bytes())
    result = {"schema": "hepta.theta-q48.exact-state.qualification.v1", "python": platform.python_version(),
              "torch": torch.__version__, "image_sha256": digest(args.image), "source_sha256": hashes,
              "protocol_sha256": digest(HERE / "EXACT_PROTOCOL.json"), "checks": []}
    started = time.monotonic()

    def record(name, action):
        item = {"name": name}
        try: item.update(passed=True, details=action())
        except Exception as error: item.update(passed=False, error=str(error), traceback=traceback.format_exc())
        result["checks"].append(item)
        (args.output / "RESULT.partial.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")

    record("codec_exact_roundtrip", codec_roundtrip)
    for name in PROTOCOL["codec_rejections"]: record("codec_reject_" + name, lambda n=name: codec_rejection(n))
    guard = native(args.image, 1)
    for name in PROTOCOL["bounded_factory_checks"]: record("cap_" + name, lambda n=name: cap_case(guard, n))
    for name in PROTOCOL["consumer_rejections"]: record("consumer_reject_" + name, lambda n=name: consumer_rejection(guard, n))
    record("exact_boundary_native_and_fresh_process", lambda: boundary_case(args.image))
    for row in PROTOCOL["full_cases_batch_time_width_dt_state"]:
        record("full_" + "_".join(map(str, row)), lambda r=row: full_case(args.image, *r))
    record("full_model_exact_checkpoint_fresh_process", lambda: full_resume_case(args.image))
    result["parent_native_calls"] = sum(m.native_calls for m in MODELS)
    result["child_native_calls"] = sum(CHILD_CALLS)
    result["total_native_calls"] = result["parent_native_calls"] + result["child_native_calls"]
    result["sources_unchanged"] = hashes == {str(p.relative_to(ROOT)): digest(p) for p in sources}
    result["image_unchanged"] = digest(args.image) == result["image_sha256"] == PROTOCOL["image_sha256"]
    result["wall_seconds"] = time.monotonic() - started
    result["passed"] = (all(c["passed"] for c in result["checks"]) and len(result["checks"]) == PROTOCOL["planned_check_count"]
        and result["total_native_calls"] == PROTOCOL["expected_valid_native_calls"] and result["sources_unchanged"] and result["image_unchanged"])
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]), "native_calls": result["total_native_calls"],
                      "failures": [c["name"] for c in result["checks"] if not c["passed"]]}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
