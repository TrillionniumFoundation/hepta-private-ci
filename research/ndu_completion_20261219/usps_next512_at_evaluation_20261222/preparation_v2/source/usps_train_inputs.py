"""Candidate train split: same pixel/mask rule, no novelty or model claim."""
import bz2
from fractions import Fraction
import hashlib
import re
import numpy as np

ROWS, SIDE, MAX_PLAIN = 7291, 16, 32 * 1024 * 1024


def need(ok, label):
    if not ok:
        raise ValueError(label)


def load_train_inputs(raw, expected_sha256, checkpoint, observation):
    need(callable(checkpoint) and type(observation) is dict and not observation, "fresh_conversion_work")
    observation.update(rows_parsed=0, fraction_pixels=0, f64_target_values=0,
                       raw_input_bytes=0, expanded_bytes_returned=0, complete=False)
    checkpoint()
    need(type(raw) is bytes and 0 < len(raw) <= 8 * 1024 * 1024,
         "caller_supplied_bounded_raw_bytes")
    observation["raw_input_bytes"] = len(raw)
    need(type(expected_sha256) is str and len(expected_sha256) == 64
         and hashlib.sha256(raw).hexdigest() == expected_sha256, "raw_fixed_identity")
    decoder = bz2.BZ2Decompressor()
    plain = decoder.decompress(raw, max_length=MAX_PLAIN + 1)
    observation["expanded_bytes_returned"] += len(plain)
    need(len(plain) <= MAX_PLAIN and decoder.eof and decoder.unused_data == b"",
         "one_complete_bounded_bzip_stream")
    lines = plain.decode("ascii", errors="strict").splitlines()
    need(len(lines) == ROWS, "all_official_train_rows")
    target = np.empty((ROWS, 64), dtype=np.float64)
    labels = np.empty(ROWS, dtype=np.int64)
    raw_pixel_digests = []
    for i, line in enumerate(lines):
        checkpoint()
        fields = line.split()
        need(len(fields) == 257 and fields[0] in {str(k) for k in range(1, 11)},
             "row_label_and_width")
        labels[i] = int(fields[0]) - 1
        pixels = []
        for j, entry in enumerate(fields[1:], start=1):
            pair = entry.split(":")
            need(len(pair) == 2 and pair[0] == str(j), "ordered_complete_pixel_indices")
            need(len(pair[1]) <= 32 and re.fullmatch(
                r"[-+]?(?:[0-9]{1,16}(?:\.[0-9]{0,16})?|\.[0-9]{1,16})(?:[eE][+-]?[0-9]{1,2})?",
                pair[1]), "bounded_decimal_token")
            value = Fraction(pair[1])
            observation["fraction_pixels"] += 1
            need(-1 <= value <= 1, "official_pixel_range")
            pixels.append(value)
        canonical = ",".join(str(v.numerator) + "/" + str(v.denominator) for v in pixels)
        raw_pixel_digests.append(hashlib.sha256(canonical.encode("ascii")).hexdigest())
        for r in range(8):
            for c in range(8):
                total = sum((pixels[(2*r+dr)*SIDE+2*c+dc]
                             for dr in (0, 1) for dc in (0, 1)), Fraction(0))
                target[i, 8*r+c] = float((total + 4) / 8)
                observation["f64_target_values"] += 1
        observation["rows_parsed"] += 1
    mask = np.asarray([(r+c) % 2 == 0 for r in range(8) for c in range(8)],
                      dtype=np.float64)
    x = np.concatenate((target * mask, np.broadcast_to(mask, (ROWS, 64))), axis=1)
    ids = np.arange(4000000, 4000000 + ROWS, dtype=np.int64)
    need(x.shape == (ROWS, 128) and np.isfinite(x).all()
         and ((target >= 0) & (target <= 1)).all() and int(mask.sum()) == 32,
         "fixed_public_input_contract")
    checkpoint()
    observation["complete"] = True
    return dict(x=x, target=target, labels=labels, ids=ids,
                raw_pixel_sha256=raw_pixel_digests), dict(
        schema="ndu.usps-train.fixed-conversion.v1", raw_sha256=expected_sha256,
        rows=ROWS, id_base=4000000, label_rule="source_label_minus_one",
        pixel_rule="exact decimal 2x2 mean and [-1,1] to [0,1], then one binary64 rounding",
        mask_rule="row_plus_column_even; exactly 32 observed pixels",
        source_example_order_preserved=True, training_calls=0,
        candidate_fit_or_selection_on_this_data=False,
        historical_exposure_status="unverified", real_holdout_qualified=False)


def fixed_first_512(data, deny, observation, checkpoint):
    """No fallback rows: conflicts reject this predeclared cohort, without models."""
    need(callable(checkpoint) and type(observation) is dict and not observation, "fresh_duplicate_work")
    observation.update(rows_checked=0, comparisons=0, conflicts=[], complete=False)
    need(deny["schema"] == "ndu.known-exposure-payload-index.v1"
         and deny["domains"] == ["digits_all_1797", "external_optdigits_3823",
                                "usps_test_2007", "current_training_512"]
         and deny["all_declared_sources_complete"] is True,
         "complete_known_exposure_index")
    fields = ("raw_usps16_rational_sha256", "target_f64le_sha256",
              "public_f64le_sha256")
    known = {}
    for name in fields:
        values = deny[name]
        need(type(values) is list and all(type(v) is str and len(v) == 64
             and all(c in "0123456789abcdef" for c in v) for v in values),
             "closed_digest_list")
        need(len(values) == len(set(values)), "unique_index_entries")
        known[name] = set(values)
    seen = {name: set() for name in fields}
    need(data["x"].shape == (7291, 128) and data["target"].shape == (7291, 64)
         and data["ids"].tolist() == list(range(4000000, 4007291))
         and len(data["raw_pixel_sha256"]) == 7291, "one_fixed_archive_order")
    for i in range(512):
        checkpoint()
        values = (data["raw_pixel_sha256"][i],
                  hashlib.sha256(data["target"][i].astype("<f8", copy=False).tobytes()).hexdigest(),
                  hashlib.sha256(data["x"][i].astype("<f8", copy=False).tobytes()).hexdigest())
        for name, value in zip(fields, values):
            observation["comparisons"] += 2
            if value in known[name] or value in seen[name]:
                observation["conflicts"].append(dict(index=i, id=int(data["ids"][i]),
                                                       field=name, sha256=value))
            seen[name].add(value)
        observation["rows_checked"] += 1
    need(not observation["conflicts"], "fixed_cohort_has_known_or_internal_duplicate")
    observation["complete"] = True
    cohort = {name: data[name][:512].copy() for name in ("x", "target", "labels", "ids")}
    receipt = dict(schema="ndu.usps-train.first512-cohort.v1",
        source_rows=7291, selected_raw_rows=[0, 512], selected_count=512,
        unused_source_rows=6779, replacement_rows=0, score_based_selection=False,
        input_order_sha256=hashlib.sha256(cohort["ids"].astype("<i8").tobytes()).hexdigest(),
        x_sha256=hashlib.sha256(cohort["x"].astype("<f8").tobytes()).hexdigest(),
        target_sha256=hashlib.sha256(cohort["target"].astype("<f8").tobytes()).hexdigest(),
        label_sha256=hashlib.sha256(cohort["labels"].astype("<i8").tobytes()).hexdigest(),
        known_exact_duplicates=0, private_historical_exposure_certified=False,
        writer_disjointness_certified=False, real_holdout_qualified=False)
    return cohort, receipt
