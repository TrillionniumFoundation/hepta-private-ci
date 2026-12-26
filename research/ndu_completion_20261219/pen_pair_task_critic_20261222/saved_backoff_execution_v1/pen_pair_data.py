"""Fixed PenDigits data-only admission. No model, network, files or labels in inference rows."""
import csv
import hashlib
import io
import json
import stat
import zipfile

ARCHIVE_SHA256 = "1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64"
MODEL_SHA256 = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
ARCHIVE_CAP = 2 * 1024 * 1024
MEMBERS = (("pendigits.tra", 7494, 1024 * 1024),
           ("pendigits.tes", 3498, 512 * 1024))
DOMAIN = b"hepta-pen-pair-task-critic-v1\x00"
SIZES = {"critic_fit": 1024, "baseline_calibration": 256, "exposed_test": 512}


def need(condition, label):
    if not condition:
        raise ValueError(label)


def canonical_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def _rows(raw, expected, split, work, checkpoint):
    lines = raw.decode("ascii", errors="strict").splitlines()
    need(len(lines) == expected and all(0 < len(s) <= 128 for s in lines), "fixed_row_count")
    result = []
    for index, fields in enumerate(csv.reader(lines, delimiter=",")):
        checkpoint()
        need(len(fields) == 17, "sixteen_coordinates_plus_ground_truth")
        tokens = [v.strip() for v in fields]
        need(all(v.isascii() and v.isdecimal() and len(v) <= 3 for v in tokens),
             "unsigned_decimal_fields")
        values = [int(v) for v in tokens]
        need(all(0 <= v <= 100 for v in values[:16]) and 0 <= values[16] <= 9,
             "raw_coordinate_and_label_ranges")
        points = bytes(values[:16])
        result.append(dict(split=split, row=index, points=points, label=values[16]))
        work["parsed_rows"] += 1
    return result


def _groups(rows, work):
    grouped = {}
    for row in rows:
        points = row["points"]
        old = grouped.get(points)
        if old is None:
            grouped[points] = dict(points=points, label=row["label"], sources=[])
        else:
            need(old["label"] == row["label"], "duplicate_coordinates_conflicting_label")
            work["within_split_duplicate_rows"] += 1
        grouped[points]["sources"].append([row["split"], row["row"]])
    return grouped


def _ordered(groups):
    return sorted(groups, key=lambda p: (hashlib.sha256(DOMAIN + p).digest(), p))


def prepare_archive(raw, checkpoint, work):
    """No fallback: insufficient unique rows or any inconsistency rejects the fixed plan."""
    need(callable(checkpoint) and type(work) is dict and not work, "fresh_data_account")
    work.update(archive_bytes=0, expanded_bytes=0, parsed_rows=0,
                within_split_duplicate_rows=0, test_train_duplicates=0, complete=False)
    need(type(raw) is bytes and 0 < len(raw) <= ARCHIVE_CAP, "bounded_exact_archive")
    work["archive_bytes"] = len(raw)
    need(hashlib.sha256(raw).hexdigest() == ARCHIVE_SHA256, "historical_archive_pin")
    checkpoint()
    parts = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        need(0 < len(members) <= 32 and len({v.filename for v in members}) == len(members),
             "bounded_unique_member_names")
        for name, count, cap in MEMBERS:
            info = archive.getinfo(name)
            mode = info.external_attr >> 16
