"""Read the original saved fair-study bytes; no generation, fitting, or native calls."""

import csv
import hashlib
import io
import json
import math
from pathlib import Path
import struct

import numpy as np

SEEDS = list(range(2026122141, 2026122149))
FAMILIES = ["single", "repeated_seen", "burst_unseen", "sparse_reset_unseen"]
CAPTURES = [8, 16, 32, 64, 128]
TRACE_FIELDS = ["event", "input_code", "write", "reset", "first_q24",
                "latest_q24", "first_present", "latest_present"]
SCIENCE_FREEZE = "361b718992128f3d90cf4fdfca97b7faafe66bc6e8898fabc5d00855d72916bd"
RAW_MANIFEST = "4ef2a526c35c3fa23fd2e7c54736d582e35ed269d7c3242716796c32c92a772a"
RECOVERY_RESULT = "6548fcd498ef8df943a33818a74fd09be375d8eb7c1d54fd63d92e819d88eeca"
NATIVE_MANIFEST = "7c545909fc7976de2968876947c4d38673b878956a385149e6bce2745136af36"
NATIVE_FREEZE = "a2fb307df4e0164ac185d6486c09197b0d294e64027aad39ef08cd04ce012416"
LIBRARY_SHA = "aaaf045d53b30fdf1d6f47f9b18aa25899395b5f9c00d6f41d7997b8b57121d0"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, expected=None):
    require(path.is_file() and not path.is_symlink(), "regular original file: " + str(path))
    raw = path.read_bytes()
    if expected is not None:
        require(sha(raw) == expected, "original file SHA: " + str(path))
    return raw


def metadata(raw):
    return dict(bytes=len(raw), sha256=sha(raw))


def arrays(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        require(len(archive.files) == len(set(archive.files)), "unique NPZ keys")
        return {key: archive[key] for key in archive.files}


def descriptors(values):
    require(all(isinstance(value, np.ndarray) and not value.dtype.hasobject for value in values.values()), "numeric NPZ arrays")
    return {key: dict(dtype=value.dtype.str, shape=list(value.shape)) for key, value in sorted(values.items())}


def inspect(fair_run, recovery, native_run):
    """Return immutable identity, observed prefixes, and eight original NPZ bytes."""
    fair_run, recovery, native_run = [Path(p).resolve() for p in (fair_run, recovery, native_run)]
    source, raw_root = fair_run / "source", fair_run / "evidence_v1"
    refs = {}
    science_raw = read(source / "SOURCE_FREEZE.json", SCIENCE_FREEZE)
    science = json.loads(science_raw)
    refs["science/SOURCE_FREEZE.json"] = metadata(science_raw)
    for name, pin in science["files"].items():
        refs["science/" + name] = metadata(read(source / name, pin))
    protocol = json.loads(read(source / "PROTOCOL.json", science["files"]["PROTOCOL.json"]))
    require(protocol["seeds"] == SEEDS and protocol["test_families"] == FAMILIES
            and protocol["test_events"] == CAPTURES and protocol["test_examples"] == 256
            and protocol["input_scale"] == 2048 and protocol["event_dt"] == 0.5
            and protocol["targets"][2] == "delay_2_units", "original prescribed test profile")
    original_manifest_raw = read(recovery / "ORIGINAL_RAW_MANIFEST.json", RAW_MANIFEST)
    recovery_raw = read(recovery / "RECOVERY_RESULT.json", RECOVERY_RESULT)
    original = json.loads(original_manifest_raw)["files"]
    recovered = json.loads(recovery_raw)
    require(len(original) == 252 and recovered["status"] == "RECOVERY_AND_INDEPENDENT_AUDIT_PASS"
            and recovered["original_process_status"] == "FAILED_OR_INCOMPLETE"
            and recovered["original_source_unchanged"] and recovered["original_raw_unchanged"]
            and recovered["new_fits"] == 0 and recovered["native_calls"] == 0, "retained recovery scope")
    refs["recovery/ORIGINAL_RAW_MANIFEST.json"] = metadata(original_manifest_raw)
    refs["recovery/RECOVERY_RESULT.json"] = metadata(recovery_raw)
    native_manifest_raw = read(native_run / "ARTIFACT_MANIFEST.json", NATIVE_MANIFEST)
    native_manifest = json.loads(native_manifest_raw)["files"]
    refs["native/ARTIFACT_MANIFEST.json"] = metadata(native_manifest_raw)
    frozen_raw = read(native_run / "source/SOURCE_FREEZE.json", NATIVE_FREEZE)
    frozen = json.loads(frozen_raw)
    native_names = ["source/SOURCE_FREEZE.json"] + ["source/" + name for name in frozen["files"]]
    native_names += ["build/BUILD_INPUT.json", "build/BUILD_RESULT.json", "build/cell_ring_delay_q24.o",
                     "build/libcell_ring_delay_q24.so", "qualification/QUALIFICATION.json", "EXECUTION.json"]
    for name in native_names:
        value = read(native_run / name, native_manifest[name]["sha256"])
        require(len(value) == native_manifest[name]["bytes"], "retained native file length")
        refs["native/" + name] = metadata(value)
    built = json.loads(read(native_run / "build/BUILD_RESULT.json"))
    qualified = json.loads(read(native_run / "qualification/QUALIFICATION.json"))
    require(built["status"] == qualified["status"] == "PASS" and built["library_sha256"] == LIBRARY_SHA
            and qualified["library_sha256"] == LIBRARY_SHA and qualified["native_calls"] == 2185
            and qualified["zero_write_rejections"] == 98, "one already-qualified native library")
    require(built["source_files"] == {name: frozen["files"][name]["sha256"] for name in frozen["build_input_names"]},
            "native build source identity")
    files, prefixes, captures, snapshots = {}, [], [], {}
    for seed in SEEDS:
        name = f"seed_{seed}/test_raw.npz"
        data = read(raw_root / name, original[name]["sha256"])
        require(len(data) == original[name]["bytes"], "original NPZ length")
        values = arrays(data)
        expected_keys = {"codes"} | {family + suffix for family in FAMILIES for suffix in ("__write", "__reset")}
        require(set(values) == expected_keys, "raw NPZ keys")
        codes = values["codes"]
        require(codes.dtype == np.dtype("int16") and codes.shape == (256, 128), "raw int16 code matrix")
        prefix = [int(value) for value in codes[0, :128]]
        require(all(-2048 <= value <= 2048 for value in prefix), "selected input bounds")
        for family in FAMILIES:
            for suffix in ("__write", "__reset"):
                gate = values[family + suffix]
                require(gate.dtype == np.dtype("bool") and gate.shape == (256, 128), "observed original gate matrix")
        files[name] = dict(**metadata(data), format="npz", keys=sorted(values), arrays=descriptors(values),
                           sequence_row=0, used_code_columns=[0, 128], purpose="one unique native input prefix; gates only cross-check saved traces")
        prefixes.append(dict(seed=seed, source=name, row=0, codes=prefix,
                             int16_row_sha256=sha(struct.pack("<128h", *prefix))))
        snapshots[name] = data
        for family in FAMILIES:
            trace_name = f"seed_{seed}/{family}__memory_trace.csv"
            trace_raw = read(raw_root / trace_name, original[trace_name]["sha256"])
            require(len(trace_raw) == original[trace_name]["bytes"], "saved trace length")
            reader = csv.DictReader(io.StringIO(trace_raw.decode("utf-8"), newline=""))
            require(reader.fieldnames == TRACE_FIELDS, "saved trace columns")
            rows = list(reader)
            require(len(rows) == 128, "original saved trace events")
            for event, row in enumerate(rows):
                require(int(row["event"]) == event and int(row["input_code"]) == prefix[event]
                        and int(row["write"]) == int(values[family + "__write"][0, event])
                        and int(row["reset"]) == int(values[family + "__reset"][0, event]), "shared code and original gate trace")
            files[trace_name] = dict(**metadata(trace_raw), format="csv", keys=reader.fieldnames,
                                    shape=[128, len(reader.fieldnames)], sequence_row=0, event_rows=[0, 128],
                                    checked_columns=["event", "input_code", "write", "reset"],
                                    purpose="family provenance; never dispatch these gates to the delay ring")
            for events in CAPTURES:
                capture_name = f"seed_{seed}/{family}__n{events}.npz"
                capture_raw = read(raw_root / capture_name, original[capture_name]["sha256"])
                require(len(capture_raw) == original[capture_name]["bytes"], "saved capture length")
                saved = arrays(capture_raw)
                labels = saved["labels"]
                require(labels.dtype == np.dtype("float64") and labels.shape == (256, 5), "saved label matrix")
                label = float(labels[0, 2])
                require(math.isfinite(label), "finite saved delay label")
                numerator, denominator = label.as_integer_ratio()
                code = prefix[events - 5]
                require(numerator * 2048 == code * denominator, "saved delay target equals original code[n-5]/2048")
                files[capture_name] = dict(**metadata(capture_raw), format="npz", keys=sorted(saved),
                                          arrays=descriptors(saved), used_key="labels", row=0, column=2,
                                          events=events, target="delay_2_units",
                                          purpose="one existing saved label; other array values are not quality inputs")
                captures.append(dict(seed=seed, family=family, events=events, source=capture_name,
                                     key="labels", row=0, column=2, label_f64_le_hex=struct.pack("<d", label).hex(),
                                     numerator=numerator, denominator=denominator, input_event_index=events - 5,
                                     source_code=code, exact_target_q24=code * 8192))
    require(len(files) == 200 and len(prefixes) == 8 and len(captures) == 160 and len(snapshots) == 8, "fixed original selection")
    for name, pin in files.items():
        require(metadata(read(raw_root / name)) == {key: pin[key] for key in ("bytes", "sha256")}, "original input changed during read")
    identity = dict(schema="hepta.ring-delay.fair-input-identity.v1", source_refs=refs, scientific_files=files,
                    selection=dict(seeds=SEEDS, families=FAMILIES, captures=CAPTURES, sequence_row=0,
                                   events=128, capacity=5, lag=4, input_scale=2048, q24_scale=1 << 24,
                                   expected_push_calls=1024, expected_read_calls=1024, expected_reset_calls=0,
                                   expected_valid_reads=992, expected_insufficient_reads=32,
                                   unique_native_sequences=8, statistical_unit="seed; family labels and captures are dependent"),
                    prefixes=prefixes, capture_targets=captures)
    return identity, snapshots
