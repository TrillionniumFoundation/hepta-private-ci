"""Admit original parameter/normalizer words and call frozen inference at batch one."""
import hashlib
import importlib
import json
from pathlib import Path
import struct
import sys
import numpy as np

MODES = {"emit": 2, "a": 3, "aa": 5, "sampled": 0, "greedy": 1}
ROUTES = {2: (), 3: (1,), 5: (1, 1)}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def words(value):
    return np.asarray(value, dtype="<f8", order="C").tobytes()


def requests(root, mode):
    result = []
    for row in range(256):
        path = root / f"requests/case{row:03}_mode{mode}.hcsni"
        raw = path.read_bytes()
        if len(raw) != 580 or raw[:8] != b"HCSNI002" or struct.unpack(">I", raw[8:12])[0] != mode:
            raise ValueError("Original request differs")
        observed = np.frombuffer(raw[44:556], dtype="<f8").copy().reshape(1, 64)
        token, left, right = struct.unpack("<ddd", raw[556:580])
        result.append({"raw": raw, "observed": observed, "token": np.array([token]),
                       "controls": np.array([[left, right]])})
    return result


def load(root, panel):
    if panel.startswith("direct"):
        source = root / "sources/direct_restart_20261225"
        sys.path.insert(0, str(source))
        io = importlib.import_module("restart_io")
        if Path(io.__file__).resolve() != source / "restart_io.py":
            raise ValueError("Direct dependency came from another source")
        before = root / "lineage/direct240"
        with np.load(before / "checkpoint.npz", allow_pickle=False) as a:
            mean = a["observed_fit_mean"].copy()
        state, original_cost = io.original(17, before / "checkpoint.npz", before / "run_summary.json", mean)
        if panel == "direct480":
            later = root / "lineage/direct480"
            summary = json.loads((later / "run_summary.json").read_bytes())
            state, later_mean, meta = io.load(later / "checkpoint.npz", sha(later / "checkpoint.npz"), io.identity(17))
            if (state.step != 240 or summary["checkpoint_sha256"] != sha(later / "checkpoint.npz")
                    or summary["lineage_updates"] != 480 or words(later_mean) != words(mean)):
                raise ValueError("Explicit zero-moment restart lineage differs")
        elif panel != "direct240":
            raise ValueError("Unknown Direct panel")
        references = {name: np.load(root / f"reference/{panel}/{name}.npy", allow_pickle=False)
                      for name in ("outputs", "image_u8", "probability", "encoded", "features", "indices")}
        return {"kind": "direct", "parameters": state.parameters, "mean": mean, "module": io.model,
                "mode": 2, "requests": requests(root, 2), "references": references,
                "lineage": {"original": original_cost, "name": panel,
                            "checkpoint_sha256": sha(root / f"lineage/{panel}/checkpoint.npz")}}
    name, selection = panel.split("_")
    if name not in ("cold", "warm") or selection not in MODES:
        raise ValueError("Unknown Hepta panel")
    sys.path.insert(0, str(root / "sources/reference"))
    support = importlib.import_module("native_compare_support")
    modules = support.source_admission(root / "sources/hepta_all_boundary_control_20261225")
    study, inference, core, q, runtime, _ = modules
    identity = study.run_identity(name, "joint", 17)
    prior = root / f"lineage/{name}/segment1"
    current = root / f"lineage/{name}/segment2"
    old = study.load_checkpoint(prior / "checkpoint.npz", identity, sha(prior / "checkpoint.npz"))
    restored = study.load_checkpoint(current / "checkpoint.npz", identity, sha(current / "checkpoint.npz"))
    state, mean, _, history, _, provenance = restored
    with np.load(root / "lineage/direct240/checkpoint.npz", allow_pickle=False) as original:
        if words(mean) != words(original["observed_fit_mean"]):
            raise ValueError("Hepta and Direct do not share the original input normalizer")
    summary = json.loads((current / "run_summary.json").read_bytes())
    binding = json.loads((root / f"models/{name}/expected_binding.json").read_bytes())
    if (old[0].step != 120 or state.step != 240 or words(old[1]) != words(mean)
            or canonical(history[:120]) != canonical(old[3])
            or provenance["previous_checkpoint_sha256"] != sha(prior / "checkpoint.npz")
            or summary["previous_checkpoint_sha256"] != sha(prior / "checkpoint.npz")
            or binding["checkpoint_digest"] != sha(current / "checkpoint.npz")
            or binding["previous_checkpoint_digest"] != sha(prior / "checkpoint.npz")
            or binding["run_identity_digest"] != hashlib.sha256(canonical(identity)).hexdigest()):
        raise ValueError("Original 120-to-240 trained lineage or binding differs")
    arrays = dict(state.parameters, observed_fit_mean=mean)
    output = b"HCSNO002" + struct.pack(">II", 2, 1)
    output += bytes.fromhex(binding["checkpoint_digest"]) + bytes.fromhex(binding["previous_checkpoint_digest"])
    for key, shape in support.OUTPUT:
        if arrays[key].shape != shape or arrays[key].dtype != np.float64:
            raise ValueError("Output parameter layout differs")
        output += words(arrays[key])
    control = b"HCSNC002" + struct.pack(">II", 2, 1)
    control += b"".join(bytes.fromhex(binding[key]) for key in
                        ("checkpoint_digest", "previous_checkpoint_digest", "run_identity_digest", "output_model_digest"))
    control += struct.pack(">IIII", 38, 16, 2, 0) + struct.pack("<ddd", .25, 4., .0005)
    for key, shape in support.CONTROL:
        if arrays[key].shape != shape or arrays[key].dtype != np.float64:
            raise ValueError("Actor parameter layout differs")
        control += words(arrays[key])
    if (output != (root / f"models/{name}/model.hcsno").read_bytes()
            or control != (root / f"models/{name}/control.hcsnc").read_bytes()):
        raise ValueError("Native and NumPy parameter words differ")
    return {"kind": "hepta", "parameters": state.parameters, "mean": mean, "mode": MODES[selection],
            "requests": requests(root, MODES[selection]), "inference": inference, "q": q,
            "runtime": runtime, "support": support, "binding": binding,
            "lineage": {"identity": identity, "checkpoint_sha256": sha(current / "checkpoint.npz")}}


def invoke(model, request):
    observed, token = request["observed"], request["token"]
    if model["kind"] == "direct":
        module = model["module"]
        cache = module.forward(model["parameters"], observed - model["mean"], "direct")
        probabilities, missing = module.probabilities(cache["outputs"])
        image = observed.copy()
        image[:, module.MISSING] = missing[:, 0]
        pixels = np.rint(image * 255.).astype(np.uint8)
        tokens = np.minimum((token[:, None] >= np.cumsum(probabilities[:, 0], axis=1)).sum(axis=1), 9)
        return {"outputs": cache["outputs"][:, 0], "encoded": cache["encoded"],
                "features": cache["features"][:, 0], "token_probabilities": probabilities[:, 0],
                "continuous_images": image, "image_u8": pixels, "sampled_tokens": tokens,
                "controller_evaluations": 0, "qvi_tick_examples": 0, "qvi_step_calls": 0,
                "initialization_calls": 0, "decoder_examples": 1, "decisions": []}
    options = {"token_uniforms": token}
    if model["mode"] < 2:
        options["mode"] = "sampled" if model["mode"] == 0 else "greedy"
        if model["mode"] == 0:
            options["policy_uniforms"] = request["controls"]
        return model["inference"].infer_controlled(model["parameters"], model["mean"], observed, **options)
    return model["inference"].infer_static(model["parameters"], model["mean"], observed,
                                         route=ROUTES[model["mode"]], **options)
