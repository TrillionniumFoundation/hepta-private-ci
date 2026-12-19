"""Bounded exact-only F32 realization of one already frozen audio residual.

This is a scientific model-query algorithm, not a saved-data checker.
All 64 original amplitudes must be realized together. There is no attenuation,
pair omission, retry, target-driven selection or claim of infeasibility.
The caller binds original model/runtime identities, states, PCM and resources.
"""
import math
import struct
import time

import torch

N_AUDIO = 16000
N_OCCURRENCES = 152
EXACT_PAIRS = 64
LOW_KEY = 0x3f7fffff  # ordered F32 key for -4
HIGH_KEY = 0xc0800000  # ordered F32 key for +4
MAX_HEAD_CALLS = 36 * N_OCCURRENCES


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
def realize_audio_pairs_exact(model, occurrences, baseline_pcm, pairs, *,
                             absolute_deadline, progress):
    """Install exactly one full proposal or restore every original audio bias.

    occurrences: 152 pinned (public pre-innovation h16-F32-CPU, sigma) pairs.
    baseline_pcm: 152x16000 int32 CPU words from the current 677d originals.
    pairs: exactly 64 fixed disjoint {i,j,sign,d}, preserving every amplitude.
    progress: initially empty caller-owned dict, including exception prefixes.
    Normal nonrealization returns UNKNOWN with all head2_b words restored.
    An exception propagates after the same restoration; no partial is adopted.
    """
    start = time.monotonic()
    need(type(progress) is dict and not progress, "new caller-owned progress record")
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
    need(type(pairs) is list and len(pairs) == EXACT_PAIRS, "entire frozen 64-pair residual")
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
    coordinates = [p[k] for p in pairs for k in ("i", "j")]
    shifts = [delta for p in pairs for delta in (p["sign"]*p["d"], -p["sign"]*p["d"])]
    z = [0]*N_AUDIO
    for j, delta in zip(coordinates, shifts):
        z[j] = delta
    targets = [[row[j]+delta for j, delta in zip(coordinates, shifts)]
               for row in originals]
    need(all(-32767 <= q <= 32767 for row in targets for q in row),
         "all original occurrence targets are unclipped")
    succeeded = False
    progress.update(schema="hepta.audio-bias.exact-full-residual-query.v1",
                    status="RUNNING", applied=False, adoption=False,
                    menu_pairs=EXACT_PAIRS, amplitude_levels=1,
                    head_call_cap=MAX_HEAD_CALLS, head_attempts=0, head_returns=0,
                    query_batches_started=0, query_batches_completed=0,
                    quantized_words=0, search_trace=[], pair_checks=[],
                    requested_pairs=[dict(p) for p in pairs],
                    all_baseline_PCM_reproduced=False,
                    all_64_pairs_exact=False, all_2432000_PCM_words_checked=False,
                    all_feedback_integer_sums_zero=False,
                    nonselected_audio_bias_words_unchanged=False,
                    bias_restored_on_return_or_exception=False,
                    float_backend_monotonicity_proved=False,
                    exhaustive_infeasibility_claimed=False,
                    full_tree_or_CE_acceptance_performed_here=False,
                    parameter_R8_enforced=False, BP_or_autograd_executed=False)

    def clock():
        need(time.monotonic() < absolute_deadline, "exact inverse-query deadline")

    def evaluate(stage, selected_coordinates=None):
        progress["active_stage"] = stage
        progress["query_batches_started"] += 1
        rows = []
        index = None if selected_coordinates is None else torch.tensor(selected_coordinates, dtype=torch.int64)
        for h, sigma in occurrences:
            clock()
            need(progress["head_attempts"] < MAX_HEAD_CALLS, "finite head-attempt budget")
            progress["head_attempts"] += 1
            raw = model.head(h, 2, sigma)
            progress["head_returns"] += 1
            need(raw.dtype == torch.float32 and raw.device.type == "cpu"
                 and tuple(raw.shape) == (N_AUDIO,), "original full F32 audio head")
            selected = raw if index is None else raw.index_select(0, index)
            need(bool(torch.isfinite(selected).all()) and bool((selected.abs() <= 1).all()),
                 "bounded queried head words")
            # Original codec multiplication and rounding, without importing codec.
            row = [int(round(32767 * v)) for v in selected.tolist()]
            progress["quantized_words"] += len(row)
            rows.append(row)
        progress["query_batches_completed"] += 1
        progress["last_complete_stage"] = stage
        return rows

    def set_queries(selected_coordinates, values):
        bias.copy_(original)
        bias.index_copy_(0, torch.tensor(selected_coordinates, dtype=torch.int64),
                         torch.tensor(values, dtype=torch.float32))

    try:
        need(evaluate("baseline_full_PCM") == originals,
             "all baseline heads reproduce saved current audio PCM")
        progress["all_baseline_PCM_reproduced"] = True
        set_queries(coordinates, [4.0]*len(coordinates))
        upper_rows = evaluate("upper_endpoint", coordinates)
        has_upper = [all(row[j] >= target[j] for row, target in zip(upper_rows, targets))
                     for j in range(len(coordinates))]
        progress["upper_predicate_found"] = list(has_upper)
        left = [LOW_KEY-1]*len(coordinates)
        right = [HIGH_KEY]*len(coordinates)
        for iteration in range(32):
            active = [j for j in range(len(coordinates))
                      if has_upper[j] and right[j]-left[j] > 1]
            if not active:
                break
            mid = [(left[j]+right[j])//2 for j in active]
            probe_coordinates = [coordinates[j] for j in active]
            set_queries(probe_coordinates, [f32_from_key(k) for k in mid])
            probe = evaluate("ordered_key_%02d" % iteration, probe_coordinates)
            predicates = []
            for ci, j in enumerate(active):
                predicate = all(row[ci] >= target[j] for row, target in zip(probe, targets))
                predicates.append(predicate)
                if predicate:
                    right[j] = mid[ci]
                else:
                    left[j] = mid[ci]
            progress["search_trace"].append({"iteration":iteration,
                "coordinate_indices":active, "mid_keys":mid, "predicates":predicates})
        need(all(not has_upper[j] or right[j]-left[j] == 1
                 for j in range(len(coordinates))), "finite key narrowing finished")
        keys = [right[j] if has_upper[j] else HIGH_KEY for j in range(len(coordinates))]
        values = [f32_from_key(k) for k in keys]
        set_queries(coordinates, values)
        actual = evaluate("all_requested_coordinate_words", coordinates)
        exact = [has_upper[j] and all(row[j] == target[j]
                 for row, target in zip(actual, targets)) for j in range(len(coordinates))]
        for pi, p in enumerate(pairs):
            j=2*pi
            progress["pair_checks"].append({"pair_index":pi, **p,
                "coordinate_keys":keys[j:j+2],
                "bias_f32_le_hex":[bits_of(v) for v in values[j:j+2]],
                "upper_predicate_found":has_upper[j:j+2],
                "all152_exact_coordinate_matches":exact[j:j+2],
                "complete_pair_found":exact[j] and exact[j+1]})
        progress["all_64_pairs_exact"] = all(exact)
        if not all(exact):
            progress.update(status="UNKNOWN_EXACT_MENU_NOT_REALIZED",
                            rejected_pair_indices=[r["pair_index"] for r in progress["pair_checks"]
                                                   if not r["complete_pair_found"]])
            return progress
        final_pcm = evaluate("final_full_PCM")
        mismatch_words = sum(a != q+shift for actual_row, old in zip(final_pcm, originals)
                             for a, q, shift in zip(actual_row, old, z))
        full_match = mismatch_words == 0
        progress["all_2432000_PCM_words_checked"] = True
        progress["all_2432000_PCM_words_equal_requested"] = full_match
        progress["full_PCM_mismatch_words"] = mismatch_words
        if not full_match:
            progress["status"] = "UNKNOWN_FULL_PCM_MISMATCH"
            return progress
        need(all(sum(z[N_AUDIO*k//15:N_AUDIO*(k+1)//15]) == 0 for k in range(15)),
             "all fifteen integer feedback sums exactly unchanged")
        untouched = torch.ones(N_AUDIO, dtype=torch.bool)
        untouched[torch.tensor(coordinates, dtype=torch.int64)] = False
        need(torch.equal(bias[untouched].view(torch.int32),
                         original[untouched].view(torch.int32)),
             "all zero-residual audio bias words unchanged")
        need(bool(torch.isfinite(bias).all()) and bool((bias.abs() <= 4).all()),
             "final bounded F32 audio bias")
        clock()
        progress.update(status="EXACT_FULL_RESIDUAL_REALIZED", applied=True,
                        residual_pcm=z, all_feedback_integer_sums_zero=True,
                        nonselected_audio_bias_words_unchanged=True)
        succeeded = True
        return progress
    except BaseException as exc:
        progress.update(status="UNKNOWN_EXCEPTION", applied=False,
                        failure_stage=progress.get("active_stage"),
                        exception_type=type(exc).__name__[:128], exception_message=str(exc)[:1024])
        raise
    finally:
        if not succeeded:
            bias.copy_(original)
            restored=torch.equal(bias.view(torch.int32),original.view(torch.int32))
            progress["bias_restored_on_return_or_exception"] = restored
            need(restored, "complete rollback of all audio bias words")
        progress["active_stage"] = None
        progress["wall_seconds"] = time.monotonic()-start
