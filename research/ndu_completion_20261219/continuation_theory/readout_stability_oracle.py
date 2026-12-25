"""Exact small checks of stability constants and one synthetic UTF-8 prefix."""
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def choose(scores):
    return min(range(len(scores)), key=lambda index: (-scores[index], index))


def main():
    lam, scale, w, x = F(3, 7), F(11, 5), F(2, 3), F(-5, 2)
    gap = lam*w*w/scale
    assert w*w/scale == gap/lam
    assert (x*w)**2 == x*x*scale*gap/lam
    assert (F(1)-F(-1))**2 == 4
    margin_examples = []
    for margin, same in ((F(3, 2), False), (F(2), False), (F(5, 2), True)):
        before, after = (F(0), margin), (F(1), margin-1)
        actual = choose(before) == choose(after)
        assert actual is same
        margin_examples.append({"reference_margin": pair(margin), "sup_error": ["1", "1"],
                                "same_argmax": actual, "tie_rule": "smallest token id"})
    reference = F(5, 4)
    threshold_distance = abs(reference-F(3, 2))
    assert threshold_distance == F(1, 4)
    assert round(reference) != round(reference+F(1, 4))
    assert round(reference) == round(reference+F(1, 8))
    epsilon = F(1, 1024)
    rgb_scale, audio_scale = F(255, 2), F(32767)
    assert rgb_scale*(epsilon+1)-rgb_scale == rgb_scale*epsilon
    assert audio_scale*epsilon == F(32767, 1024)
    grid = (F(-2), F(-1), F(-1, 2), F(0), F(1, 2), F(1), F(2))
    clip = lambda value: max(F(-1), min(F(1), value))
    for a in grid:
        for b in grid:
            assert abs(clip(a)-clip(b)) <= abs(a-b)
    codec_path = HERE.parent/"persistent_s32/task/sources/neural_media_codecs.py"
    raw = codec_path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"
    spec = importlib.util.spec_from_file_location("stability_frozen_utf8_codec", codec_path)
    codec = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(codec)
    preferred = [195, 169, 256]+[256]*61
    reference_rows, changed_rows = [], []
    for token in preferred:
        row = [0.0]*257; row[token] = 4.0
        changed = [1.0]*257; changed[token] = 3.0
        reference_rows.append(row); changed_rows.append(changed)
    original_tokens = codec.utf8_tokens(reference_rows)
    changed_tokens = codec.utf8_tokens(changed_rows)
    assert original_tokens == changed_tokens
    assert codec.emit(0, original_tokens) == bytes([195, 169])
    state = (0, 0, 0)
    visited = []
    for position, token in enumerate(preferred[:3]):
        allowed = codec.utf8_allowed(position, state)
        assert token in allowed
        margin = reference_rows[position][token]-max(reference_rows[position][j] for j in allowed if j != token)
        assert margin == 4 > 2
        visited.append({"position": position, "allowed_count": len(allowed), "chosen_token": token,
                        "margin": margin, "score_sup_error": 1.0})
        if token != 256:
            state = codec.utf8_step(state, token)
    result = {"schema": "hepta.ndu.readout-stability-constant-oracle.v1", "passed": True,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "strong_convexity_tight_example": {"lambda": pair(lam), "scale": pair(scale),
                    "parameter": pair(w), "input": pair(x), "gap": pair(gap),
                    "squared_prediction_error": pair((x*w)**2), "bound_is_equality": True},
              "argmax_margin_examples": margin_examples,
              "rounding_threshold_example": {"reference": pair(reference), "distance": pair(threshold_distance),
                    "equal_distance_can_change_ties_even": True, "strictly_smaller_error_stable": True},
              "quantizer_scales": {"rgb_and_video": pair(rgb_scale), "pcm": pair(audio_scale)},
              "clip_pairs_checked": len(grid)**2, "utf8_prefix_checks": visited,
              "utf8_payload_hex": bytes([195, 169]).hex(), "eos_stable": True,
              "scientific_bank_models_or_outputs_opened": False, "training_calls": 0,
              "strict_training_gap_bound_verified": False}
    (HERE/"readout_stability_oracle_results.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"passed": True, "clip_pairs_checked": len(grid)**2, "utf8_visited_rows": len(visited)}, sort_keys=True))


if __name__ == "__main__":
    main()
