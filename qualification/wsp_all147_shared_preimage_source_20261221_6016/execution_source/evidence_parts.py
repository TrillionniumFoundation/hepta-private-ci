"""Same-child raw retention into four bounded ZIP_STORED groups.

A completed retention attempt creates every group once. An empty ZIP is an
explicit empty group, never a fabricated scientific result. A failed attempt
may leave only a prefix of parts. No retry or padding.
"""
import hashlib
import io
import json
import os
import stat
import zipfile
from pathlib import Path

PART_CAP = 4194304
TOTAL_RAW_CAP = 18 * 1024 * 1024


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write_once(path, raw):
    need(type(raw) is bytes and len(raw) <= PART_CAP, "normal per-file4MiB cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        done = 0
        while done < len(raw):
            size = os.write(fd, raw[done:])
            need(size > 0, "positive actual partial write")
            done += size
        os.fsync(fd)
    finally:
        os.close(fd)
    need(Path(path).read_bytes() == raw, "whole retained part readback")
    return pin(raw)


def retain_once(root):
    root = Path(root)
    candidates = [root / "CLAIM.json", root / "CLOUD_BEFORE.json"]
    for directory in ("control", "entry", "scientific"):
        folder = root / directory
        need(folder.is_dir() and not folder.is_symlink(), "original output directory")
        for item in sorted(folder.iterdir()):
            need(item.is_file() and not item.is_symlink(), "no nested or symlink raw output")
            candidates.append(item)
    need(len(candidates) <= 48 and len(set(candidates)) == len(candidates), "fixed small raw namespace")
    groups = [[], [], [], []]
    total, all_rows = 0, []
    for path in candidates:
        before = path.stat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_uid == os.getuid() and 0 <= before.st_size <= PART_CAP,
             "bounded single-link original raw file")
        raw = path.read_bytes()
        after = path.stat()
        need(len(raw) == before.st_size and all(getattr(before, k) == getattr(after, k) for k in
             ("st_ino", "st_dev", "st_size", "st_mtime_ns", "st_ctime_ns")), "stable complete raw read")
        total += len(raw)
        need(total <= TOTAL_RAW_CAP, "all raw bytes bounded, including failures")
        name = path.relative_to(root).as_posix()
        group = 3
        if name.startswith("scientific/STATE_") and name.endswith(".bin"):
            page = int(path.stem[6:])
            need(0 <= page < 10, "fixed state-page namespace")
            group = min(page // 4, 2)
        row = {"path": name, **pin(raw), "part": group}
        groups[group].append((row, raw))
        all_rows.append(row)
    parts = []
    for number, members in enumerate(groups):
        need(sum(len(raw) for _, raw in members) + 512 * len(members) + 22 <= PART_CAP,
             "fixed ZIP group worst-case metadata and payload cap")
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
            for row, raw in members:
                info = zipfile.ZipInfo(row["path"], date_time=(2026, 12, 21, 0, 0, 0))
                info.compress_type = zipfile.ZIP_STORED
                info.external_attr = 0o600 << 16
                archive.writestr(info, raw)
        payload = stream.getvalue()
        need(len(payload) <= PART_CAP, "actual ZIP cap without assumed compression")
        with zipfile.ZipFile(io.BytesIO(payload), "r") as verify:
            need(verify.namelist() == [row["path"] for row, _ in members], "complete exact group namespace")
            for row, raw in members:
                need(verify.read(row["path"]) == raw, "every original group member round trip")
        name = f"OUTPUTS.part{number}.zip"
        part_pin = write_once(root / name, payload)
        parts.append({"path": name, **part_pin, "original_members": len(members),
                      "original_bytes": sum(len(raw) for _, raw in members),
                      "empty_group_contains_no_scientific_observation": len(members) == 0})
    index = {"schema": "hepta.shared147.complete-four-part-raw-retention.v1",
        "parts": parts, "files": all_rows, "raw_bytes": total,
        "archive_bytes": sum(p["bytes"] for p in parts), "ZIP_compression": "STORED",
        "each_part_cap": PART_CAP, "normal_collection_total_cap": 33554432,
        "partial_files_are_retained_and_not_labelled_complete_science": True,
        "no_raw_data_discarded_or_recomputed": True,
        "index_and_final_completion_self_excluded": True}
    data = (json.dumps(index, sort_keys=True, separators=(",", ":")) + "\n").encode()
    need(len(data) <= 131072, "complete48-member index has its own fixed128KiB cap")
    index_pin = write_once(root / "COLLECTION_INDEX.json", data)
    return index, index_pin
