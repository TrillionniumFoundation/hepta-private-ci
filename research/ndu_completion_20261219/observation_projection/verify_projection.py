"""Synthetic coordinate/serialization checks; no scientific bank is read."""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct

from projection import MODES, observed, project, self_check

HERE = Path(__file__).resolve().parent


def load(name, path, digest):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def main():
    check = self_check()
    audit = load("projection_verifier_decode", HERE.parent/"scientific_results/independent_review/audit_s32.py",
                 "108c3b898b8bd813f4cdd1b3e0a953964646a5e61187bbdfedbd415e1a7bf702")
    codec = load("projection_verifier_pack", HERE.parent/"persistent_s32/task/sources/neural_media_codecs.py",
                 "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36")
    packer = load("projection_historical_packer", HERE.parent/"continuation_runtime/epic_original_source/epic_media_windows.py",
                  "2af49e70d84bd9806bd1a181c76af956bc2f6fbd7ce275edf5686c2b04eb5adc")
    rows = []
    for m, mode, length, known in ((1, "image", 3072, 2304), (2, "audio", 16000, 8000), (3, "video", 12288, 6144)):
        values = (-32768, -32767, -1, 0, 1, 32767) if mode == "audio" else (0, 1, 127, 128, 254, 255)
        original = tuple(values[i % len(values)] for i in range(length))
        candidate = tuple(values[(i+1) % len(values)] for i in range(length))
        projected = project(mode, candidate, original, False)
        raw = struct.pack("<16000h", *projected) if mode == "audio" else bytes(projected)
        emitted = packer.pack(m, raw, codec)
        assert audit.decode(mode, emitted) == projected
        assert sum(observed(mode, i, original) for i in range(length)) == known
        rows.append({"modality": mode, "coordinates": length, "observed_coordinates": known,
                     "canonical_roundtrip_exact": True,
                     "contains_negative_pcm_endpoint": -32768 in projected if mode == "audio" else None})
    target, candidate, damaged = tuple(b"abcd"), tuple(b"bcd"), tuple(b"a_c_")
    projected = project("text", candidate, damaged, True)
    assert bytes(projected) == b"acc_"
    before, after = audit.quality("text", candidate, target), audit.quality("text", projected, target)
    assert before > after
    result = {"schema": "hepta.ndu.projection-synthetic-verification.v1", "passed": True,
              "coordinate_checks": check, "integer_roundtrips": rows,
              "text_edit_distance_counterexample": {"target": "abcd", "damaged": "a_c_",
                  "candidate": "bcd", "projected": "acc_", "quality_before": audit.pair(before),
                  "quality_after": audit.pair(after)},
              "scientific_bank_or_models_opened": False}
    (HERE/"synthetic_verification.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
