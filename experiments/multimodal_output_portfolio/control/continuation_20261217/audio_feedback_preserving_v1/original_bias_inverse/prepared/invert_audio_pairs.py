"""Bounded F32 audio-bias inverse queries over an already fixed training menu.

This is an experimental model-query algorithm, not a data-only checker.
No claim of floating-point monotonicity or exhaustive infeasibility is made.
The caller must bind the model, saved states, PCM, targets and normal resources.
"""
import math
import struct
import time

import torch

N_AUDIO = 16000
N_OCCURRENCES = 152
MAX_PAIRS = 64
MAX_LEVELS = 11
LOW_KEY = 0x3f7fffff  # ordered F32 key for -4
HIGH_KEY = 0xc0800000  # ordered F32 key for +4
MAX_HEAD_CALLS = (MAX_LEVELS * 34 + 2) * N_OCCURRENCES


def need(value, message):
    if not value:
        raise ValueError(message)


def f32_from_key(key):
    need(type(key) is int and LOW_KEY <= key <= HIGH_KEY, "bounded F32 key")
    bits = (key ^ 0x80000000) if key & 0x80000000 else (~key & 0xffffffff)
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def bits_of(value):
    return struct.pack("<f", float(value)).hex()


def same_bin(i, j):
    return any(N_AUDIO*k//15 <= i < j < N_AUDIO*(k+1)//15 for k in range(15))


@torch.no_grad()
def invert_audio_pairs(model, occurrences, baseline_pcm, pairs, *, absolute_deadline):
    """Leave one fully checked proposal in model.head2_b, restoring on any failure.

    occurrences: fixed list of 152 (h16-F32-CPU, innovation) pairs.
    baseline_pcm: 152x16000 int32 CPU tensor from pinned original WAVs.
    pairs: at most 64 disjoint dictionaries {i, j, sign, d}; d <= 1024.
    A returned empty found_pairs list is not a proof that another edit cannot work.
    No target, development sample, initializer, autograd or random draw is used here.
    """
    start = time.monotonic()
    need(type(absolute_deadline) in (int, float) and math.isfinite(absolute_deadline)
         and start < absolute_deadline <= start + 576, "bounded active deadline")
    need(type(occurrences) is list and len(occurrences) == N_OCCURRENCES,
         "exact saved occurrence domain")
    for h, sigma in occurrences:
        need(type(sigma) is int and sigma in (-1, 0, 1)
             and h.dtype == torch.float32 and h.device.type == "cpu"
             and tuple(h.shape) == (16,) and bool(torch.isfinite(h).all()),
             "fixed F32 states and innovations")
    need(baseline_pcm.dtype == torch.int32 and baseline_pcm.device.type == "cpu"
         and tuple(baseline_pcm.shape) == (N_OCCURRENCES, N_AUDIO)
         and bool(((baseline_pcm >= -32767) & (baseline_pcm <= 32767)).all()),
         "old head reachable PCM range")
    need(type(pairs) is list and len(pairs) <= MAX_PAIRS, "bounded fixed menu")
    used = set()
    for p in pairs:
        need(type(p) is dict and set(p) == {"i", "j", "sign", "d"}
             and all(type(p[k]) is int for k in p)
             and p["sign"] in (-1, 1) and 1 <= p["d"] <= 1024
             and same_bin(p["i"], p["j"])
             and p["i"] not in used and p["j"] not in used,
             "disjoint fixed same-bin pairs")
        used.update((p["i"], p["j"]))
    bias = model.weights["head2_b"]
    need(bias.dtype == torch.float32 and bias.device.type == "cpu"
         and tuple(bias.shape) == (N_AUDIO,) and bool(torch.isfinite(bias).all())
         and bool((bias.abs() <= 4).all()), "fixed finite bounded audio bias")
    original = bias.detach().clone()
    originals = baseline_pcm.tolist()
    head_calls = 0
    attempts = []
    found = {}
    attempted_amplitudes = [set() for _ in pairs]
    succeeded = False

    def deadline():
        need(time.monotonic() < absolute_deadline, "inverse-query deadline")
        need(head_calls < MAX_HEAD_CALLS, "inverse-query finite head-call budget")

    def evaluate(coordinates=None):
        nonlocal head_calls
        rows = []
        index = None if coordinates is None else torch.tensor(coordinates, dtype=torch.int64)
        for h, sigma in occurrences:
            deadline()
            raw = model.head(h, 2, sigma)
            head_calls += 1
            need(raw.dtype == torch.float32 and raw.device.type == "cpu"
                 and tuple(raw.shape) == (N_AUDIO,), "original full F32 audio head")
            selected = raw if index is None else raw.index_select(0, index)
            need(bool(torch.isfinite(selected).all()) and bool((selected.abs() <= 1).all()),
                 "bounded queried head words")
            # Same Python represented-double multiplication and round as codec.emit.
            rows.append([int(round(32767 * v)) for v in selected.tolist()])
        return rows

    def set_queries(coordinates, values):
        bias.copy_(original)
        if coordinates:
            bias.index_copy_(0, torch.tensor(coordinates, dtype=torch.int64),
                             torch.tensor(values, dtype=torch.float32))

    try:
        need(evaluate() == originals, "all baseline heads reproduce saved audio PCM")
        for level in range(MAX_LEVELS):
            plan = []
            for pi, p in enumerate(pairs):
                if pi in found:
                    continue
                d = max(1, p["d"] >> level)
                if d in attempted_amplitudes[pi]:
                    continue
                attempted_amplitudes[pi].add(d)
                plan.append((pi, p, d))
            if not plan:
                continue
            coordinates = [p[k] for _, p, _ in plan for k in ("i", "j")]
            shifts = [delta for _, p, d in plan for delta in (p["sign"]*d, -p["sign"]*d)]
            targets = [[row[j]+delta for j, delta in zip(coordinates, shifts)]
                       for row in originals]
            need(all(-32767 <= q <= 32767 for row in targets for q in row),
                 "all original occurrence targets are unclipped")
            set_queries(coordinates, [4.0]*len(coordinates))
            upper_rows = evaluate(coordinates)
            has_upper = [all(row[j] >= target[j] for row, target in zip(upper_rows, targets))
                         for j in range(len(coordinates))]
            left = [LOW_KEY-1]*len(coordinates)
            right = [HIGH_KEY]*len(coordinates)
            queries = 1
            for _ in range(32):
                active = [j for j in range(len(coordinates))
                          if has_upper[j] and right[j]-left[j] > 1]
                if not active:
                    break
                mid = [(left[j]+right[j])//2 for j in active]
                probe_coordinates = [coordinates[j] for j in active]
                set_queries(probe_coordinates, [f32_from_key(k) for k in mid])
                probe = evaluate(probe_coordinates)
                queries += 1
                for ci, j in enumerate(active):
                    predicate = all(row[ci] >= target[j] for row, target in zip(probe, targets))
                    if predicate:
                        right[j] = mid[ci]
                    else:
                        left[j] = mid[ci]
            need(all(not has_upper[j] or right[j]-left[j] == 1
                     for j in range(len(coordinates))), "finite key narrowing finished")
            keys = [right[j] if has_upper[j] else HIGH_KEY for j in range(len(coordinates))]
            values = [f32_from_key(k) for k in keys]
            set_queries(coordinates, values)
            actual = evaluate(coordinates)
            queries += 1
            exact = [has_upper[j] and all(row[j] == target[j]
                     for row, target in zip(actual, targets)) for j in range(len(coordinates))]
            for local, (pi, p, d) in enumerate(plan):
                j = 2*local
                passed = exact[j] and exact[j+1]
                record = {"pair_index": pi, "level": level, "d": d,
                          "coordinate_keys": keys[j:j+2],
                          "bias_f32_le_hex": [bits_of(v) for v in values[j:j+2]],
                          "upper_predicate_found": has_upper[j:j+2],
                          "all152_exact_coordinate_matches": exact[j:j+2],
                          "complete_pair_found": passed,
                          "shared_level_head_query_batches": queries}
                attempts.append(record)
                if passed:
                    found[pi] = {**p, "d": d, "bias_values": values[j:j+2],
                                 "bias_f32_le_hex": record["bias_f32_le_hex"],
                                 "level": level}
            bias.copy_(original)
        bias.copy_(original)
        z = [0]*N_AUDIO
        for pi in sorted(found):
            p = found[pi]
            bias[p["i"]] = p["bias_values"][0]
            bias[p["j"]] = p["bias_values"][1]
            z[p["i"]] = p["sign"]*p["d"]
            z[p["j"]] = -p["sign"]*p["d"]
        final_pcm = evaluate()
        need(all(a == q+shift for actual, old in zip(final_pcm, originals)
                 for a, q, shift in zip(actual, old, z)),
             "all 152x16000 PCM words equal exactly old plus the shared residual")
        need(all(sum(z[N_AUDIO*k//15:N_AUDIO*(k+1)//15]) == 0 for k in range(15)),
             "all fifteen integer feedback sums exactly unchanged")
        untouched = torch.ones(N_AUDIO, dtype=torch.bool)
        for pi in found:
            untouched[pairs[pi]["i"]] = False
            untouched[pairs[pi]["j"]] = False
        need(torch.equal(bias[untouched].view(torch.int32),
                         original[untouched].view(torch.int32)),
             "all nonselected audio bias words unchanged")
        need(bool(torch.isfinite(bias).all()) and bool((bias.abs() <= 4).all()),
             "final bounded F32 audio bias")
        succeeded = True
        return {"schema": "hepta.audio-bias.inverse-quantization-query.v1",
                "menu_pairs": len(pairs), "maximum_levels": MAX_LEVELS,
                "actual_head_calls": head_calls, "head_call_cap": MAX_HEAD_CALLS,
                "attempts": attempts, "found_pairs": [found[i] for i in sorted(found)],
                "residual_pcm": z, "all_2432000_PCM_words_checked": True,
                "all_feedback_integer_sums_zero": True,
                "nonselected_audio_bias_words_unchanged": True,
                "float_backend_monotonicity_proved": False,
                "exhaustive_infeasibility_claimed": False,
                "full_tree_or_CE_acceptance_performed_here": False,
                "BP_or_autograd_executed": False,
                "wall_seconds": time.monotonic()-start}
    finally:
        if not succeeded:
            bias.copy_(original)
