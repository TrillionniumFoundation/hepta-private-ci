"""Frozen old panels and a single unreplaced third panel after candidate freeze."""
import hashlib
from pathlib import Path
import numpy as np


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def checked(values, shape):
    result = np.asarray(values)
    if result.dtype != np.int64 or result.shape != shape:
        raise ValueError("integer token shape changed")
    if np.any(result < 0) or np.any(result >= 50304):
        raise ValueError("token outside pinned vocabulary")
    return result.copy()


def derive_inputs(study, corpus_path, tokenizer_path, protocol):
    from tokenizers import Tokenizer
    with np.load(study/"fresh64/data/OLD_INPUTS.npz", allow_pickle=False) as a:
        protection = checked(a["protection_contexts"], (16, 128))
        protection_y = checked(a["protection_labels"], (16,))
        calibration = checked(a["holdout_contexts"], (64, 128))
        calibration_y = checked(a["holdout_labels"], (64,))
        prompts = [checked(a[f"case_{i:02d}_prompt"], (128,)) for i in range(10)]
        prompt = prompts[3].copy()
        targets = checked(a["case_03_target"], (33,))
    with np.load(study/"fresh64/data/OLD_TRANSFER_INPUTS.npz", allow_pickle=False) as a:
        transfer, transfer_y = checked(a["contexts"], (32, 128)), checked(a["labels"], (32,))
    with np.load(study/"fresh64/actual_v1/PARENT_STATISTICS.npz", allow_pickle=False) as a:
        first, first_y = checked(a["fresh64_contexts"], (64, 128)), checked(a["fresh64_labels"], (64,))
        if not np.array_equal(prompt, a["prompt"]) or not np.array_equal(targets, a["targets"]):
            raise ValueError("teacher input disagrees with frozen fit source")
    with np.load(study/"direct_nll_actual_v1/actual_v1/NEXT64_INPUTS.npz", allow_pickle=False) as a:
        second, second_y = checked(a["contexts"], (64, 128)), checked(a["labels"], (64,))
    if targets[-1] != 0 or np.any(targets[:-1] == 0):
        raise ValueError("teacher EOS contract differs")
    spec = protocol["third_panel"]
    raw = Path(corpus_path).read_bytes()
    blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if len(raw) != spec["total_bytes"] or blob != spec["blob_sha1"]:
        raise ValueError("complete third corpus identity differs")
    part = raw[spec["byte_start"]:spec["byte_end"]]
    text = part.decode("utf-8", errors="strict")
    token_ids = np.asarray(Tokenizer.from_file(str(tokenizer_path)).encode(
        text, add_special_tokens=False).ids, dtype=np.int64)
    starts = np.arange(spec["count"], dtype=np.int64)*spec["token_start_stride"]
    width = spec["context_tokens"]
    if int(starts[-1])+width >= len(token_ids):
        raise ValueError("third slice too short; no replacement permitted")
    third = checked(np.stack([token_ids[s:s+width] for s in starts]), (64, 128))
    third_y = checked(token_ids[starts+spec["label_offset"]], (64,))
    previous = prompts+list(protection)+list(calibration)+list(transfer)+list(first)+list(second)
    prior_set = {tuple(v.tolist()) for v in previous}
    fresh_set = {tuple(v.tolist()) for v in third}
    overlap = sum(tuple(v.tolist()) in prior_set for v in third)
    if overlap or len(fresh_set) != len(third):
        raise ValueError("third context overlap; fail without replacement")
    panels = {"protection16": (protection, protection_y),
        "calibration64": (calibration, calibration_y), "transfer32": (transfer, transfer_y),
        "exposed_first64": (first, first_y), "exposed_second64": (second, second_y),
        "third64": (third, third_y)}
    provenance = {"corpus_bytes": len(raw), "corpus_sha256": hashlib.sha256(raw).hexdigest(),
        "corpus_git_blob_sha1": blob, "slice_bytes": len(part),
        "slice_sha256": hashlib.sha256(part).hexdigest(),
        "token_count": len(token_ids), "token_array_sha256": hashlib.sha256(token_ids.tobytes()).hexdigest(),
        "prior_context_rows": len(previous), "prior_unique_contexts": len(prior_set),
        "third_unique_contexts": len(fresh_set), "prior_exact_overlap": overlap,
        "replacement_attempts": 0, "tokenizer_sha256": digest(tokenizer_path),
        "fit_or_hyperparameter_selection_performed": False}
    return panels, prompt, targets, starts, provenance
