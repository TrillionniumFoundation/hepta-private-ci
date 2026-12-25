"""NumPy/stdlib evidence math, reusing the SHA-bound independent verifier.

No execution helper, tokenizer, optimizer or model module is imported.
"""
import hashlib
from pathlib import Path
import re
import types
import numpy as np

CORE_SHA = "cfe4274167cd55ade14ce833f651ff588f33280633919c246ecd0bed73d0847b"
CORE_PATH = Path(__file__).resolve().parents[2]/"fresh64/verify_actual_results.py"
raw = CORE_PATH.read_bytes()
if hashlib.sha256(raw).hexdigest() != CORE_SHA:
    raise ValueError("independent mathematical core changed")
core = types.ModuleType("fixed_independent_actual_math")
core.__file__ = str(CORE_PATH)
exec(compile(raw, str(CORE_PATH), "exec"), core.__dict__)

PANELS = {"teacher": 33, "protection": 16, "calibration": 64,
          "transfer": 32, "fresh64": 64, "next64": 64}
QUALITY = tuple(name for name in PANELS if name != "teacher")


def statistics(review, parent, panel, writable):
    result = {key: parent[panel+"_"+key] for key in core.STAT_KEYS}
    n = PANELS[panel]
    for key, value in result.items():
        shape = (n, 128) if key == "hidden" else (n, len(writable)) if key == "selected_logits" else (n,)
        dtype = "float32" if key in {"hidden", "selected_logits", "label_logits", "frozen_max_logit"} else (
            "int64" if key in {"labels", "frozen_top1_token"} else "float64")
        if not review.check("parent."+panel+"."+key+".schema", value.shape == shape and value.dtype == np.dtype(dtype)):
            raise ValueError("parent sufficient-statistic schema differs")
    review.check("parent."+panel+".labels", np.all((result["labels"] >= 0) & (result["labels"] < 50304)))
    winners = result["frozen_top1_token"]
    review.check("parent."+panel+".frozen_winners", np.all((winners >= 0) & (winners < 50304))
                 and not np.isin(winners, writable).any())
    local = {int(token): j for j, token in enumerate(writable)}
    for i, label in enumerate(result["labels"]):
        valid = (result["label_logits"][i] == result["selected_logits"][i, local[int(label)]]) if int(label) in local else (
            result["label_logits"][i] <= result["frozen_max_logit"][i])
        review.check("parent."+panel+".true_label."+str(i), valid)
    measured, geometry = core.compact_metrics(result, result["selected_logits"], writable)
    review.numerical("parent."+panel+".partition", geometry["old_partition"], result["log_partition"])
    return result, measured


def counts(greedy_length):
    """Pinned teacher prefixes, 16-row quality batches and early-stop greedy."""
    rows = sum(PANELS[name] for name in QUALITY)
    batches = sum((PANELS[name]+15)//16 for name in QUALITY)
    teacher = PANELS["teacher"]
    calls = teacher+int(greedy_length)+batches
    prompts = teacher+int(greedy_length)+rows
    tokens = teacher*128+teacher*(teacher-1)//2+rows*128
    tokens += int(greedy_length)*128+int(greedy_length)*(int(greedy_length)-1)//2
    return {name+suffix: value for name, value in (
        ("backbone_calls", calls), ("head_calls", calls), ("prompts", prompts), ("input_tokens", tokens))
        for suffix in ("", "_started")}


def prediction_check(review, name, stats, effective, actual_selected, writable, recorded):
    old = stats["selected_logits"].astype(float)
    shift = stats["hidden"].astype(float)@effective
    predicted = old+shift
    partition = core.logsumexp_rows(np.column_stack((predicted, stats["frozen_logmass"])))
    position = {int(token): i for i, token in enumerate(writable)}
    label_shift = np.array([shift[i, position[int(y)]] if int(y) in position else 0.
                            for i, y in enumerate(stats["labels"])])
    delta = partition-stats["log_partition"]-label_shift
    kl = partition-stats["log_partition"]-np.sum(np.exp(old-stats["log_partition"][:, None])*shift, axis=1)
    error = actual_selected.astype(float)-predicted
    expected = dict(max_abs_actual_minus_prediction=float(np.abs(error).max()),
        rms_actual_minus_prediction=float(np.sqrt(np.mean(error**2))),
        predicted_nll_changes=delta.tolist(), predicted_mean_nll_change=float(delta.mean()),
        predicted_forward_kl=kl.tolist(),
        max_abs_observed_shift_minus_prediction=float(np.abs(actual_selected.astype(float)-old-shift).max()))
    review.metrics(name+".cached_prediction", expected, recorded)
    claimed = recorded.get("effective_update_prediction_sha256", "")
    review.check(name+".prediction_digest_format", bool(re.fullmatch("[0-9a-f]{64}", claimed)))
    return dict(recomputed_sha256=core.array_identity(predicted)["sha256"], recorded_sha256=claimed,
                exact_digest_matches=core.array_identity(predicted)["sha256"] == claimed,
                digest_is_diagnostic_only="Different F64 BLAS reduction orders can change bytes; numerical quantities are checked.")


def observation(review, name, panel, arm, arrays, stats, writable, effective):
    key = name+"."+panel
    compact, full_key = panel+"_writable_logits", panel+"_full_logits"
    if not review.check(key+".one_encoding", (compact in arrays) != (full_key in arrays)):
        raise ValueError("missing or ambiguous actual logit evidence")
    encoding = arm["encoding"][panel]
    review.check(key+".full_identity_link", encoding["actual_full"] == arm["metrics"][panel]["full_logits"])
    full = arrays.get(full_key)
    if full is None:
        selected = arrays[compact]
        review.check(key+".frozen_reconstruction_record", encoding["exact_reconstruction"] is True
                     and encoding["actual_full"] == encoding["reconstructed"])
        metrics, _ = core.compact_metrics(stats, selected, writable)
    else:
        review.check(key+".full_shape", full.shape == (PANELS[panel], 50304) and full.dtype == np.float32)
        review.check(key+".full_identity", core.array_identity(full) == encoding["actual_full"])
        review.check(key+".frozen_failure_retained", encoding["exact_reconstruction"] is False)
        selected = full[:, writable]
        metrics = core.full_metrics_partial(stats, full, writable)
        review.limitations.append(key+": frozen logits changed; parent sketch cannot reconstruct full KL/drift. NLL/top1 and writable risk remain checked.")
    review.check(key+".selected_shape", selected.shape == (PANELS[panel], len(writable)) and selected.dtype == np.float32)
    review.metrics(key+".metrics", metrics, arm["metrics"][panel])
    changed = arrays.get(panel+"_changed_hidden")
    flag = arm["feature_identity"][panel]
    review.check(key+".feature_record", flag is True if changed is None else
                 flag is False and not core.same_words(changed, stats["hidden"]))
    prediction = prediction_check(review, key, stats, effective, selected, writable, arm["cached_predictions"][panel])
    return metrics, selected, full, prediction
