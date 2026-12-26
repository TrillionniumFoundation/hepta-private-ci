"""Admission and read-only observation helpers for the frozen parity matrix."""
from contextlib import contextmanager
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import numpy as np

SCIENCE_COMMIT = "47f47a91152ccacad4de113a776370326c1e2c13"
PROFILE = "hepta.hcsn.qvi.control.v2.HCSNC002.f64le.all-boundary-last8.actor15.AB16.budget38"
OUTPUT = (("observed_fit_mean", (64,)), ("encoder_w", (64, 5)), ("encoder_b", (5,)),
          ("body", (76,)), ("adapter", (8, 6)), ("head_w", (8, 42)), ("head_b", (42,)))
CONTROL = (("driver_raw", (2, 5)), ("actor_w", (15, 3)), ("actor_b", (3,)))
ROUTES = ((), (1,), (2,), (1, 1), (1, 2), (2, 1), (2, 2))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def words(value):
    return np.asarray(value, dtype="<f8", order="C").tobytes()


def fixed_rows():
    visible = (np.arange(64)//8+np.arange(64)%8) % 2 == 0
    result = np.zeros((4, 64), dtype=np.float64)
    result[1, visible] = (np.arange(64)[visible] % 17)/16.
    result[2, visible] = 1.
    result[3, visible] = np.linspace(0., 1., 32)
    result[3, 0], result[3, 2] = .5/255., 1.5/255.
    return result


def request_bytes(observed, mode):
    pixels = words(observed)
    source = hashlib.sha256(b"hepta.synthetic.observed-image.v1"+pixels).digest()
    controls = (.37, .73) if mode == 0 else (0., 0.)
    return b"HCSNI002"+struct.pack(">I", mode)+source+pixels+struct.pack("<ddd", .37, *controls)


def source_admission(study):
    raw = (study/"SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(raw)
    pins = {"all_boundary_core.py": "7db7c8dc3c38c92405b73b0ceaad15c4fcbaa352433839e7aeedc37a34aef824",
            "all_boundary_inference.py": "b6f8e5dee858b14f0a4221dc12181cbec907df381c3a415822ab41690fb5db7d",
            "all_boundary_study.py": "37f36895c8fe727402398a165672efedd456956824a5d799494805144665d2cc",
            "base_dependencies.py": "925ebf10b21af473748fe083bf5f854bfd8ab9bf89dfd7375006ae9c798c3644"}
    for name, expected in pins.items():
        if sha((study/name).read_bytes()) != expected:
            raise ValueError("Original NumPy source differs: "+name)
    for name, identity in manifest["files"].items():
        data = (study/name).read_bytes()
        if {"bytes": len(data), "sha256": sha(data)} != identity:
            raise ValueError("Original scientific closure differs: "+name)
    if any(n in sys.modules for n in ("all_boundary_core", "all_boundary_inference", "base_dependencies")):
        raise ValueError("Fresh scientific module namespace required")
    sys.path.insert(0, str(study))
    import all_boundary_study as module
    import all_boundary_inference as inference
    import all_boundary_core as core
    from base_dependencies import q, runtime
    for name, loaded in (("all_boundary_study", module), ("all_boundary_inference", inference),
                         ("all_boundary_core", core)):
        if Path(loaded.__file__).resolve() != study/(name+".py"):
            raise ValueError("Conflicting source origin")
    return module, inference, core, q, runtime, sha(raw)


def admitted_model(export, current, previous, panel, study):
    # Reuse only original-archive admission, not export conversion or forward.
    from export_all_boundary_control import admitted_original
    path, receipt, summary, _ = admitted_original(current, 2)
    before, prior_receipt, prior_summary, _ = admitted_original(previous, 1)
    identity = study.run_identity(panel, "joint", 17)
    state, mean, _, history, _, provenance = study.load_checkpoint(path, identity, receipt["checkpoint_sha256"])
    prior, old_mean, _, old_history, _, _ = study.load_checkpoint(before, identity, prior_receipt["checkpoint_sha256"])
    if (state.step != 240 or prior.step != 120 or canonical(history[:120]) != canonical(old_history)
            or words(mean) != words(old_mean)
            or provenance["previous_checkpoint_sha256"] != prior_receipt["checkpoint_sha256"]
            or summary["previous_checkpoint_sha256"] != prior_receipt["checkpoint_sha256"]
            or receipt.get("previous_segment_summary_sha256") != prior_receipt["run_summary_sha256"]
            or any(summary.get(k) != v or prior_summary.get(k) != v for k, v in identity.items())):
        raise ValueError("Original trained model or predecessor chain differs")
    manifest = json.loads((export/"EXPORT_MANIFEST.json").read_bytes())
    model_raw, control_raw = (export/"model.hcsno").read_bytes(), (export/"control.hcsnc").read_bytes()
    binding = {"checkpoint_digest": receipt["checkpoint_sha256"],
               "previous_checkpoint_digest": prior_receipt["checkpoint_sha256"],
               "run_identity_digest": sha(canonical(identity)), "output_model_digest": sha(model_raw)}
    if (manifest["source_commit"] != SCIENCE_COMMIT or manifest["identity"] != identity
            or manifest["binding"] != binding or manifest["output_sha256"] != sha(model_raw)
            or manifest["control_sha256"] != sha(control_raw)
            or (export/"run_identity.json").read_bytes() != canonical(identity)
            or json.loads((export/"expected_binding.json").read_bytes()) != binding):
        raise ValueError("Export identity differs from original checkpoint")
    output = b"HCSNO002"+struct.pack(">II", 2, 1)
    output += bytes.fromhex(binding["checkpoint_digest"])+bytes.fromhex(binding["previous_checkpoint_digest"])
    arrays = dict(state.parameters, observed_fit_mean=mean)
    if set(arrays) != {n for n, _ in OUTPUT+CONTROL}:
        raise ValueError("Original parameter set differs")
    for name, shape in OUTPUT:
        if arrays[name].shape != shape or arrays[name].dtype != np.float64:
            raise ValueError("Original F64 output layout differs")
        output += words(arrays[name])
    control = b"HCSNC002"+struct.pack(">II", 2, 1)
    control += b"".join(bytes.fromhex(binding[k]) for k in binding)
    control += struct.pack(">IIII", 38, 16, 2, 0)+struct.pack("<ddd", .25, 4., .0005)
    for name, shape in CONTROL:
        if arrays[name].shape != shape or arrays[name].dtype != np.float64:
            raise ValueError("Original F64 actor layout differs")
        control += words(arrays[name])
    if model_raw != output or control_raw != control or (len(output), len(control)) != (7208, 648):
        raise ValueError("Envelope does not preserve all original parameter words")
    encoder = b"hepta.hcsn.qvi.initial-state.v1.f64.5-features.8-cells.2400-affine-parameters"
    encoder += b"\0"+words(arrays["adapter"])+bytes(2352*8)
    return state.parameters, mean, binding, manifest, sha(encoder)


@contextmanager
def trace_execution(q, runtime):
    trace = {"initial_calls": 0, "tick_calls": 0, "actor_calls": 0, "head_calls": 0,
             "decisions": [], "events": np.zeros(8)}
    original = q.initial_state, q.step, runtime.actor, runtime.decode
    def initial(*args, **kwargs):
        state = original[0](*args, **kwargs)
        trace.update(initial=state.flat()[0].copy(), current=state.flat()[0].copy(),
                     encoded=np.array(args[1][0], copy=True))
        trace["initial_calls"] += 1
        return state
    def step(*args, **kwargs):
        result = original[1](*args, **kwargs)
        trace["current"] = result.state.flat()[0].copy()
        trace["events"] += result.events[0]
        trace["tick_calls"] += 1
        return result
    def actor(parameters, features, encoded, generation, remaining):
        logits, probabilities = original[2](parameters, features, encoded, generation, remaining)
        trace["decisions"].append({"state": trace["current"].copy(),
            "features": np.concatenate((features[0], encoded[0], [generation/2, remaining[0]/38])),
            "logits": logits[0].copy(), "probabilities": probabilities[0].copy()})
        trace["actor_calls"] += 1
        return logits, probabilities
    def decode(*args, **kwargs):
        trace["head_calls"] += 1
        return original[3](*args, **kwargs)
    q.initial_state, q.step, runtime.actor, runtime.decode = initial, step, actor, decode
    try:
        yield trace
    finally:
        q.initial_state, q.step, runtime.actor, runtime.decode = original


def state_flat(value):
    shapes = (("boundary", (8,)), ("active", (8, 40)), ("age", (8, 8)), ("escape", (8,)))
    result = []
    if set(value) != {key for key, _ in shapes}:
        raise ValueError("Complete native state fields required")
    for name, shape in shapes:
        array = np.asarray(value[name], dtype=np.float64)
        if array.shape != shape or not np.isfinite(array).all():
            raise ValueError("Invalid native state field: "+name)
        result.append(array.ravel())
    return np.concatenate(result)


def cdf_record(reference, actual, uniform):
    a, b = np.cumsum(reference), np.cumsum(actual)
    a[-1], b[-1] = 1., 1.
    gap = float(np.max(np.abs(a-b)))
    ma = float(np.min(np.abs(np.r_[0., a]-uniform)))
    mb = float(np.min(np.abs(np.r_[0., b]-uniform)))
    return {"uniform": uniform, "reference_margin": ma, "native_margin": mb,
            "maximum_cdf_difference": gap, "reference_margin_exceeds_cdf_difference": ma > gap}


def png_roundtrip(values, destination):
    from PIL import Image
    pixels = np.asarray(values)
    if pixels.shape != (64,) or not np.issubdtype(pixels.dtype, np.integer) or np.any(pixels < 0) or np.any(pixels > 255):
        raise ValueError("Exact native uint8 image required")
    array = pixels.astype(np.uint8).reshape(8, 8)
    Image.fromarray(array).save(destination, format="PNG")
    raw = destination.read_bytes()
    with Image.open(io.BytesIO(raw)) as decoded:
        decoded.load()
        if decoded.format != "PNG" or decoded.mode != "L" or decoded.size != (8, 8) or not np.array_equal(np.array(decoded), array):
            raise ValueError("Actual encoded PNG does not reproduce native sample words")
    return {"bytes": len(raw), "sha256": sha(raw), "mode": "L", "width": 8, "height": 8,
            "scope": "PNG encoded from native u8; original Rust probe emits u8, not PNG bytes"}
