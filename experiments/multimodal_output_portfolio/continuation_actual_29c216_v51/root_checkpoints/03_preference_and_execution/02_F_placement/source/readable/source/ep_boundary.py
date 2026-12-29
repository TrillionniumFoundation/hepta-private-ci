"""Exact word handoff between a live CPU encoder and the existing NDU boundary.

This module admits values and source identities. It does not run NDU, a model,
a codec, an optimizer, or a native worker. Root normal/receipt admission remains
the enclosing caller's duty; a value ticket is not a substitute for that proof.
"""
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import struct
import sys

PROFILE = "ndu.encoder-live-projection.portable-cpu-f32.v1"
PARAMETER = "language_model.embedding_projection.weight"
REVISION = "f9972ac22e696a105c482202646979e33e4b5a1e"
SHA = re.compile(r"[0-9a-f]{64}\Z")

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode()

def digest(value):
    return sha256(canonical(value)).hexdigest()

def need(ok, message):
    if not ok:
        raise ValueError(message)

def hex_words(value, length):
    need(type(value) is str and len(value) == 2 * length
         and all(c in "0123456789abcdef" for c in value), "Exact lowercase byte words")
    return bytes.fromhex(value)

def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

def seal_ticket(value):
    need("ticket_sha256" not in value, "No prior ticket identity")
    return dict(value, ticket_sha256=digest(value))

def validate_ticket(ticket):
    fields = {"schema", "profile", "model_revision", "source_manifest_sha256",
        "packet_identity", "input_sha256", "raw_unit_pairs_f32le_hex",
        "embedding_f64le_hex", "projection_parameter", "projection_words",
        "live_session_id", "ticket_sha256"}
    need(type(ticket) is dict and set(ticket) == fields, "Complete live value ticket")
    unsigned = {k: v for k, v in ticket.items() if k != "ticket_sha256"}
    need(ticket["schema"] == "ndu.encoder-live-value-ticket.v1"
         and ticket["profile"] == PROFILE and ticket["model_revision"] == REVISION
         and ticket["projection_parameter"] == PARAMETER
         and ticket["ticket_sha256"] == digest(unsigned), "Exact new value ticket")
    for field in ("source_manifest_sha256", "packet_identity", "live_session_id"):
        need(type(ticket[field]) is str and SHA.fullmatch(ticket[field]) is not None,
             "Explicit ticket source identities")
    need(type(ticket["input_sha256"]) is list and len(ticket["input_sha256"]) == 4
         and all(type(x) is str and SHA.fullmatch(x) for x in ticket["input_sha256"]),
         "Ordered four actual observed inputs")
    pairs = ticket["raw_unit_pairs_f32le_hex"]
    need(type(pairs) is list and len(pairs) == 4, "Four complete raw/unit rows")
    units = []
    for words in pairs:
        raw = hex_words(words, 6144)
        values = struct.unpack("<1536f", raw)
        need(all(math.isfinite(x) for x in values), "All raw and unit F32 words finite")
        units.extend(values[768:])
    promoted = struct.pack("<3072d", *units)
    need(hex_words(ticket["embedding_f64le_hex"], 24576) == promoted,
         "Exact F32 to F64 promotion; no renormalization")
    pp = ticket["projection_words"]
    need(type(pp) is dict and set(pp) == {"bytes", "sha256"}
         and type(pp["bytes"]) is int and 0 < pp["bytes"] <= 768 * 2048 * 4
         and type(pp["sha256"]) is str and SHA.fullmatch(pp["sha256"]),
         "Actual selected existing parameter pin")
    return promoted

def _actual_module(name):
    # Caller has already admitted/loaded this original NDU source closure.
    module = sys.modules.get(name)
    need(module is not None, "Original NDU module must already be admitted")
    root = Path(__file__).resolve().parents[1]
    specs = json.loads((root / "NDU_BOUNDARY_SOURCE_PINS.json").read_bytes())
    expected = specs["modules"][name]
    raw = Path(module.__file__).resolve().read_bytes()
    need(identity(raw) == expected, "Original loaded NDU boundary source bytes")
    return module

def admit_for_ndu(ticket, packet):
    """Return the one new input point for original modal_execution.prepare_root."""
    import numpy as np
    promoted = validate_ticket(ticket)
    media = _actual_module("natural400_media")
    need(type(packet) is media.ObservedPacket, "Exact original observed packet class")
    media.validate_packet(packet)
    need(packet.identity == ticket["packet_identity"]
         and [sha256(m.raw).hexdigest() for m in packet.memories] == ticket["input_sha256"],
         "Fresh encoder consumed exactly this packet's four observed payloads")
    result = np.frombuffer(promoted, dtype="<f8").reshape(1, 4, 768).copy()
    result.setflags(write=False)
    return result

def validate_reverse_reference(reverse_ref):
    fields = {"schema", "source_manifest_sha256", "label", "sequence", "sha256", "durable", "original_ack"}
    need(type(reverse_ref) is dict and set(reverse_ref) == fields
         and reverse_ref["schema"] == "ndu.existing-reverse-reference.v1"
         and reverse_ref["durable"] is True and type(reverse_ref["sequence"]) is int
         and reverse_ref["sequence"] >= 1 and type(reverse_ref["label"]) is str
         and 0 < len(reverse_ref["label"]) <= 256
         and all(type(reverse_ref[k]) is str and SHA.fullmatch(reverse_ref[k])
                 for k in ("source_manifest_sha256", "sha256")), "Actual retained reverse reference")
    ack = reverse_ref["original_ack"]
    need(type(ack) is dict and set(ack) ==
         {"durable", "sequence", "sha256", "run_identity", "representation", "phase_id"}
         and ack["durable"] is True and type(ack["sequence"]) is int
         and ack["sequence"] == reverse_ref["sequence"] and ack["sha256"] == reverse_ref["sha256"]
         and type(ack["run_identity"]) is str and SHA.fullmatch(ack["run_identity"])
         and ack["representation"] == "ndu.active-mask.lossless-stencil-and-dense-tuple.v1"
         and type(ack["phase_id"]) is str and re.fullmatch(r"[a-z0-9_]{1,64}", ack["phase_id"]),
         "Complete original gc_retention.snapshot ACK, with no field discarded")

def reference_from_ack(source_manifest_sha256, label, original_ack):
    """Repackage the actual six-field Store.snapshot ACK without inventing a job."""
    value = {"schema": "ndu.existing-reverse-reference.v1",
        "source_manifest_sha256": source_manifest_sha256, "label": label,
        "sequence": original_ack["sequence"], "sha256": original_ack["sha256"],
        "durable": original_ack["durable"], "original_ack": json.loads(canonical(original_ack))}
    validate_reverse_reference(value)
    return value

def bind_common_cotangent(ticket, packet, root_frame, reverse_value, reverse_ref, *, base, owner, retain):
    """Join an actual root and common-pullback value; no missing/codec gradient."""
    import numpy as np
    promoted = admit_for_ndu(ticket, packet)
    execution = _actual_module("modal_execution")
    inputs = _actual_module("natural400_input")
    need(type(root_frame) is execution.Frame and root_frame.kind == "root"
         and root_frame.packet_identity == packet.identity, "Same actual new NDU root")
    execution.validate(base, owner, packet, root_frame)
    tape = root_frame.input_tape
    need(type(tape) is inputs.Tape, "Exact original input tape")
    tape.validate()
    need(tape.embedding.shape == promoted.shape and tape.embedding.dtype.str == "<f8"
         and tape.embedding.tobytes(order="C") == promoted.tobytes(order="C"),
         "NDU reverse point is the fresh live encoder point, not old saved embeddings")
    need(type(reverse_value) is dict
         and reverse_value.get("embedding_input_identity") == tape.identity
         and reverse_value.get("foundation_encoder_parameter_gradients") is None,
         "Original common pullback endpoint and explicit encoder cut")
    bar = reverse_value.get("embedding")
    need(type(bar) is np.ndarray and bar.dtype.str == "<f8" and bar.shape == (1, 4, 768)
         and np.isfinite(bar).all(), "Full finite NDU F64 embedding cotangent")
    validate_reverse_reference(reverse_ref)
    # The caller must bind these reference fields to its original normal/typed ledger.
    value = {"schema": "ndu.encoder-live-cotangent-ticket.v1",
        "value_ticket_sha256": ticket["ticket_sha256"], "packet_identity": packet.identity,
        "input_tape_identity": tape.identity, "root_frame_identity": root_frame.identity,
        "reverse_reference": dict(reverse_ref), "embedding_bar_f64le_hex": bar.tobytes(order="C").hex(),
        "missing_ambient_is_not_encoder_input": True,
        "outer_normal_independently_admitted_here": False}
    value["cotangent_ticket_sha256"] = digest(value)
    acknowledgement = retain("encoder_projection_complete_ndu_cotangent_boundary",
        {"original_common_return": reverse_value, "cotangent_ticket": value,
         "original_reverse_reference": reverse_ref})
    need(type(acknowledgement) is dict and acknowledgement.get("durable") is True,
         "Complete original common return durably retained before handoff")
    return value

def decode_seed(ticket, seed):
    validate_ticket(ticket)
    fields = {"schema", "value_ticket_sha256", "packet_identity", "input_tape_identity",
        "root_frame_identity", "reverse_reference", "embedding_bar_f64le_hex",
        "missing_ambient_is_not_encoder_input", "outer_normal_independently_admitted_here",
        "cotangent_ticket_sha256"}
    need(type(seed) is dict and set(seed) == fields, "Complete cotangent ticket")
    unsigned = {k: v for k, v in seed.items() if k != "cotangent_ticket_sha256"}
    need(seed["schema"] == "ndu.encoder-live-cotangent-ticket.v1"
         and seed["cotangent_ticket_sha256"] == digest(unsigned)
         and seed["value_ticket_sha256"] == ticket["ticket_sha256"]
         and seed["packet_identity"] == ticket["packet_identity"]
         and seed["missing_ambient_is_not_encoder_input"] is True
         and seed["outer_normal_independently_admitted_here"] is False,
         "Same explicit new live point; no false outer-normal approval")
    raw = hex_words(seed["embedding_bar_f64le_hex"], 24576)
    validate_reverse_reference(seed["reverse_reference"])
    need(all(type(seed[key]) is str and SHA.fullmatch(seed[key])
             for key in ("input_tape_identity", "root_frame_identity")),
         "Exact original NDU root and input identities")
    need(all(math.isfinite(v) for v in struct.unpack("<3072d", raw)), "Finite full F64 seed")
    return raw
