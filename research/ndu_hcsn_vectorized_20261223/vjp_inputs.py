"""Pinned derivative-only inputs; old forward loading remains unchanged."""
import io
import json
from pathlib import Path
import time
import zipfile
import numpy as np

from inputs import checked_member, fingerprints, load_context, load_module
from records import header, sha

VJP_PROTOCOL_SHA256 = "a74972e0556986e6eade8e7977b5791b8df554296049fecddd257247282d2900"


def array_identity(value):
    return sha(header(value.dtype.str, value.shape) + value.tobytes())


def vjp_fingerprints(context):
    result = fingerprints(context)
    result.update(target=array_identity(context.target), label=array_identity(context.label))
    return result


def load_vjp_context(training_archive, original_archive, output):
    started = time.perf_counter()
    source = Path(__file__).parent
    raw = (source / "VJP_QUALIFICATION_PROTOCOL.json").read_bytes()
    if sha(raw) != VJP_PROTOCOL_SHA256:
        raise ValueError("Public VJP qualification protocol differs")
    protocol = json.loads(raw)
    for name, expected in protocol["frozen_forward_sources"].items():
        if sha((source / name).read_bytes()) != expected:
            raise ValueError("Unchanged forward source differs: " + name)
    context = load_context(training_archive, original_archive, output)
    if (context.identities["training_archive_sha256"] != protocol["training_archive_sha256"]
            or context.identities["original_archive_sha256"] != protocol["original_archive_sha256"]):
        raise ValueError("Derivative protocol archive identities differ")
    with zipfile.ZipFile(original_archive) as archive:
        manifest = json.loads(archive.read("FILE_MANIFEST.json"))["files"]
        encoded = checked_member(archive, manifest, protocol["data"]["member"])
    with np.load(io.BytesIO(encoded), allow_pickle=False) as data:
        target = np.asarray(data["target"], np.float64)
        label = np.asarray(data["label"])
    if (target.shape != (1078, 64) or label.shape != (1078,)
            or not np.issubdtype(label.dtype, np.integer)
            or not np.isfinite(target).all() or np.any(target < 0) or np.any(target > 1)
            or not np.isin(label, np.arange(10)).all()):
        raise ValueError("Original training target/label arrays differ")
    context.target = context.bridge.frozen(target[:128])
    context.label = np.frombuffer(label[:128].tobytes(), label.dtype).reshape(128)
    context.vjp_protocol = protocol
    module = load_module("ndu_vectorized_vjp_candidate", source / "backward.py")
    context.vjp = module.BatchedPhaseVJP(context.candidate)
    context.phase_globals = type(context.scalar.network).run.__globals__
    context.vjp_identities = dict(
        protocol_sha256=sha(raw), forward_loader_receipt=context.identities,
        decoded_data_keys=["x", "id", "target", "label"],
        target_member=manifest[protocol["data"]["member"]],
        target_sha256=array_identity(context.target), label_sha256=array_identity(context.label),
        target_scope=protocol["data"]["labels"], selected_ids=context.ids.tolist())
    context.vjp_before = vjp_fingerprints(context)
    context.setup_seconds["complete_vjp_setup"] = time.perf_counter() - started
    return context
