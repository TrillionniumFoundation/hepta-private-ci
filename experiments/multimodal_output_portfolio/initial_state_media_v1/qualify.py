"""Single frozen synthetic mechanism entry; no optimizer or native admission."""
import argparse
import json
from pathlib import Path
import struct
import sys
import traceback

import torch
from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import InitialStatePortfolio
from .canonical_media import CANONICAL_ORDER, OWNER_ORDER, canonicalize, canonicalize_batch, owner_payloads
from .evidence import CountedCodec, Evidence, raw_pin, tensor_bytes
from .model_bridge import MediaBridge, represented_wires

# Preserve the original legacy imports and source bytes in a private child.
_LEGACY = Path(__file__).resolve().parents[1] / "control" / "continuation_20261217" / "neural_media_online_v1"
if "neural_media_codecs" in sys.modules or "neural_media_model" in sys.modules:
    raise RuntimeError("unexpected preloaded legacy module")
sys.path.insert(0, str(_LEGACY))
import neural_media_codecs as codec
import neural_media_model as media_source
sys.path.pop(0)
if Path(codec.__file__).resolve() != _LEGACY / "neural_media_codecs.py":
    raise RuntimeError("legacy codec import identity")
if Path(media_source.__file__).resolve() != _LEGACY / "neural_media_model.py":
    raise RuntimeError("legacy model import identity")


def fixtures():
    text = "Hepta测验".encode("utf-8")
    image = bytes((y * 13 + x * 7 + c * 43) % 256
                  for y in range(32) for x in range(32) for c in range(3))
    pcm = tuple((-1000, 0, 1000)[i % 3] for i in range(16000))
    video = bytes((f * 61 + y * 11 + x * 5 + c * 37) % 256
                  for f in range(4) for y in range(32) for x in range(32) for c in range(3))
    tokens = list(text) + [256] * (64 - len(text))
    heads = [tokens, [v / 127.5 - 1 for v in image],
             [v / 32767.0 for v in pcm], [v / 127.5 - 1 for v in video]]
    raw = {"text": text, "image": image, "audio": struct.pack("<16000h", *pcm), "video": video}
    targets = [(True, tuple(text), "fixture"), (True, tuple(image), "fixture"),
               (True, pcm, "fixture"), (True, tuple(video), "fixture")]
    return heads, raw, targets


def retain_records(evidence, prefix, records):
    evidence.result["details"][prefix] = [record.manifest() for record in records]
    for record in records:
        evidence.keep(prefix + "/" + record.modality + ".wire", record.wire)
        if record.raw is not None:
            evidence.keep(prefix + "/" + record.modality + ".raw", record.raw)


def run(evidence):
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    if sys.byteorder != "little":
        raise ValueError("declared little-endian CPU tensor records")
    counted = CountedCodec(codec, evidence)
    counts = evidence.result["counts"]
    heads, expected_raw, targets = fixtures()
    evidence.case("canonical_codec_roundtrip")
    fixture_wires = {}
    evidence.result["details"]["fixture_wire_prefix"] = fixture_wires
    for i, name in enumerate(CANONICAL_ORDER):
        fixture_wires[name] = counted.emit(i, heads[i])
    fixture_records = canonicalize_batch(fixture_wires, counted)
    retain_records(evidence, "fixture", fixture_records)
    for record in fixture_records:
        evidence.check("fixture_ready_" + record.modality, record.status == "READY")
        evidence.check("fixture_raw_" + record.modality, record.raw == expected_raw[record.modality])
        evidence.check("fixture_wire_retained_" + record.modality, record.wire == fixture_wires[record.modality])
    evidence.check("explicit_owner_order", owner_payloads(fixture_records) == tuple(expected_raw[m] for m in OWNER_ORDER))

    evidence.case("malformed_and_empty_outputs")
    invalids = [("text", b"", "REJECTED_EMPTY_UTF8"), ("text", b"\xff", "REJECTED_CODEC"),
                ("text", b"x" * 64, "REJECTED_CODEC")]
    invalids += [(name, b"!" + fixture_wires[name][1:], "REJECTED_PARSE")
                 for name in ("image", "audio", "video")]
    for index, (name, wire, status) in enumerate(invalids):
        record = canonicalize(name, wire, counted)
        evidence.check("invalid_status_" + str(index), record.status == status)
        evidence.check("invalid_wire_retained_" + str(index), record.wire == wire)
        evidence.keep("invalid/" + str(index) + ".wire", record.wire)

    evidence.case("outer_contracts")
    before_decode = counts["codec_decode_attempts"]
    evidence.reject("missing_named_slot", lambda: canonicalize_batch({"text": b"x"}, counted))
    oversized = dict(fixture_wires, audio=b"x" * 32769)
    evidence.reject("oversized_slot", lambda: canonicalize_batch(oversized, counted))
    evidence.reject("wrong_record_order", lambda: owner_payloads(tuple(reversed(fixture_records))))
    evidence.check("outer_rejections_precede_decode", counts["codec_decode_attempts"] == before_decode)

    evidence.case("owned_model_initializations")
    evidence.keep("rng/before_portfolio.bin", bytes(torch.get_rng_state().tolist()))
    counts["portfolio_initializations"] += 1
    portfolio = InitialStatePortfolio(3, width=12, seed=2801).double()
    evidence.keep("rng/after_portfolio.bin", bytes(torch.get_rng_state().tolist()))
    counts["media_initializations"] += 1
    media = media_source.NeuralMedia()
    counts["media_seed_initializations"] += 1
    evidence.result["details"]["original_media_initializer"] = media.initialized()
    before_projection = bytes(torch.get_rng_state().tolist())
    evidence.check("media_initializer_keeps_global_rng", before_projection.hex() == evidence.result["artifacts"]["rng/after_portfolio.bin"]["hex"])
    counts["bridge_initializations"] += 1
    bridge = MediaBridge(portfolio, media)
    evidence.result["details"]["bridge_calls"] = bridge.calls
    evidence.check("projection_restores_global_rng", bytes(torch.get_rng_state().tolist()) == before_projection)
    evidence.result["details"]["parameter_inventory"] = bridge.parameter_inventory()
    before_parameters = {name: raw_pin(tensor_bytes(p)) for name, p in bridge.named_parameters()}
    evidence.result["details"]["parameters_before"] = before_parameters
    evidence.check("fresh_parameter_gradients", all(p.grad is None for p in bridge.parameters()))

    evidence.case("fixed_path_original_heads")
    features = torch.tensor([[[.25, -.5, .75], [.1, .2, .3], [-.2, .4, .1], [.5, -.25, .2]]], dtype=torch.float64)
    observed = torch.tensor([0], dtype=torch.int64)
    evidence.keep("input/features.bin", tensor_bytes(features))
    forward = bridge.fixed_path(features, observed, (1, 2))
    evidence.keep("forward/state.bin", tensor_bytes(forward["state"]))
    evidence.keep("forward/latent64.bin", tensor_bytes(forward["latent64"]))
    evidence.keep("forward/latent32.bin", tensor_bytes(forward["latent32"]))
    wires = {}
    evidence.result["details"]["base_wire_prefix"] = wires
    represented_wires(forward, counted, wires)
    records = canonicalize_batch(wires, counted)
    retain_records(evidence, "model", records)
    evidence.check("original_seed_empty_EOS_is_retained_failure", records[0].status == "REJECTED_EMPTY_UTF8")
    evidence.check("three_nontext_media_ready", all(record.status == "READY" for record in records[1:]))
    evidence.reject("model_empty_text_blocks_owner", lambda: owner_payloads(records))

    evidence.case("unobserved_input_invariance")
    changed = features.clone()
    changed[:, 1:] = float("nan")
    evidence.keep("input/unobserved_changed.bin", tensor_bytes(changed))
    with torch.no_grad():
        hidden = bridge.fixed_path(changed, observed, (1, 2))
    hidden_wires = {}
    evidence.result["details"]["hidden_wire_prefix"] = hidden_wires
    represented_wires(hidden, counted, hidden_wires)
    hidden_records = canonicalize_batch(hidden_wires, counted)
    retain_records(evidence, "hidden", hidden_records)
    for name in CANONICAL_ORDER:
        evidence.check("hidden_target_head_invariance_" + name, torch.equal(forward["heads"][name], hidden["heads"][name]))
        evidence.check("hidden_target_wire_invariance_" + name, wires[name] == hidden_wires[name])
    evidence.check("hidden_target_state_invariance", torch.equal(forward["state"], hidden["state"]))

    evidence.case("same_graph_continuous_head_pullback")
    quality = torch.stack([media_source.soft_quality(i, forward["heads"][name], targets[i])
                           for i, name in enumerate(CANONICAL_ORDER)])
    evidence.check("bounded_surrogate_qualities", bool(torch.isfinite(quality).all()) and bool(((quality >= 0) & (quality <= 1)).all()))
    evidence.check("strict_worst_modality_for_this_pullback", int((quality == quality.min()).sum()) == 1)
    terminal = (quality.mean() + quality.min()) / 2 - 1 - 19 / 64
    ndu = 8 * terminal / (4 - terminal)
    evidence.check("declared_terminal_domain", -4 <= float(terminal.detach()) <= 0)
    evidence.keep("surrogate/quality.bin", tensor_bytes(quality))
    evidence.keep("surrogate/terminal.bin", tensor_bytes(terminal))
    evidence.keep("surrogate/ndu.bin", tensor_bytes(ndu))
    counts["backward_attempts"] += 1
    ndu.backward()
    counts["backward_completions"] += 1
    gradients = []
    evidence.result["details"]["gradients"] = gradients
    expected_gradient_names = {"portfolio.mode_embedding", "portfolio.encoders.0.weight", "portfolio.encoders.0.bias",
        "portfolio.initializer.weight", "portfolio.initializer.bias", "portfolio.rates.1.weight", "portfolio.rates.1.bias",
        "portfolio.rates.2.weight", "portfolio.rates.2.bias", "projection.weight", "projection.bias"}
    expected_gradient_names.update("media.weights.head" + str(m) + "_" + suffix for m in range(4) for suffix in ("w", "b"))
    for name, parameter in bridge.named_parameters():
        present = parameter.grad is not None
        row = {"name": name, "present": present}
        gradients.append(row)
        if present:
            gradient = parameter.grad
            raw = tensor_bytes(gradient)
            row.update(raw_pin(raw))
            row["shape"] = list(gradient.shape)
            row["nonzero_words"] = int((gradient != 0).sum())
            if not name.startswith("media."):
                evidence.keep("gradient/" + name + ".bin", raw)
            row["full_array_retained"] = not name.startswith("media.")
            evidence.check("finite_nonzero_gradient_" + name, bool(torch.isfinite(gradient).all()) and bool((gradient != 0).any()))
        evidence.check("gradient_presence_" + name, present == (name in expected_gradient_names))

    evidence.case("failure_prefix_and_no_new_model_entry")
    call_snapshot = dict(bridge.calls)
    evidence.reject("invalid_path_before_model", lambda: bridge.fixed_path(features, observed, (4,)))
    bad = {"heads": dict(forward["heads"])}
    bad["heads"]["audio"] = bad["heads"]["audio"].detach().double()
    prefix = {}
    evidence.result["details"]["faulted_wire_prefix"] = prefix
    evidence.reject("late_dtype_rejection", lambda: represented_wires(bad, counted, prefix))
    evidence.check("emitted_prefix_survives", tuple(prefix) == ("text", "image") and all(prefix[m] == wires[m] for m in prefix))
    evidence.check("rejections_do_not_reenter_model", bridge.calls == call_snapshot)

    evidence.case("fixed_counts_and_unchanged_parameters")
    expected_calls = {"encode_attempt": 2, "encode_complete": 2, "refine_attempt": 4, "refine_complete": 4,
                      "projection_attempt": 2, "projection_complete": 2, "head_attempt": 8, "head_complete": 8}
    evidence.check("exact_original_forward_counts", bridge.calls == expected_calls)
    evidence.check("exact_model_entry_counts", all(counts[k] == 1 for k in ("portfolio_initializations", "media_initializations",
                   "media_seed_initializations", "bridge_initializations", "backward_attempts", "backward_completions")))
    evidence.check("exact_codec_counts", counts["codec_emit_attempts"] == counts["codec_emit_completions"] == 14
                   and counts["codec_decode_attempts"] == 18 and counts["codec_decode_completions"] == 15)
    after_parameters = {name: raw_pin(tensor_bytes(p)) for name, p in bridge.named_parameters()}
    evidence.result["details"]["parameters_after"] = after_parameters
    evidence.check("no_parameter_update", before_parameters == after_parameters)
    evidence.check("exact_case_count", len(evidence.result["cases"]) == 9)
    evidence.result["complete"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    evidence = Evidence()
    try:
        run(evidence)
    except BaseException as error:
        evidence.result["first_error"] = {"type": type(error).__name__, "message": str(error),
                                          "traceback": traceback.format_exc()}
    for key in ("fixture_wire_prefix", "base_wire_prefix", "hidden_wire_prefix", "faulted_wire_prefix"):
        if key in evidence.result["details"]:
            evidence.result["details"][key] = {name: {**raw_pin(raw), "hex": raw.hex()}
                                               for name, raw in evidence.result["details"][key].items()}
    try:
        pin = evidence.write(arguments.output)
    except BaseException as error:
        print(json.dumps({"complete": False, "first_error": evidence.result["first_error"],
                          "publication_error": {"type": type(error).__name__, "message": str(error)},
                          "counts": evidence.result["counts"]}, sort_keys=True))
        return 1
    print(json.dumps({"complete": evidence.result["complete"], "cases": len(evidence.result["cases"]),
                      "checks": len(evidence.result["checks"]), "counts": evidence.result["counts"],
                      "result": pin}, sort_keys=True))
    return 0 if evidence.result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
