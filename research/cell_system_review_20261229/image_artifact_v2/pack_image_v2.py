"""Repackage saved private image artifacts with compact V2 snapshots; never infer/train."""
import argparse
import io
import json
from pathlib import Path
import platform
import struct
import sys
import tempfile
import time
import zipfile

import torch

from image_artifacts_v2 import KEYS, canonical, load_snapshot, sha, snapshot_bytes, tensor_bytes, verify_sources

ROOT = Path(__file__).resolve().parents[3]
LEGACY = "research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction"
ARMS = ("hcsn_state", "mlp")
LIMIT = 4 * 1024 * 1024


def compact_archive(archive, archive_sha256, aggregate, aggregate_sha256, output):
    archive, aggregate, output = map(Path, (archive, aggregate, output))
    if output.exists() or output.resolve().is_relative_to(ROOT):
        raise ValueError("fresh private output outside source repository required")
    original = archive.read_bytes()
    report_raw = aggregate.read_bytes()
    if len(original) > 8 * 1024 * 1024 or sha(original) != archive_sha256:
        raise ValueError("original private archive identity mismatch")
    if sha(report_raw) != aggregate_sha256:
        raise ValueError("original aggregate identity mismatch")
    report = json.loads(report_raw)
    if (report["schema"] not in ("hepta.real-image-state-reconstruction.v1",
                                "hepta.real-image-state-reconstruction.v2")
            or report["completed"] is not True or [r["kind"] for r in report["runs"]] != list(ARMS)):
        raise ValueError("complete two-arm aggregate required")
    expected_names = {"data/fashion_subset.zip"} | {
        "results/" + arm + suffix for arm in ARMS
        for suffix in (".pt", ".reconstructions.pt", ".reload_reference.pt")}
    with zipfile.ZipFile(io.BytesIO(original)) as source:
        if (len(source.infolist()) != 7 or set(source.namelist()) != expected_names
                or any(x.file_size > 4 * 1024 * 1024 for x in source.infolist())
                or source.testzip() is not None):
            raise ValueError("private archive schema, size or CRC mismatch")
        members = {name: source.read(name) for name in sorted(expected_names)}
    for row in report["runs"]:
        for key in ("checkpoint", "reload_reference", "private_reconstructions"):
            pin = row[key]
            raw = members["results/" + pin["file"]]
            if len(raw) != pin["bytes"] or sha(raw) != pin["sha256"]:
                raise ValueError("saved artifact identity mismatch: " + pin["file"])
    subset = members["data/fashion_subset.zip"]
    if sha(subset) != report["subset_sha256"]:
        raise ValueError("original subset identity mismatch")
    sys.path.insert(0, str(ROOT / LEGACY))
    from fashion_data import load_subset
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        subset_path = Path(temp) / "fashion_subset.zip"
        subset_path.write_bytes(subset)
        _, payload = load_subset(subset_path, report["subset_sha256"])
    test = payload["test"]
    indices = list(struct.unpack("<8I", test["indices.u32le"][:32]))
    pixels = torch.frombuffer(bytearray(test["images.u8"][:8*784]), dtype=torch.uint8)
    pixels = pixels.reshape(8, 28, 28).float().div(255)
    replacements, arms = {}, []
    for row in report["runs"]:
        name = "results/" + row["private_reconstructions"]["file"]
        before = load_snapshot(io.BytesIO(members[name]), compact=False)
        if not torch.equal(before["test_original_pixels"], pixels):
            raise ValueError("original first-eight pixels do not match frozen subset/order")
        raw = snapshot_bytes(before)
        after = load_snapshot(io.BytesIO(raw))
        if any(tensor_bytes(before[key]) != tensor_bytes(after[key]) for key in KEYS):
            raise ValueError("compaction changed actual reconstruction values")
        replacements[name] = raw
        arms.append(dict(kind=row["kind"], original=dict(bytes=len(members[name]), sha256=sha(members[name])),
            compact=dict(bytes=len(raw), sha256=sha(raw)), all_four_tensors_bitwise_equal=True,
            original_storage_bytes={k: before[k].untyped_storage().nbytes() for k in KEYS},
            compact_storage_bytes={k: after[k].untyped_storage().nbytes() for k in KEYS},
            tensor_value_sha256={k: sha(tensor_bytes(after[k])) for k in KEYS}))
    target = output / "image_state_private_results_v2.zip"
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as result:
        for name, raw in members.items():
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            result.writestr(info, replacements.get(name, raw), compresslevel=6)
    if target.stat().st_size > LIMIT:
        raise ValueError("V2 private archive still exceeds unchanged 4 MiB cap")
    with zipfile.ZipFile(target) as result:
        if result.testzip() is not None or result.namelist() != list(members):
            raise ValueError("V2 archive CRC/member mismatch")
        for name, old in members.items():
            current = result.read(name)
            if current != replacements.get(name, old):
                raise ValueError("V2 archive readback mismatch")
            if name in replacements:
                load_snapshot(io.BytesIO(current))
    if sha(archive.read_bytes()) != archive_sha256 or sha(aggregate.read_bytes()) != aggregate_sha256:
        raise ValueError("original evidence changed during compaction")
    return dict(schema="hepta.image-artifact-compaction-receipt.v2",
        original_archive=dict(bytes=len(original), sha256=archive_sha256),
        original_aggregate_sha256=aggregate_sha256, original_records_rewritten=False,
        compact_archive=dict(file=target.name, bytes=target.stat().st_size, sha256=sha(target.read_bytes())),
        unchanged_cap_bytes=LIMIT, cap_passed=True, subset_sha256=report["subset_sha256"],
        first_eight_test_indices=indices, first_eight_raw_pixels_sha256=sha(test["images.u8"][:8*784]),
        original_inputs_unchanged=True, arms=arms,
        unchanged_members={n: dict(bytes=len(raw), sha256=sha(raw)) for n, raw in members.items()
                           if n not in replacements},
        strict_weights_only_snapshot_reload=True, training_steps=0, model_forward_calls=0,
        full_image_evaluations=0, qualification_reruns=0,
        scope="Derived artifact compaction only; original metrics, qualifications and failed receipt remain unchanged.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "archive-sha256", "aggregate", "aggregate-sha256",
                 "source-freeze-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    freeze = verify_sources(ROOT, args.source_freeze_sha256)
    torch.set_num_threads(2)
    started = time.perf_counter()
    result = compact_archive(args.archive, args.archive_sha256, args.aggregate,
                             args.aggregate_sha256, args.output)
    result.update(source_freeze_sha256=freeze, python=platform.python_version(),
                  torch=torch.__version__, elapsed_seconds=time.perf_counter()-started,
                  argv=[sys.executable, "-B"] + sys.argv)
    (Path(args.output) / "COMPACTION_RECEIPT.json").write_bytes(canonical(result))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
