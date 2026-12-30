"""Fixed wire/schema qualifications. Scientific models and solvers are never called."""
import copy
import hashlib
from .retained_contract import SHAPES, Unsupported, envelope, stage_envelopes
from .typed_wire import TensorBytes, encode_tree, decode_tree, tree_identity, MAGIC
from .qualification_fixtures import image_payload, video_payload, control, decision, tensor

def codec_cases(evidence):
    for mode in ("absent", "learned", "copy"):
        for count in range(5):
            for step in stage_envelopes(mode, count):
                stopped = step["stage"] in ("cleanup", "close")
                image = image_payload(mode, step["image_index"], stopped and mode == "absent")
                video = video_payload(step["video_index"], stopped and count < 4)
                sizes, limits = [], []
                for value, limit in ((image, step["image"]), (video, step["video"])):
                    raw, _, _ = encode_tree(value)
                    restored = decode_tree(raw)
                    if tree_identity(restored) != tree_identity(value):
                        raise AssertionError("typed tree bit identity")
                    sizes.append(len(raw))
                    limits.append(limit.serialized_bytes)
                evidence.check(mode + str(count) + ":" + step["stage"],
                    all(a <= b for a, b in zip(sizes, limits)),
                    {"serialized_bytes": sizes, "derived_bounds": limits})
    full = decision()
    full.update(phase="READY", action_index=1, value_json="v" * 65536,
                value_digest="a" * 64, storage_proof_json="p" * 16384)
    for name, value in (("max-decision-and-proof", full),
                        ("emission-image", tensor(SHAPES["image"])),
                        ("emission-video", tensor(SHAPES["video"]))):
        raw, stats, env = encode_tree(value)
        evidence.check(name, tree_identity(decode_tree(raw)) == tree_identity(value),
                       {"bytes": len(raw), "upper": env.serialized_bytes, "stats": stats})

    good = encode_tree(control("READY"))[0]
    too_large_value = dict(full, value_json="v" * 65537)
    too_large_proof = dict(full, storage_proof_json="p" * 16385)
    cases = [
        ("unknown-schema", lambda: encode_tree({"schema": "unknown"})),
        ("float", lambda: encode_tree(dict(control(), illegal=0.5))),
        ("integer-overflow", lambda: encode_tree(dict(control(), illegal=1 << 63))),
        ("value-overflow", lambda: encode_tree(too_large_value)),
        ("proof-overflow", lambda: encode_tree(too_large_proof)),
        ("controller-metadata", lambda: encode_tree(dict(control(), extra="x" * 8193))),
        ("mapping-count", lambda: encode_tree(dict(control(), **{"k" + str(i): None for i in range(65)}))),
        ("sequence-count", lambda: encode_tree(dict(control(), extra=[None] * 257))),
        ("unsupported-shape", lambda: encode_tree(TensorBytes((1, 28, 29), b""))),
        ("wrong-storage-length", lambda: encode_tree(TensorBytes(SHAPES["image"], b""))),
        ("nonfinite-f32", lambda: encode_tree(tensor(SHAPES["image"], b"\x00\x00\x80\x7f"))),
        ("old-zip", lambda: decode_tree(b"PK\x03\x04" + good)),
        ("truncated", lambda: decode_tree(good[:-1])),
        ("trailing", lambda: decode_tree(good + b"extra")),
        ("unknown-tag", lambda: decode_tree(MAGIC + b"X")),
        ("bool-as-custom-object", lambda: encode_tree(dict(control(), extra=object()))),
    ]
    for name, action in cases:
        evidence.reject("codec-reject:" + name, action, (Unsupported,))

def torch_cases(evidence):
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    from state_codec import tree_digest, tensor_storage_receipt
    from . import bounded_codec
    from .bounded_codec import _from_wire
    pattern = bytes.fromhex("000000000000008001000000ffff7f7f")
    tensors = []
    for shape in (SHAPES["image"], SHAPES["video"]):
        count = 4
        for dimension in shape:
            count *= dimension
        tensors.append(TensorBytes(shape, (pattern * ((count + 15) // 16))[:count]))
    large = decision()
    large.update(phase="READY", action_index=1, value_json="v" * 65536,
                 value_digest="b" * 64, storage_proof_json="p" * 16384)
    values = tensors + [image_payload("copy", 1), video_payload(8),
                        image_payload("learned", 2), large]
    before = bounded_codec.metrics()
    for index, tree in enumerate(values):
        actual = _from_wire(tree, torch)
        original_digest = tree_digest(actual)
        raw = bounded_codec.encode(actual)
        restored = bounded_codec.decode(raw)
        storage = tensor_storage_receipt(restored)
        passed = (original_digest == tree_digest(restored) == tree_identity(tree)
                  and all(r["logical_bytes"] == r["storage_bytes"] for r in storage))
        evidence.check("torch-bit-roundtrip:" + str(index), passed,
            {"wire_bytes": len(raw), "original_digest": original_digest,
             "restored_digest": tree_digest(restored), "tensor_storage": storage,
             "neural_forwards": 0, "native_calls": 0, "numeric_roots": 0})
    after = bounded_codec.metrics()
    evidence.check("codec-attempt-accounting",
        after["encode_attempts"] - before["encode_attempts"] == 6
        and after["decode_attempts"] - before["decode_attempts"] == 6
        and after["completed_encodes"] - before["completed_encodes"] == 6
        and after["completed_decodes"] - before["completed_decodes"] == 6,
        {"before": before, "after": after})
