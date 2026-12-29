"""Fresh-book confirmation of prediction benefit from an encoded prefix."""
import hashlib
from pathlib import Path
import re

import numpy as np
import torch
from torch.nn import functional as F

LAGS = (0, 32, 128, 256)
PREFIX, TARGET, CASES, WINDOW = 64, 64, 128, 385


def load_confirmation(path, expected_sha256):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("confirmation source changed")
    raw.decode("utf-8-sig", errors="strict")
    headings = list(re.finditer(rb"(?m)^CHAPTER ([IVXLCDM]+)\.[ \t]*\r?$", raw))
    roman = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII")
    if tuple(x.group(1).decode() for x in headings) != roman:
        raise ValueError("expected twelve unambiguous standalone chapter headings")
    footer = re.search(rb"(?m)^\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK .*\*\*\*[ \t]*\r?$", raw)
    if footer is None or footer.start() <= headings[-1].end():
        raise ValueError("invalid book footer")
    chapters, candidates = {}, []
    for index, heading in enumerate(headings):
        end = headings[index+1].start() if index+1 < len(headings) else footer.start()
        values = raw[heading.start():end]
        chapters[index+1] = np.frombuffer(values, dtype=np.uint8).copy()
        for start in range(0, len(values)-WINDOW+1, WINDOW):
            rank = hashlib.sha256(f"2961:{index+1}:{start}".encode()).digest()
            candidates.append((rank, index+1, start))
    if len(candidates) < CASES:
        raise ValueError("insufficient disjoint confirmation windows")
    selected = sorted(candidates)[:CASES]
    windows, rows = [], []
    for _, chapter, start in selected:
        window = chapters[chapter][start:start+WINDOW]
        windows.append(window.astype(np.int64))
        rows.append(dict(chapter=chapter, offset=start, bytes=WINDOW,
                         sha256=hashlib.sha256(window.tobytes()).hexdigest()))
    array = np.stack(windows)
    return chapters, array, dict(source_sha256=expected_sha256, candidates=len(candidates),
        selection="SHA256 rank of 2961:chapter:offset on within-chapter disjoint 385-byte windows",
        selected=rows, pairing="cyclic shift by one in rank order; same pairing for every model",
        repeated_prefix_pairs=int(np.all(array[:, :PREFIX] == np.roll(array[:, :PREFIX], 1, axis=0), axis=1).sum()))


@torch.no_grad()
def prefix_utility(model, windows, batch=8):
    model.eval()
    wrong = np.roll(windows[:, :PREFIX], 1, axis=0)
    collected = {lag: [] for lag in LAGS}
    for start in range(0, len(windows), batch):
        values = torch.from_numpy(windows[start:start+batch])
        correct_state = model(values[:, :PREFIX])["state"]
        wrong_state = model(torch.from_numpy(wrong[start:start+batch]))["state"]
        inputs, targets = values[:, PREFIX:-1], values[:, PREFIX+1:]
        predictions = {"correct": model(inputs, correct_state)["logits"],
                       "wrong": model(inputs, wrong_state)["logits"],
                       "absent": model(inputs)["logits"]}
        losses = {key: F.cross_entropy(logits.reshape(-1, 256), targets.reshape(-1),
                                      reduction="none").reshape_as(targets).double()
                  for key, logits in predictions.items()}
        if not all(bool(torch.isfinite(x).all()) for x in losses.values()):
            raise FloatingPointError("nonfinite confirmation prediction")
        for lag in LAGS:
            averages = {key: loss[:, lag:lag+TARGET].mean(dim=1) for key, loss in losses.items()}
            logit_diff = (predictions["correct"][:, lag:lag+TARGET]
                          - predictions["wrong"][:, lag:lag+TARGET]).abs().flatten(1).max(1).values
            for offset in range(len(values)):
                row = {key: float(value[offset]) for key, value in averages.items()}
                row.update(case=start+offset, wrong_minus_correct=row["wrong"]-row["correct"],
                           absent_minus_correct=row["absent"]-row["correct"],
                           logit_difference_linf=float(logit_diff[offset]))
                collected[lag].append(row)
    result = []
    for lag, rows in collected.items():
        delta = np.array([x["wrong_minus_correct"] for x in rows])
        absent = np.array([x["absent_minus_correct"] for x in rows])
        result.append(dict(lag=lag, cases=rows, correct_mean_nll=float(np.mean([x["correct"] for x in rows])),
            wrong_minus_correct_mean=float(delta.mean()), wrong_minus_correct_median=float(np.median(delta)),
            wrong_minus_correct_p10=float(np.quantile(delta, .1)),
            absent_minus_correct_mean=float(absent.mean()), positive_cases=int((delta > 0).sum()),
            negative_cases=int((delta < 0).sum()), equal_cases=int((delta == 0).sum()),
            scope="Finite fixed window comparison; no IID confidence interval or semantic-quality inference"))
    return result
