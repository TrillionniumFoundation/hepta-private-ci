"""Predeclared synthetic qualification cases; no UCI archive or model is read."""
from fractions import Fraction as F
from pathlib import Path
from math import isqrt
import io
import json
import stat
import zipfile

from har_archive import ALLOWED, CHANNELS, PREFIX, SourceArchive, inventory, sha_bytes
from har_numeric import Q, FEATURE_LIMIT, channel_features, decimal_fraction, quantize_feature, require, surd_comparator
from har_partition import partition
from prepare_har import fit_normalizer, transform, deliver

def reject(call, message):
    try:
        call()
    except ValueError as error:
        require(message in str(error), "wrong rejection branch: " + str(error))
        return
    raise AssertionError("missing expected rejection: " + message)

def numeric_decimal(_root):
    require(decimal_fraction(" -1.25e-3".strip()) == F(-1, 800), "decimal input exactness")
    invalid = [("NaN", "finite decimal syntax"), ("Inf", "finite decimal syntax"),
               ("1e129", "exponent extent"), ("1_000", "finite decimal syntax"),
               ("1" + "0" * 64, "bounded decimal token")]
    for token, reason in invalid:
        reject(lambda t=token: decimal_fraction(t), reason)
    return {"accepted_exact_values": 1, "invalid_tokens": 5}

def numeric_ties(_root):
    observed = []
    for half, wanted in ((F(5, 2), 2), (F(7, 2), 4), (F(-5, 2), -2), (F(-7, 2), -4)):
        value, changed, clamped = quantize_feature(half * 48 / Q, F(0), F(1))
        require(value == wanted and changed and not clamped, "signed nearest-even tie")
        observed.append(value)
    exact, changed, clamped = quantize_feature(F(48, Q), F(0), F(0))
    require((exact, changed, clamped) == (1, False, False), "exact rational feature")
    return {"ties": observed, "exact_grid_identity": exact}

def numeric_surd(_root):
    require(surd_comparator(F(1), F(-1), F(1))(0) == 0, "exact surd cancellation")
    require(surd_comparator(F(1), F(-1), F(2))(0) > 0, "positive irrational difference")
    require(surd_comparator(F(1), F(-1), F(1, 2))(0) < 0, "negative irrational difference")
    divisor_squared = 144 * 144 * 2
    floor = isqrt(Q * Q // divisor_squared)
    half_order = (2 * Q) ** 2 - (2 * floor + 1) ** 2 * divisor_squared
    expected = floor if half_order < 0 or (half_order == 0 and floor % 2 == 0) else floor + 1
    actual, _, clamped = quantize_feature(F(0), F(1, 3), F(2))
    require(actual == expected and not clamped, "independent integer-square irrational rounding")
    negative, _, _ = quantize_feature(F(0), F(-1, 3), F(2))
    require(negative == -expected, "symmetric irrational rounding")
    return {"integer_square_oracle": expected, "positive": actual, "negative": negative}

def numeric_channel(_root):
    positive, counts = channel_features([F(4)] * 128, F(1))
    require(positive == [[349525, 349525]] * 16 and counts["clipped_samples"] == 128,
            "positive clip and block projection")
    negative, counts_negative = channel_features([F(-4)] * 128, F(1))
    require(negative == [[-349525, 349525]] * 16 and counts_negative["clipped_samples"] == 128,
            "negative signed/absolute channel")
    alternating, zero_counts = channel_features([F(1, 2), F(-1, 2)] * 64, F(0))
    require(alternating == [[0, 174763]] * 16 and zero_counts["clipped_samples"] == 0,
            "zero-RMS scale1 branch and absolute feature")
    half, _ = channel_features([F(3)] * 128, F(4))
    require(half == [[174763, 174763]] * 16, "scale is three times RMS")
    return {"clipped_sample_counts": [128, 128, 0], "zero_rms_abs_feature": 174763}

def synthetic_partition():
    subjects, labels = [], []
    test_subjects, test_labels = [], []
    for collection, target, ids in ((subjects, labels, range(1, 22)),
                                    (test_subjects, test_labels, range(22, 31))):
        for subject in ids:
            collection.extend([subject] * 80)
            target.extend([2] * 40 + [3] * 40)
    return subjects, labels, test_subjects, test_labels

def partition_exact(_root):
    split = partition(*synthetic_partition())
    require(split["subjects"]["V1"] == [6, 13, 20] and split["subjects"]["V2"] == [7, 14, 21],
            "zero-based subject rank split")
    require(split["roles"]["T1"][:3] == ["train:00000", "train:00080", "train:00160"],
            "original-row subject round robin")
    require(len(split["roles"]["T1"]) == len(split["roles"]["T2"]) == len(split["roles"]["G2"]) == 256,
            "three fixed training views")
    require(len(split["roles"]["V1"]) == len(split["roles"]["V2"]) == 120
            and len(split["roles"]["E"]) == 360, "subject/class validation cardinality")
    require(all(m["row_index_zero_based"] % 2 == 0 for m in split["records"].values()), "original even rows")
    require(set(split["roles"]["T1"]).isdisjoint(split["roles"]["T2"]), "T1/T2 disjoint")
    return {"subject_counts": {k: len(v) for k, v in split["subjects"].items()},
            "role_counts": {k: len(v) for k, v in split["roles"].items()}}

def partition_insufficient(_root):
    a, b, c, d = synthetic_partition()
    for row in range(400, 440):
        if row % 2 == 0 and row >= 430:
            b[row] = 1
    reject(lambda: partition(a, b, c, d), "insufficient V1")
    return {"held_out_subject": 6, "legal_upstairs_even_rows": 15, "fallback_performed": False}

def partition_overlap(_root):
    a, b, c, d = synthetic_partition()
    c = [21 if s == 22 else s for s in c]
    reject(lambda: partition(a, b, c, d), "disjoint complete")
    return {"subject_overlap_rejected": True}

def zip_bytes(entries):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, raw in entries:
            archive.writestr(name, raw)
    return stream.getvalue()

def archive_valid(root):
    raw = zip_bytes([(name, b"synthetic fixture\n") for name in sorted(ALLOWED)])
    path = root / "valid_synthetic.zip"
    path.write_bytes(raw)
    archive = SourceArchive(path, sha_bytes(raw), "direct")
    require(archive.read(PREFIX + "README.txt") == b"synthetic fixture\n", "pinned synthetic member read")
    reject(lambda: archive.read(PREFIX + "train/X_train.txt"), "unlisted member")
    require(len(archive.reads) == 1, "excluded feature table not opened")
    archive.close()
    reject(lambda: SourceArchive(path, "0" * 64, "direct"), "source identity")
    outer_raw = zip_bytes([("UCI HAR Dataset.zip", raw), ("UCI HAR Dataset.names", b"synthetic\n")])
    outer_path = root / "nested_synthetic.zip"
    outer_path.write_bytes(outer_raw)
    nested = SourceArchive(outer_path, sha_bytes(outer_raw), "nested")
    require(nested.inner_identity["sha256"] == sha_bytes(raw), "nested original identity")
    nested.close()
    return {"direct_and_nested": True, "wrong_identity_rejected": True, "unlisted_table_reads": 0}

def archive_invalid(_root):
    fixtures = [
        ([("same", b"a"), ("same", b"b")], "duplicate ZIP member"),
        ([("../outside", b"a")], "relative normalized ZIP member")
    ]
    link = zipfile.ZipInfo("link")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    fixtures.append(([(link, b"destination")], "regular ZIP member"))
    for entries, reason in fixtures:
        raw = zip_bytes(entries)
        with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
            reject(lambda: inventory(archive), reason)
    return {"duplicate_path_traversal_symlink_rejections": 3}

def fit_t1_only(root):
    columns_raw = synthetic_partition()
    selection = partition(*columns_raw)
    fitted = {selection["records"][key]["row_index_zero_based"] for key in selection["roles"]["T1"]}
    lines = [(" ".join(["1" if row in fitted else "999"] * 128) + "\n").encode()
             for row in range(len(columns_raw[0]))]
    matrix = b"".join(lines)
    allowed = {PREFIX + "train/Inertial Signals/" + c + "_train.txt" for c in CHANNELS}
    class FakeArchive:
        def __init__(self):
            self.requests = []
        def read(self, name):
            require(name in allowed, "normalizer opened non-train source")
            self.requests.append(name)
            return matrix
    source = FakeArchive()
    scales, receipt = fit_normalizer(source, {("train", "subjects"): columns_raw[0]}, selection,
                                    "SYNTHETIC_NOT_UCI", root / "normalizer_case")
    require(all(value == 1 for value in scales.values()), "T1-only exact RMS despite 999-valued non-T1 rows")
    require(len(source.requests) == 6 and set(source.requests) == allowed, "no V/E source opened for fit")
    return {"fit_windows": 256, "sample_value_T1": 1, "sample_value_non_T1": 999,
            "all_mean_squares": "1", "normalizer_sha256": receipt["sha256"]}

def input_layout(_root):
    rows = {"train:00000": {"split": "train", "row_index_zero_based": 0, "subject": 1},
            "test:00000": {"split": "test", "row_index_zero_based": 0, "subject": 22}}
    values = dict(zip(CHANNELS, (1, -1, 3, -3, 0, 0)))
    class FakeArchive:
        archive_sha256 = "SYNTHETIC_NOT_UCI"
        def read(self, name):
            matches = [c for c in CHANNELS if "/" + c + "_" in name]
            require(len(matches) == 1, "synthetic channel lookup")
            return (" ".join([str(values[matches[0]])] * 128) + "\n").encode()
    actual, _ = transform(FakeArchive(), {("train", "subjects"): [1], ("test", "subjects"): [22]},
                          {"records": rows}, {c: F(1) for c in CHANNELS}, "SYNTHETIC_NORMALIZER")
    expected_row = [116508, 116508, -116508, 116508, 349525, 349525, -349525, 349525, 0, 0, 0, 0]
    for record in actual.values():
        require(record["x_q24"] == [expected_row] * 16, "channel-major interleaved signed/absolute layout")
        require(record["time_micros"] == list(range(0, 16 * 160000, 160000)), "physical time coordinates")
        require("target" not in record and "original_label" not in record, "unlabeled input projection")
    return {"windows": 2, "expected_integer_row": expected_row, "model_calls": 0}

def label_views(root):
    selection = partition(*synthetic_partition())
    inputs = {key: {"id": key, "subject": m["subject"], "x_q24": [[0] * 12 for _ in range(16)]}
              for key, m in selection["records"].items()}
    counts = {key: {} for key in inputs}
    output = root / "delivery_case"
    deliver(output, selection, inputs, counts)
    public = json.loads((output / "PUBLIC_MANIFEST.json").read_bytes())
    require(all(not key.startswith(("sealed/", "evaluator/")) for key in public["files"]),
            "held-out label/E files absent from public file inventory")
    for role in ("V1", "V2", "E"):
        prefix = "sealed/" if role == "E" else "validation/"
        features = [json.loads(line) for line in (output / (prefix + role + ".inputs.jsonl")).read_bytes().splitlines()]
        require(len(features) == len(selection["roles"][role]), "held-out projection cardinality")
        require(all("target" not in row and "original_label" not in row for row in features),
                "held-out labels absent from inputs")
    try:
        deliver(output, selection, inputs, counts)
    except FileExistsError:
        pass
    else:
        raise AssertionError("create-only output overwrite accepted")
    return {"validation_and_E_labels_separate": True, "repeat_write_refused": True,
            "scope": "synthetic storage projection; no learning or official data"}

CASES = [
    ("decimal_exact_and_rejections", numeric_decimal),
    ("signed_nearest_even_ties", numeric_ties),
    ("irrational_rounding_integer_square_oracle", numeric_surd),
    ("clipping_zero_rms_and_absolute_features", numeric_channel),
    ("frozen_subject_partition_and_round_robin", partition_exact),
    ("insufficient_validation_no_fallback", partition_insufficient),
    ("subject_overlap_rejected", partition_overlap),
    ("archive_identity_nested_and_whitelist", archive_valid),
    ("duplicate_traversal_symlink_rejected", archive_invalid),
    ("T1_only_normalizer_with_poisoned_other_rows", fit_t1_only),
    ("actual_integer_input_layout_and_time", input_layout),
    ("held_out_label_projection_and_create_only", label_views),
]
