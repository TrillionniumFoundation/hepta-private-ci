"""Distinct synthetic study; normal child initializes its own tiny shared model."""
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback
import wave
import zipfile
import zlib
import random
from fractions import Fraction as F

START = time.monotonic()
OUT = Path("tiny_multimodal_originals")
OWNED = False
MODES = ("text", "image", "audio", "video")
REPORT = {"schema": "hepta.tiny-four-media-joint-ndu.v1", "complete": False,
          "synthetic_mechanism_accepted": False, "natural_model_accepted": False,
          "full_modality_foundation_accepted": False, "source_initialized_model": True,
          "external_model_or_input_refs": [], "downloaded_weights": False}


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(name, obj):
    raw = (json.dumps(obj, sort_keys=True, allow_nan=False)+"\n").encode()
    need(len(raw) <= 262144, "JSON_LIMIT")
    p = OUT/name
    with p.with_name(p.name+".preparing").open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, p)


def chunk(tag, body):
    return tag + struct.pack("<I", len(body)) + body + b"\0"*(len(body)%2)


def rgb_frame(left):
    return bytes(c for y in range(32) for x in range(32)
                 for c in ((255, 0, 0) if left <= x < left+8 and 12 <= y < 20 else (0, 0, 255)))


def write_media():
    frames = [rgb_frame(x) for x in (2, 8, 14, 20)]
    for bit in (0, 1):
        (OUT/f"{bit}.txt").write_text("A red square moves "+("right to left." if bit else "left to right."), encoding="utf-8")
        rgb = rgb_frame(20 if bit else 2)
        rows = b"".join(b"\0"+rgb[i*96:(i+1)*96] for i in range(32))
        pc = lambda t, d: struct.pack(">I", len(d))+t+d+struct.pack(">I", zlib.crc32(t+d))
        png = b"\x89PNG\r\n\x1a\n"+pc(b"IHDR", struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0))
        (OUT/f"{bit}.png").write_bytes(png+pc(b"IDAT", zlib.compress(rows, 9))+pc(b"IEND", b""))
        period = 16 if bit else 32
        pcm = b"".join(struct.pack("<h", 8192 if i%period < period//2 else -8192) for i in range(16000))
        with wave.open(str(OUT/f"{bit}.wav"), "wb") as f:
            f.setparams((1, 2, 16000, 16000, "NONE", "not compressed"))
            f.writeframes(pcm)
        avih = struct.pack("<14I", 500000, 6144, 0, 16, 4, 0, 1, 3072, 32, 32, 0, 0, 0, 0)
        strh = struct.pack("<4s4sIHHIIIIIIIIhhhh", b"vids", b"DIB ", 0, 0, 0, 0, 1, 2, 0, 4, 3072, 0xffffffff, 0, 0, 0, 32, 32)
        strf = struct.pack("<IiiHHIIiiII", 40, 32, 32, 1, 24, 0, 3072, 0, 0, 0, 0)
        hdrl = chunk(b"LIST", b"hdrl"+chunk(b"avih", avih)+chunk(b"LIST", b"strl"+chunk(b"strh", strh)+chunk(b"strf", strf)))
        chosen = frames[::-1] if bit else frames
        bgr = [bytes(f[(31-y)*96+x*3+c] for y in range(32) for x in range(32) for c in (2, 1, 0)) for f in chosen]
        movi = chunk(b"LIST", b"movi"+b"".join(chunk(b"00db", f) for f in bgr))
        idx = b"".join(struct.pack("<4sIII", b"00db", 16, 4+i*3080, 3072) for i in range(4))
        (OUT/f"{bit}.avi").write_bytes(chunk(b"RIFF", b"AVI "+hdrl+movi+chunk(b"idx1", idx)))


def riff_chunks(raw):
    at = 0
    for _ in range(64):
        if at == len(raw):
            return
        need(at+8 <= len(raw), "RIFF_HEADER")
        size = struct.unpack_from("<I", raw, at+4)[0]
        end = at+8+size
        need(end+size%2 <= len(raw), "RIFF_BOUND")
        yield raw[at:at+4], raw[at+8:end]
        at = end+size%2
    raise RuntimeError("RIFF_CHUNK_LIMIT")


def centroid(rgb):
    need(len(rgb) == 3072, "RGB_SHAPE")
    xs = [i%32 for i in range(1024) if rgb[i*3:i*3+3] == b"\xff\0\0"]
    need(len(xs) == 64, "RED_PATCH_SIZE")
    return sum(xs)/len(xs)


def decode_media():
    values, records = {}, []
    for bit in (0, 1):
        text = (OUT/f"{bit}.txt").read_text(encoding="utf-8")
        need(text.count("left") == text.count("right") == 1, "TEXT_TOKENS")
        values[("text", bit)] = 1.0 if text.index("right") < text.index("left") else -1.0
        png = (OUT/f"{bit}.png").read_bytes()
        need(png[:8] == b"\x89PNG\r\n\x1a\n", "PNG_SIGNATURE")
        at, parts = 8, []
        while at < len(png):
            n = struct.unpack_from(">I", png, at)[0]
            tag, body = png[at+4:at+8], png[at+8:at+8+n]
            need(at+12+n <= len(png) and zlib.crc32(tag+body) == struct.unpack_from(">I", png, at+8+n)[0], "PNG_CRC")
            parts.append((tag, body))
            at += 12+n
        need([x[0] for x in parts] == [b"IHDR", b"IDAT", b"IEND"] and parts[-1][1] == b"", "PNG_CHUNKS")
        need(struct.unpack(">IIBBBBB", parts[0][1]) == (32, 32, 8, 2, 0, 0, 0), "PNG_IHDR")
        rows = zlib.decompress(parts[1][1])
        need(len(rows) == 32*97 and all(rows[y*97] == 0 for y in range(32)), "PNG_FILTER")
        rgb = b"".join(rows[y*97+1:(y+1)*97] for y in range(32))
        values[("image", bit)] = (centroid(rgb)-14.5)/9
        with wave.open(str(OUT/f"{bit}.wav"), "rb") as f:
            need(f.getparams()[:4] == (1, 2, 16000, 16000) and f.getcomptype() == "NONE", "WAV_FORMAT")
            pcm = f.readframes(16001)
        need(len(pcm) == 32000, "WAV_LENGTH")
        samples = struct.unpack("<16000h", pcm)
        crossings = sum((a > 0) != (b > 0) for a, b in zip(samples, samples[1:]))
        values[("audio", bit)] = (crossings-1499)/500
        avi = (OUT/f"{bit}.avi").read_bytes()
        need(avi[:4] == b"RIFF" and avi[8:12] == b"AVI " and struct.unpack_from("<I", avi, 4)[0]+8 == len(avi), "AVI_RIFF")
        sections = list(riff_chunks(avi[12:]))
        need([x[0] for x in sections] == [b"LIST", b"LIST", b"idx1"], "AVI_SECTIONS")
        need(sections[0][1][:4] == b"hdrl" and sections[1][1][:4] == b"movi", "AVI_LIST_TYPES")
        header = list(riff_chunks(sections[0][1][4:]))
        need([x[0] for x in header] == [b"avih", b"LIST"] and header[1][1][:4] == b"strl", "AVI_HEADERS")
        h = struct.unpack("<14I", header[0][1])
        need(h == (500000, 6144, 0, 16, 4, 0, 1, 3072, 32, 32, 0, 0, 0, 0), "AVI_HEADER_VALUES")
        stream = list(riff_chunks(header[1][1][4:]))
        need([x[0] for x in stream] == [b"strh", b"strf"], "AVI_STREAM_HEADERS")
        need(struct.unpack("<4s4sIHHIIIIIIIIhhhh", stream[0][1]) == (b"vids", b"DIB ", 0, 0, 0, 0, 1, 2, 0, 4, 3072, 0xffffffff, 0, 0, 0, 32, 32), "AVI_STREAM_VALUES")
        need(struct.unpack("<IiiHHIIiiII", stream[1][1]) == (40, 32, 32, 1, 24, 0, 3072, 0, 0, 0, 0), "AVI_DIB")
        packets = list(riff_chunks(sections[1][1][4:]))
        need(len(packets) == 4 and all(t == b"00db" and len(b) == 3072 for t, b in packets), "AVI_PACKETS")
        need(sections[2][1] == b"".join(struct.pack("<4sIII", b"00db", 16, 4+i*3080, 3072) for i in range(4)), "AVI_INDEX")
        frames = [bytes(b[(31-y)*96+x*3+c] for y in range(32) for x in range(32) for c in (2, 1, 0)) for _, b in packets]
        values[("video", bit)] = (centroid(frames[0])-centroid(frames[-1]))/18
        for mode, suffix in zip(MODES, ("txt", "png", "wav", "avi")):
            raw = (OUT/f"{bit}.{suffix}").read_bytes()
            need(values[(mode, bit)] == 2*bit-1, "DECODED_FEATURE_IDENTITY")
            records.append({"modality": mode, "bit_fixture": bit, "file": f"{bit}.{suffix}", "bytes": len(raw),
                            "sha256": sha(raw), "decoded_feature": values[(mode, bit)]})
    save("media_manifest.json", {"files": records, "decoder": "frozen limited-format stdlib decoder",
                                 "synthetic_media": True, "learned_frontend": False, "zlib": zlib.ZLIB_RUNTIME_VERSION})
    return values


PATHS, PER_CELL, SEEDS = 65536, 1024, (28001, 28002, 28003, 28004)
LOW, HIGH = (F(5, 8), F(1, 4)), (F(3, 4), F(3, 4))
EPS = (F(1, 8), F(1, 16))


def enc(x):
    return [str(x.numerator), str(x.denominator)]


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def rng_record(rng):
    state = rng.getstate()
    return {"state": state, "state_sha256": sha(encoded(state)), "public_api": "Random.randrange", "internal_words": None}


def partition(w, p):
    q = w*p+(1-w)*(1-p)
    return (1-w/2)*(1-q/2)


def gradient(w, p):
    q = w*p+(1-w)*(1-p)
    return (-(1-q/2)/2-(1-w/2)*(2*p-1)/2, -(1-w/2)*(2*w-1)/2)


class FiniteCodec:
    """Exact-byte memoization of eight fully format-decoded originals; no label fallback."""
    def __init__(self, decoded):
        self.bank, self.inverse = {}, {}
        self.sent, self.received = hashlib.sha256(), hashlib.sha256()
        self.emit_calls = self.decode_calls = self.emitted_bytes = self.received_bytes = self.context_decode_calls = 0
        for mode, suffix in zip(MODES, ("txt", "png", "wav", "avi")):
            for bit in (0, 1):
                raw = (OUT/f"{bit}.{suffix}").read_bytes()
                value = int((decoded[(mode, bit)]+1)/2)
                need(value == bit, "CODEC_STRICT_ORIGINAL_IDENTITY")
                self.bank[(mode, bit)] = raw
                self.inverse[(mode, len(raw), sha(raw))] = (raw, value)

    def decode(self, mode, payload, event=None):
        entry = self.inverse.get((mode, len(payload), sha(payload)))
        need(entry is not None and payload == entry[0], "RECEIVED_MEDIA_NOT_A_STRICTLY_DECODED_ORIGINAL")
        if event is None:
            self.context_decode_calls += 1
        else:
            self.received.update(struct.pack("<IBI", event, MODES.index(mode), len(payload))+payload)
            self.decode_calls += 1
            self.received_bytes += len(payload)
        return entry[1]

    def emit(self, mode, bit, event):
        payload = bytes(bytearray(self.bank[(mode, bit)]))
        self.sent.update(struct.pack("<IBI", event, MODES.index(mode), len(payload))+payload)
        self.emit_calls += 1
        self.emitted_bytes += len(payload)
        return payload

    def receipt(self):
        return {"emit_calls": self.emit_calls, "decode_calls": self.decode_calls, "context_decode_calls": self.context_decode_calls,
                "emitted_bytes": self.emitted_bytes, "received_bytes": self.received_bytes,
                "sent_stream_sha256": self.sent.hexdigest(), "received_stream_sha256": self.received.hexdigest(),
                "per_path_full_format_parser_calls": 0, "finite_originals_fully_parsed": 8,
                "all_path_payloads_individually_archived": False}


def make_cells(codec):
    cells = []
    for bits in itertools.product((0, 1), repeat=4):
        decoded = [codec.decode(mode, codec.bank[(mode, bit)]) for mode, bit in zip(MODES, bits)]
        need(decoded == list(bits), "FOUR_INPUT_BYTE_DECODE")
        command1, external_target = sum(decoded)%2, sum(bits)%2
        for first in range(4):
            cells.append({"input_bits": list(bits), "decoded_bits": decoded, "command1": command1, "external_target": external_target,
                          "modal_pair": [MODES[first], MODES[(first+1)%4]], "counts_m1_b_m2": [0]*8, "first_path": None})
    need(len(cells)*PER_CELL == PATHS, "FROZEN_CELLS")
    return cells


def propose(params, total):
    w, p = params
    need(sum(total) == PATHS and all(type(c) is int and c >= 0 for c in total), "COMPLETE_COUNTS")
    estimate, score_table = [F(0), F(0)], []
    for i, (m1, b, m2) in enumerate(itertools.product((0, 1), repeat=3)):
        reward, k = m1+int(b == m2), m1+m2
        weight = F(1, 2**reward)
        score = (F(k)/w-F(2-k)/(1-w), F(b)/p-F(1-b)/(1-p))
        need(abs(weight*score[0]) <= 8 and abs(weight*score[1]) <= 4, "SCORE_BOUND")
        for j in range(2):
            estimate[j] += F(total[i], PATHS)*weight*score[j]
        score_table.append({"m1_b_m2": [m1, b, m2], "reward": reward, "weight": enc(weight), "weighted_scores": [enc(weight*s) for s in score]})
    candidate = tuple(min(HIGH[j], max(LOW[j], params[j]-estimate[j])) for j in range(2))
    d = tuple(candidate[j]-params[j] for j in range(2))
    margin = -sum(estimate[j]*d[j]+EPS[j]*abs(d[j])+d[j]*d[j]/2 for j in range(2))
    accepted = margin > 0
    after = candidate if accepted else params
    need(all(max(x.numerator.bit_length(), x.denominator.bit_length()) <= 4096 for x in after), "PARAMETER_BIT_CAP")
    return after, {"before": [enc(x) for x in params], "total_counts": total, "gradient_estimate": [enc(x) for x in estimate],
                   "candidate": [enc(x) for x in candidate], "displacement": [enc(x) for x in d], "margin": enc(margin),
                   "accepted": accepted, "committed": [enc(x) for x in after], "score_table": score_table}


def audit_after_commit(before, after, proposal):
    truth = gradient(*before)
    estimate = [F(*map(int, x)) for x in proposal["gradient_estimate"]]
    errors = [abs(a-b) for a, b in zip(estimate, truth)]
    event = all(error <= bound for error, bound in zip(errors, EPS))
    gain, margin = partition(*before)-partition(*after), F(*map(int, proposal["margin"]))
    ungated = tuple(F(*map(int, x)) for x in proposal["candidate"])
    return {"used_for_selection": False, "analytic_gradient": [enc(x) for x in truth], "gradient_errors": [enc(x) for x in errors],
            "error_event": event, "partition_before": enc(partition(*before)), "partition_after": enc(partition(*after)),
            "actual_gain": enc(gain), "bound_implication": not event or not proposal["accepted"] or gain >= margin,
            "accepted_step_improved": not proposal["accepted"] or gain > 0,
            "same_batch_ungated_candidate_partition": enc(partition(*ungated)), "independent_ungated_training": False}


def train(codec):
    params, log_bytes = (F(5, 8), F(1, 2)), 0
    REPORT.update(initial_parameters=[enc(x) for x in params], completed_rounds=[], pending_round=None,
                  complete_paths=0, randrange_calls_returned=0)
    with (OUT/"rounds.jsonl").open("xb", buffering=0) as log:
        for round_index, seed in enumerate(SEEDS):
            need(time.monotonic()-START < 480, "TRAIN_WALL_BUDGET")
            rng, cells = random.Random(seed), make_cells(codec)
            pending = {"round": round_index, "seed": seed, "before": [enc(x) for x in params], "cells": cells,
                       "rng_before": rng_record(rng), "incomplete_path": None, "complete_paths": 0,
                       "randrange_calls_returned": 0, "selection_fixed": False, "codec_before": codec.receipt()}
            REPORT["pending_round"] = pending
            w, p = params
            try:
                for cell_index, cell in enumerate(cells):
                    target, command1 = cell["external_target"], cell["command1"]
                    mode1, mode2 = cell["modal_pair"]
                    for sample in range(PER_CELL):
                        if sample%128 == 0:
                            need(time.monotonic()-START < 480, "PATH_WALL_BUDGET")
                        event = 2*(round_index*PATHS+pending["complete_paths"])
                        pending["incomplete_path"] = {"cell": cell_index, "sample": sample, "event": event}
                        coin1 = int(rng.randrange(w.denominator) < w.numerator)
                        pending["randrange_calls_returned"] += 1
                        payload1 = codec.emit(mode1, command1 if coin1 else 1-command1, event)
                        y1 = codec.decode(mode1, payload1, event)
                        m1 = int(y1 == command1)
                        need(m1 == coin1, "FIRST_GENERATOR_BYTE_LAW")
                        pending["incomplete_path"].update(y1_from_bytes=y1)
                        b = int(rng.randrange(p.denominator) < p.numerator)
                        pending["randrange_calls_returned"] += 1
                        command2 = 1-y1 if b else y1
                        pending["incomplete_path"].update(b=b, command2=command2)
                        coin2 = int(rng.randrange(w.denominator) < w.numerator)
                        pending["randrange_calls_returned"] += 1
                        payload2 = codec.emit(mode2, command2 if coin2 else 1-command2, event+1)
                        y2 = codec.decode(mode2, payload2, event+1)
                        m2 = int(y2 == command2)
                        need(m2 == coin2, "SECOND_GENERATOR_BYTE_LAW")
                        reward = int(y1 == target)+int(y2 != y1)
                        need(reward == m1+int(b == m2), "FIXED_EXTERNAL_REWARD")
                        cell["counts_m1_b_m2"][4*m1+2*b+m2] += 1
                        if cell["first_path"] is None:
                            cell["first_path"] = {"command1": command1, "y1": y1, "b": b, "command2": command2,
                                                  "y2": y2, "reward": reward, "payload1_sha256": sha(payload1), "payload2_sha256": sha(payload2)}
                        pending["complete_paths"] += 1
                        pending["incomplete_path"] = None
                need(pending["complete_paths"] == PATHS and pending["randrange_calls_returned"] == 3*PATHS, "ROUND_WORKLOAD")
                need(all(sum(c["counts_m1_b_m2"]) == PER_CELL for c in cells), "CELL_WORKLOAD")
                total = [sum(c["counts_m1_b_m2"][j] for c in cells) for j in range(8)]
                after, proposal = propose(params, total)
                pending.update(proposal=proposal, selection_fixed=True, rng_after=rng_record(rng), codec_after=codec.receipt())
                audit = audit_after_commit(params, after, proposal)
                need(audit["bound_implication"], "EXACT_DESCENT_IMPLICATION")
                raw = encoded({**pending, "audit_after_selection": audit})
                need(log_bytes+len(raw) <= 262144, "ROUND_LOG_LIMIT")
                log.write(raw)
                os.fsync(log.fileno())
                log_bytes += len(raw)
                REPORT["completed_rounds"].append({"round": round_index, "seed": seed, "bytes": len(raw), "sha256": sha(raw),
                    "proposal": proposal, "audit_after_selection": audit})
                REPORT["complete_paths"] += PATHS
                REPORT["randrange_calls_returned"] += 3*PATHS
                params = after
                REPORT["committed_parameters"] = [enc(x) for x in params]
                REPORT["pending_round"] = None
            finally:
                REPORT["codec_actual"] = codec.receipt()
                if REPORT["pending_round"] is not None:
                    pending["rng_at_exception"] = rng_record(rng)
    need(len(REPORT["completed_rounds"]) == 4, "FOUR_ROUNDS_REQUIRED")
    save("trained_model.json", {"model": "two shared stochastic-neuron parameters; fixed XOR frontend",
                               "omega_p": [enc(x) for x in params], "parameter_count": 2})
    return params


def static_partition(w, second_command):
    # T=0; symmetry gives the same value for T=1 with both commands flipped.
    return sum((w if y1 == 0 else 1-w)*(w if y2 == second_command else 1-w)
               *F(1, 2**(int(y1 == 0)+int(y2 != y1))) for y1, y2 in itertools.product((0, 1), repeat=2))


def comparisons(params):
    w, p = params
    z, static = partition(w, p), min(static_partition(w, 0), static_partition(w, 1))
    fee, relative_z = F(1, 64), z/static
    certified_net_gain = (1-relative_z if relative_z <= 1 else 2*(1-relative_z))-fee
    joint = [F(9, 32), F(15, 32), F(5, 32), F(3, 32)]
    reward_weights = [F(1, 2), F(1, 4), F(1, 2), F(1)]
    marginal = [(joint[0]+joint[1])*(joint[0]+joint[2]), (joint[0]+joint[1])*(joint[1]+joint[3]),
                (joint[2]+joint[3])*(joint[0]+joint[2]), (joint[2]+joint[3])*(joint[1]+joint[3])]
    true_z = sum(a*b for a, b in zip(joint, reward_weights))
    fake_z = sum(a*b for a, b in zip(marginal, reward_weights))
    need(true_z == F(110, 256) and fake_z == F(119, 256) and static_partition(F(3, 4), 1) == F(116, 256), "PREDECLARED_FACTORIZATION_COUNTEREXAMPLE")
    lower_exp8 = sum((F(8)**k)/math.factorial(k) for k in range(13))
    need(F(16)/lower_exp8 < F(3, 500), "CONCENTRATION_RATIONAL_BOUND")
    ratio = partition(F(3, 4), F(3, 4))/(1-F(3, 4)/2)**2
    need(ratio == F(11, 10), "RESTRICTED_CLASS_GAP")
    REPORT["same_generator_same_two_step_budget"] = {"omega": enc(w), "p": enc(p), "feedback_z": enc(z),
        "best_static_z": enc(static), "static_command_0_z": enc(static_partition(w, 0)),
        "static_command_1_z": enc(static_partition(w, 1)), "full_history_at_same_omega_z": enc((1-w/2)**2),
        "feedback_fee": enc(fee), "static_policy_fee": enc(F(0)), "net_ce_gain_rational_lower_bound": enc(certified_net_gain),
        "net_ce_gain_float_diagnostic": math.log2(float(static/z))-float(fee), "extra_comparator_training": False}
    REPORT["different_restricted_class_oracles_not_executed_training"] = {
        "shared_box": enc(F(55, 128)), "static_optimized_omega": enc(F(29, 64)), "omega_fixed_5_8": enc(F(253, 512)),
        "p_fixed_1_2": enc(F(15, 32)), "full_history_current_two_stage_menu": enc(F(25, 64)), "remaining_ce_gap_at_box_optimum": "log2(11/10)"}
    REPORT["factorization_counterexample"] = {"predeclared_omega_p": [enc(F(3, 4)), enc(F(3, 4))],
        "joint_00_01_10_11": [enc(x) for x in joint], "independent_same_marginals": [enc(x) for x in marginal],
        "true_z": enc(true_z), "wrong_factorized_z": enc(fake_z), "same_omega_static_z": enc(F(116, 256)), "new_experiment": False}
    REPORT["conditional_independence_failure_bound"] = {"exact": "16*exp(-8)", "strict_rational_upper": enc(F(16)/lower_exp8),
        "less_than": enc(F(3, 500)), "actual_prng_proves_independence": False}
    REPORT["synthetic_mechanism_accepted"] = (z < partition(F(5, 8), F(1, 2)) and w != F(5, 8) and p != F(1, 2)
        and certified_net_gain > 0 and all(r["audit_after_selection"]["accepted_step_improved"] for r in REPORT["completed_rounds"]))


def deadline(signum, frame):
    raise TimeoutError("FROZEN_SCIENCE_480_SECOND_DEADLINE")


def main():
    global OWNED
    os.umask(0o077)
    OUT.mkdir(mode=0o700, exist_ok=False)
    OWNED = True
    source = Path(__file__).read_bytes()
    need(len(source) <= 65536, "SOURCE_LIMIT")
    REPORT.update(source_sha256_before=sha(source), source_bytes=len(source), python=sys.version, platform=platform.platform(),
                  fixed_seeds=list(SEEDS), rounds=4, paths_per_round=PATHS, paths_per_cell=PER_CELL,
                  eta="ln(2)", epsilon=[enc(x) for x in EPS], gradient_lipschitz_bound="1",
                  generation_calls_per_path=2, learned_parameter_count=2, learned_modality_allocation=False,
                  learned_encoder=False, STOP_implemented=False, held_or_failed_rounds_may_not_be_replaced=True,
                  resource_profile_changed=False, normal_profile_required="legacy-600s-32m-v1",
                  observed_rlimits={str(k): resource.getrlimit(k) for k in (resource.RLIMIT_AS, resource.RLIMIT_CPU, resource.RLIMIT_FSIZE)})
    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, 480)
    write_media()
    features = decode_media()
    codec = FiniteCodec(features)
    params = train(codec)
    receipt = codec.receipt()
    need(receipt["emit_calls"] == receipt["decode_calls"] == 8*PATHS, "ACTUAL_OUTPUT_CODEC_CALLS")
    need(receipt["context_decode_calls"] == 256 and receipt["emitted_bytes"] == receipt["received_bytes"], "ACTUAL_CODEC_VOLUME")
    need(receipt["sent_stream_sha256"] == receipt["received_stream_sha256"], "ACTUAL_RECEIVED_STREAM_IDENTITY")
    need(REPORT["complete_paths"] == 4*PATHS and REPORT["randrange_calls_returned"] == 12*PATHS, "FINAL_SAMPLED_WORKLOAD")
    comparisons(params)
    after = Path(__file__).read_bytes()
    REPORT["source_sha256_after"] = sha(after)
    need(after == source and time.monotonic()-START <= 480, "FINAL_SOURCE_OR_TIME")
    REPORT["complete"] = True


if __name__ == "__main__":
    code = 2
    try:
        main()
        code = 0
    except BaseException as exc:
        REPORT.update(complete=False, synthetic_mechanism_accepted=False,
                      error_type=type(exc).__name__, error=str(exc), traceback=traceback.format_exc())
    finally:
        signal.signal(signal.SIGALRM, deadline)
        signal.setitimer(signal.ITIMER_REAL, 30)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        REPORT.update(cpu_user_seconds=usage.ru_utime, cpu_system_seconds=usage.ru_stime,
                      cpu_total_seconds=usage.ru_utime+usage.ru_stime, maxrss_raw=usage.ru_maxrss,
                      maxrss_bytes=usage.ru_maxrss*(1 if sys.platform == "darwin" else 1024),
                      elapsed_before_publication_seconds=time.monotonic()-START)
        try:
            need(OWNED and OUT.is_dir(), "NO_OWNED_OUTPUT_DIRECTORY")
            save("summary.json", REPORT)
            files = sorted(p for p in OUT.iterdir() if p.is_file())
            inventory = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())} for p in files}
            need(max(x["bytes"] for x in inventory.values()) <= 262144 and sum(x["bytes"] for x in inventory.values()) <= 786432, "ORIGINAL_OUTPUT_CAP")
            save("artifact_manifest.json", inventory)
            with zipfile.ZipFile("tiny_multimodal_bundle.zip", "x", compression=zipfile.ZIP_STORED) as bundle:
                for p in files+[OUT/"artifact_manifest.json"]:
                    bundle.write(p, p.name)
            raw_bundle = Path("tiny_multimodal_bundle.zip").read_bytes()
            need(len(raw_bundle) <= 1048576 and time.monotonic()-START <= 510, "FINAL_PUBLICATION_BUDGET")
            receipt = {"schema": "hepta.tiny-multimodal-worker-receipt.v1", "exit_code": code, "complete": REPORT["complete"],
                       "synthetic_mechanism_accepted": REPORT["synthetic_mechanism_accepted"], "natural_model_accepted": False,
                       "bundle_bytes": len(raw_bundle), "bundle_sha256": sha(raw_bundle), "elapsed_seconds": time.monotonic()-START}
            with Path("tiny_multimodal_receipt.json").open("x") as f:
                json.dump(receipt, f, sort_keys=True, allow_nan=False)
                f.write("\n")
        except BaseException as exc:
            code = 2
            print(json.dumps({"publication_error": type(exc).__name__, "detail": str(exc), "raw_outputs_preserved": True}))
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps({"exit_code": code, "complete": code == 0 and REPORT["complete"],
                          "synthetic_mechanism_accepted": code == 0 and REPORT["synthetic_mechanism_accepted"]}))
    raise SystemExit(code)
