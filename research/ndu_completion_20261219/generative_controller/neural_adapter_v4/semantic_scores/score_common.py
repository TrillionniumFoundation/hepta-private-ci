"""Pure-stdlib independent metrics and identity helpers; never runs a model."""
import csv
from datetime import datetime
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
V4 = HERE.parent
BRIDGE = V4.parent.parent / "conditional_bridge_20261219"
SELECTION = V4.parent / "new_cohort/runtime_v2/selection"
ARMS = ("warm_frozen", "conditional_nll", "ndu_self_normalized", "ndu_unbiased_m")
SPLITS = ("train", "calibration", "sealed_test")
PAIRS = (("ndu_self_normalized", "conditional_nll"), ("ndu_unbiased_m", "conditional_nll"),
         ("ndu_unbiased_m", "ndu_self_normalized"), ("conditional_nll", "warm_frozen"),
         ("ndu_self_normalized", "warm_frozen"), ("ndu_unbiased_m", "warm_frozen"))
FEES = (Fraction(0), Fraction(1, 256), Fraction(1, 64))
SELECTION_SHA = "0cbbb6d1f40975173b6f6e0c4ecfff1fd8f46df2075e33a483d1e9e710eaf549"
TOKENIZER_ID = {"bytes": 11422654, "sha256": "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"}
TRAIN_TARGET_SHA = "62e22283e57d30deadb896faefe2cfd47c086ddf36c9b08bacc941e38effea35"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return datetime.now(ZoneInfo("America/New_York")).isoformat()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def csv_file(path, rows):
    need(bool(rows), "cannot publish an empty metrics table")
    with Path(path).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, separators=(",", ":")) if isinstance(v, (list, dict)) else v
                             for k, v in row.items()})


def close(actual, expected, message, tolerance=2e-10):
    need(math.isfinite(actual) and math.isfinite(expected)
         and abs(actual - expected) <= tolerance * max(1., abs(expected)), message)


def distance_full(a, b):
    table = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        table[i][0] = i
    for j in range(len(b) + 1):
        table[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            table[i][j] = min(table[i-1][j] + 1, table[i][j-1] + 1,
                              table[i-1][j-1] + (a[i-1] != b[j-1]))
    return table[-1][-1]


def distance_rows(a, b):
    previous = list(range(len(b) + 1))
    for i, first in enumerate(a, 1):
        current = [i]
        for j, second in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j-1] + 1,
                               previous[j-1] + (first != second)))
        previous = current
    return previous[-1]


def valid_mask(text, mask):
    return (text.isascii() and len(text) == len(mask)
            and all((33 <= ord(a) <= 126 and a != "_") if b == "_" else a == b
                    for a, b in zip(text, mask)))


def metrics(text, target, mask):
    holes = [i for i, char in enumerate(mask) if char == "_"]
    known = [i for i, char in enumerate(mask) if char != "_"]
    need(bool(holes) and len(target) == len(mask), "invalid reference task")
    present = lambda i: text[i] if i < len(text) else None
    correct = sum(present(i) == target[i] for i in holes)
    known_correct = sum(present(i) == mask[i] for i in known)
    first, second = text.encode("utf-8"), target.encode("utf-8")
    edit = distance_full(first, second)
    need(edit == distance_rows(first, second), "independent edit dynamic programs disagree")
    independently_correct = sum(i < len(text) and output == truth for i, (output, truth, observed)
                                in enumerate(zip(text.ljust(len(mask), "\x00"), target, mask)) if observed == "_")
    need(correct == independently_correct, "independent missing-character count differs")
    return {"constraint_valid": valid_mask(text, mask), "exact_caption": text == target,
            "missing_correct": correct, "missing_count": len(holes),
            "missing_accuracy": str(Fraction(correct, len(holes))),
            "known_accuracy": str(Fraction(known_correct, len(known))) if known else "1",
            "byte_edit_distance": edit,
            "byte_edit_quality": str(1 - Fraction(edit, max(1, len(first), len(second))))}


def ce(values, rho=2):
    need(bool(values), "empty CE group")
    reference = -math.log(math.fsum(math.exp(-rho * float(x)) for x in values) / len(values)) / rho
    with localcontext() as context:
        context.prec = 80
        moment = sum((-rho * Decimal(x.numerator) / Decimal(x.denominator)).exp() for x in values) / len(values)
        precise = -moment.ln() / rho
    close(reference, float(precise), "80-digit CE disagrees", tolerance=2e-14)
    return float(precise), str(precise)


def groups(selection):
    result = [("all_records", "all")]
    for split, people in selection["participants"].items():
        result.extend((split, person) for person in ["all"] + people)
    return result


def members(rows, split, person):
    return [row for row in rows if (split == "all_records" or row["split"] == split)
            and (person == "all" or row["participant_id"] == person)]


def summarize(rows):
    return {"contexts": len(rows), "constraint_valid_count": sum(row["constraint_valid"] for row in rows),
            "exact_caption_count": sum(row["exact_caption"] for row in rows),
            "mean_missing_accuracy": str(sum(Fraction(row["missing_accuracy"]) for row in rows) / len(rows)),
            "mean_byte_edit_quality": str(sum(Fraction(row["byte_edit_quality"]) for row in rows) / len(rows)),
            "mean_known_accuracy": str(sum(Fraction(row["known_accuracy"]) for row in rows) / len(rows)),
            "input_tokens": sum(row["input_token_count"] for row in rows),
            "output_tokens": sum(row["output_token_count"] for row in rows),
            "backbone_forward_calls": sum(row["backbone_forward_calls"] for row in rows),
            "backbone_input_tokens": sum(row["backbone_input_tokens"] for row in rows),
            "generation_wall_seconds": math.fsum(row["generation_call_wall_seconds"] for row in rows),
            "completion_verification_wall_seconds": math.fsum(row["completion_verification_wall_seconds"] for row in rows)}
