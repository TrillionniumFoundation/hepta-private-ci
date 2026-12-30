"""Offline UCI 80 image -> isolated word and timed movement -> independent readback.

Run in the repo with one BLAS thread, the pinned Hepta v9 VM on PYTHONPATH,
offline Cargo cache, and the pinned Rust sources in ROOT/codex-rs.
python3 -B tools/hcsn/grounded_stem_20261230/optical_chain_eval.py ROOT optdigits.tes

This reuses an evaluated input set. The generators and hand-built readers
share phonetic/geometric priors, so this tests the transmission of an intent,
not the intelligibility of speech or writing to people. No wave or movement
trace is saved or played. All timing is planned time, never device latency.
"""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
import argparse
import json
import os
from pathlib import Path
import struct
import tempfile

import numpy as np
import optical_cell as optic
import optical_eval
import vowel_eval
import vowel_cell
import utter_cell
import pen_cell
import pen_eval
from tools.hcsn.grounded_stem_20261230 import pen_motion_v2 as motion
from tools.hcsn.grounded_stem_20261230 import pen_motion_reader as native
from tools.hcsn.grounded_stem_20261230 import pen_motion_v2_check as check

HERE = Path(__file__).resolve().parent
MODES = (optic.MAIN, optic.SAFE, "static")
TOLERANCE = .05
PINS = {
    "optical_results.json": "5e42e4c6526287d67253dd65898a7943fd08df031cd08eb6a106541b78d890ef",
    "pen_motion.py": "af41f76829b95c6d1933e20805aad61f526cf8ff4f0c4978c67754d7131d3e76",
    "pen_motion_v2.py": "6881b92653a01eb3a0417a65c64784d536564bcd17460c4cb0daf034613b7870",
    "pen_motion_reader.py": "810d9e5266a4b53a2e6319005eee97fe86a4bd32288cb8cf8faa95976440ad21",
    "refresh.py": "70f75a556d9aef845fbc45b03785152a4dbb3cabe6826210e595b4488abc8ad3",
    "pen_motion_v2_check.py": "66dd1c2beb322d255e543b0005b25c72990b20bb948d01d9337813b97a4b80fa",
    "pen_readout.rs": "4743275c531694c68771aa4d3d5a49d6c3e169cdb589e96cc13e2177608870dc",
    "native_cell_bundle.lock": "f33106bca1d25f4542d02553f76a6bcb22c05be4b2f44c35261f3671ac95d6f9",
}
LOCKS = {
    "optical": "dcc14b2cf43561b77ed2bf57e3b8dbb8aebeba55cff4d78f40c42ead93119e4c",
    "pen": "3e4024d7eab3c6e6ae79c7f5860686276f85c5ca9d6e4f524add204cbf3df97b",
    "vowel": "c34e7b7007cf026af0423878cf62496aeb2635b33c2e121b5b6041ff6db772dc",
}


def digest(data):
    return sha256(data).hexdigest()


def validate():
    pins = {k: digest(((HERE if k.endswith(".json") else motion.HERE)/k).read_bytes())
            for k in PINS}
    if pins != PINS:
        raise ValueError("changed classifier or emitter")
    if {"optical": optical_eval.lock(), "pen": pen_eval.verify_lock(),
            "vowel": vowel_eval.lock()["vowel"]} != LOCKS:
        raise ValueError("changed freeze")
    return json.loads((HERE/"optical_results.json").read_bytes())


@lru_cache(1)
def command():
    # Retain the original control points with the previously bounded V2 clock.
    return motion.Field(motion.Command(100., 0., 80., 400., (0., 0.), 0.), previous=True)


@lru_cache(10)
def reference(digit):
    return check.reference(digit, command().command, previous=True)


def condition(tile):
    # Stable content-only assignment. The same tile in two modes gets the same
    # controls. Neither its label nor the predicted class is used.
    return int.from_bytes(sha256(tile.tobytes()).digest()[:4], "big") % 12


def emit(arg):
    digit, setting, plain = arg
    pitch = utter_cell.P["base_hz"][setting//3]
    tempo = utter_cell.P["tempo"][setting%3]
    x = utter_cell.render(digit, pitch, tempo, linear=plain)
    speech, receipt = vowel_cell.classify_edited(x)
    mode = "direct" if plain else "full"
    tray = motion.render(digit, command(), mode=mode, subdivisions=check.N)
    residual = check.compare(tray, reference(digit), command(), digit, mode)
    if not (tray.t[0] == 0 and np.all(np.diff(tray.t) > 0)):
        raise ValueError("non-monotone planned clock")
    path = float(np.linalg.norm(np.diff(tray.xy, axis=0), axis=1).sum())
    packet = native.normalize(motion.eight(tray))
    timing = (len(x)/utter_cell.FS, float(tray.t[-1]), path/command().command.speed)
    # Commit to actual arrays only in the process-local summary digest.
    h = sha256()
    for arr in (x, tray.t, tray.xy, tray.velocity, tray.acceleration, tray.down):
        h.update(np.asarray(arr, dtype="<f8").tobytes())
    h.update(bytes.fromhex(receipt["input_sha256"]))
    return (speech["edited"], speech["frozen"], speech["plain_dp_static"],
            packet, timing, residual, h.digest(), len(tray.t), len(x))


def batch(args):
    generated = [emit(a) for a in args]
    wire = b"PEN8RAW1"+struct.pack("<I", len(generated))+b"".join(row[3] for row in generated)
    pred, _ = pen_cell.run(wire)
    return [(*row, int(p), int(q)) for row, p, q in
            zip(generated, pred[pen_eval.PRIMARY], pred["dtw"], strict=True)]


def produce(images, predictions, reader, workers):
    tasks, records = [], {}
    for tag in MODES:
        indices = np.flatnonzero(predictions[tag] >= 0)
        work = [(int(predictions[tag][i]), condition(images[i]), tag == "static") for i in indices]
        records[tag] = (len(tasks), len(work))
        tasks.extend(work)
    chunks = [tasks[i:i+24] for i in range(0, len(tasks), 24)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        result = [r for chunk in pool.map(batch, chunks) for r in chunk]
    rust = reader.read([r[3] for r in result])
    packs, hashes = {}, {}
    for tag, (start, n) in records.items():
        rows = result[start:start+n]
        r = rust[start:start+n]
        pred = {key: np.array([v[col] for v in rows]) for key, col in (
            ("edited", 0), ("voice", 1), ("plain_voice", 2), ("pen", 9), ("dtw", 10))}
        pred["external_rust"] = np.array([z[0] for z in r])
        hashes[tag] = digest(b"".join(z[6] for z in rows))
        packs[tag] = (pred, timing(np.array([z[4] for z in rows])),
                      check.geometry([z[5] for z in rows]),
                      dict(episodes=n, pen_frames=sum(z[7] for z in rows),
                           audio_samples=sum(z[8] for z in rows),
                           condition_counts=np.bincount([v[1] for v in tasks[start:start+n]],
                                                        minlength=12).tolist(),
                           unique_output_digest_count=len(set(z[6] for z in rows)),
                           unique_pen_packets=len(set(z[3] for z in rows))))
    # The agreed subset is independently generated, not a copy of main.
    indices = predictions[optic.SAFE][predictions[optic.MAIN] >= 0] >= 0
    main, n1 = records[optic.MAIN]
    cautious, n2 = records[optic.SAFE]
    equal = sum(q[6] == s[6] for q, s in zip(
        (row for row, flag in zip(result[main:main+n1], indices, strict=True) if flag),
        result[cautious:cautious+n2], strict=True))
    return packs, hashes, equal


def stats(z):
    return dict(zip(("min", "mean", "median", "p95", "max"),
                    map(float, (z.min(), z.mean(), np.median(z), np.percentile(z, 95), z.max()))))


def timing(times):
    voice, movement, speed_lower_bound = times.T
    gap = abs(voice-movement)
    if np.any(movement < speed_lower_bound-1.e-8):
        raise ArithmeticError("trajectory too fast")
    # For relative onset d and signed duration difference g, the smallest
    # possible max(|d|,|d+g|) over translations is |g|/2. Chord length gives
    # a necessary lower bound even if pauses are removed at fixed speed.
    return {
        "speech_s": stats(voice), "movement_s": stats(movement),
        "same_start_end_skew_s": stats(gap),
        "common_start_end_within_tolerance": int((gap <= TOLERANCE).sum()),
        "optimal_translation_both_within_tolerance": int((gap <= 2*TOLERANCE).sum()),
        "least_possible_max_skew_s": stats(gap*.5),
        "speech_covered_if_started_together": int((movement >= voice).sum()),
        "duration_overlap_iou": stats(np.minimum(voice, movement)/np.maximum(voice, movement)),
        "chord_speed_lower_bound_s": stats(speed_lower_bound),
        "impossible_even_without_pauses_at_speed_cap":
            int((speed_lower_bound > voice+2*TOLERANCE).sum()),
    }


def pair(y, intent, a, b):
    right, good_a, good_b = (intent == y), (a == intent), (b == intent)
    agree = (a >= 0) & (a == b)
    both, truthful = good_a & good_b, (a == y) & (b == y)
    chain = right & both
    count = int(chain.sum())
    if int(truthful.sum()) != count + int((~right & truthful).sum()):
        raise ArithmeticError("inconsistent error attribution")
    return {
        "issued": len(intent), "intent_correct": int(right.sum()),
        "audio_matches_intent": int(good_a.sum()), "motion_matches_intent": int(good_b.sum()),
        "audio_matches_image": int((a == y).sum()), "motion_matches_image": int((b == y).sum()),
        "both_match_intent": int(both.sum()), "both_match_image": int(truthful.sum()),
        "agree": int(agree.sum()), "agree_wrong_image": int((agree & ~truthful).sum()),
        "agree_wrong_intent": int((agree & ~both).sum()),
        "wrong_input_repeated_faithfully": int((~right & both).sum()),
        "wrong_input_accidentally_corrected_twice": int((~right & truthful).sum()),
        "right_input_lost_audio_only": int((right & ~good_a & good_b).sum()),
        "right_input_lost_motion_only": int((right & good_a & ~good_b).sum()),
        "right_input_lost_both": int((right & ~good_a & ~good_b).sum()),
        "all_stages_correct": count,
        "all_correct_given_issued": count/len(y),
        "both_faithful_given_right_input": count/int(right.sum()) if right.any() else None,
        "truth_given_agreement": float(truthful.sum()/agree.sum()) if agree.any() else None,
        "agreements_if_audio_shifted_one_issued_event": int(((np.roll(a, 1) == b) & (b >= 0)).sum()),
    }


def assess(y, decision, pack, plain):
    pred, clock, motion_stats, counts = pack
    base = decision >= 0
    target, digit = y[base], decision[base]
    arms = {
        "edited_and_pen": ("edited", "pen"),
        "original_voice_and_pen": ("voice", "pen"),
        "edited_and_external": ("edited", "external_rust"),
        "original_voice_and_external": ("voice", "external_rust"),
        "plain_dp_static_and_dtw": ("plain_voice", "dtw"),
    }
    scores = {key: pair(target, digit, pred[a], pred[b]) for key, (a,b) in arms.items()}
    for s in scores.values():
        s["accuracy_all_images"] = s["all_stages_correct"]/len(y)
    main = "plain_dp_static_and_dtw" if plain else "edited_and_pen"
    # A symbolic latch is an upper bound on strict chain success. No waveform
    # or trajectory is claimed for the latch. It also faithfully echoes errors.
    symbolic = pair(target, digit, digit.copy(), digit.copy())
    summary = {}
    for k in ("edited_and_pen", "edited_and_external", "plain_dp_static_and_dtw"):
        p, q = [pred[tag] for tag in arms[k]]
        summary[k] = {str(i): {
            "inputs": int((y == i).sum()), "issued": int((target == i).sum()),
            "intent_right": int(((target == i) & (digit == i)).sum()),
            "all_right": int(((target == i) & (digit == i) & (p == i) & (q == i)).sum()),
            "wrong_coherence": int(((target == i) & (p == q) & (p >= 0) & (p != i)).sum())
        } for i in range(10)}
    return dict(total=len(y), suppressed=int((~base).sum()), issued=counts["episodes"],
                primary=main, reads=scores, symbolic_identity=symbolic, by_digit=summary,
                generation=counts, kinematics=motion_stats, timing=clock)


def run(root, data, workers):
    reference = validate()
    raw = data.read_bytes()
    if digest(raw) != reference["file_sha256"]:
        raise ValueError("wrong optical data")
    lines = raw.splitlines()
    x = optical_eval.pixels(lines)
    predictions, receipt = optic.run(x)
    if (any(digest(v.astype("i1").tobytes()) != reference["prediction_i8_sha256"][k]
            for k, v in predictions.items()) or receipt != reference["vm"]):
        raise ValueError("frozen input replay changed")
    with tempfile.TemporaryDirectory() as tmp:
        rust = native.Reader(root, Path(tmp))
        packs, hashes, equal = produce(x, predictions, rust, workers)
    # Images were used in the preceding study. The route never receives these labels.
    y = np.array([int(line.rsplit(b",", 1)[1]) for line in lines])
    if np.bincount(y).tolist() != optical_eval.DISTRIBUTION:
        raise ValueError("target histogram")
    results = {k: assess(y, predictions[k], pack, k == "static") for k, pack in packs.items()}
    return {
        "schema": "optical.multimodal.readback.eval.v1",
        "program_sha256": digest(Path(__file__).read_bytes()),
        "frozen": LOCKS, "prior_inputs": reference["file_sha256"],
        "reused_uci_80": True, "physical_playback_or_actions": 0,
        "timing_tolerance_seconds": TOLERANCE,
        "outputs_sha256": hashes, "repeat_cautious_identical": equal,
        "native_external_check": rust.proof,
        "interpretation": [
            "All routing uses only pixels. No fitting. This is a seen set, with no human listening test.",
            "Static arm uses static geometric image readout, linear fade, direct motion latch and plain_dp_static_and_dtw.",
            "Other arms use HCSN fades and motion with edited_and_pen. Per-arm comparisons reuse identical emitted arrays.",
            "External Rust pen verifier uses historical trained weights. It is never used to select a route.",
            "Simulated seconds, origin zero. No device, microphone, waveform file or external action.",
            "Strict success requires a correct input and two matching decodes. The denominator includes suppressed cases."
        ], "routes": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("rust_root", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    os.environ["CARGO_NET_OFFLINE"] = "true"
    print(json.dumps(run(args.rust_root, args.data, args.workers),
                     sort_keys=True, indent=2, allow_nan=False))
