"""ECHILD-only original-byte archives; partial containers are retained and counted."""
import hashlib
import os
import stat
import zipfile
from actions_io import Failure, bounded_read, identity, put, raw_json
from transport_binding import require
from transport_limits import ARCHIVE_NAMES, CAPS, DELIVERY_NAME

BODY_CAP = 31 * 1024 * 1024
ORIGINAL_CAP = CAPS["actual_bytes"] + CAPS["static_bytes"]


def stage_inventory(root):
    rows, entries, actual_count, static_count, actual_bytes, static_bytes = [], 0, 0, 0, 0, 0
    for path in sorted(root.rglob("*")):
        entries += 1
        require(entries <= 512, "STAGE_ENTRY_COUNT")
        mode = path.lstat().st_mode
        require(stat.S_ISDIR(mode) or stat.S_ISREG(mode), "STAGE_REGULAR_OR_DIRECTORY")
        if stat.S_ISREG(mode):
            name = path.relative_to(root).as_posix()
            require(name.isascii() and len(name) <= 240 and not any(
                part in ("", ".", "..") for part in name.split("/")), "STAGE_ARCHIVE_NAME")
            row = {"path": name, **identity(path)}
            rows.append(row)
            if name.startswith("actual/"):
                actual_count += 1
                actual_bytes += row["bytes"]
            else:
                static_count += 1
                static_bytes += row["bytes"]
            require(len(rows) <= CAPS["stage_files"], "STAGE_FILE_COUNT")
    require(actual_count <= CAPS["actual_files"] and actual_bytes <= CAPS["actual_bytes"]
            and static_count <= CAPS["static_files"] and static_bytes <= CAPS["static_bytes"],
            "ACTUAL_STATIC_SEPARATE_CAPS")
    return rows


def grouping(rows):
    groups, current, bound = [], [], 4096
    for row in rows:
        size = row["bytes"] + 512 + 2 * len(row["path"])
        require(size + 4096 <= BODY_CAP, "ONE_MEMBER_ARCHIVE_BOUND")
        if current and bound + size > BODY_CAP:
            groups.append((current, bound))
            current, bound = [], 4096
        current.append(row)
        bound += size
    groups.append((current, bound))
    require(len(groups) <= 4, "FOUR_ARCHIVE_GROUP_BOUND")
    while len(groups) < 4:
        groups.append(([], 4096))
    require(sum(bound for _, bound in groups) <= CAPS["archive_total_bytes"], "ARCHIVE_PLAN_TOTAL")
    return groups


class BoundedStream:
    """Account high-water bytes before writes; seeks cannot refund any allocation."""
    def __init__(self, stream, limit, shared):
        self.stream, self.limit, self.shared, self.high = stream, limit, shared, 0

    def tell(self):
        return self.stream.tell()

    def seek(self, offset, whence=0):
        require(type(offset) is int and whence in (0, 1), "ARCHIVE_SEEK_MODE")
        target = offset if whence == 0 else self.tell() + offset
        require(0 <= target <= self.high, "ARCHIVE_NO_HOLES")
        return self.stream.seek(target)

    def write(self, data):
        end = self.tell() + len(data)
        extra = max(0, end - self.high)
        require(end <= self.limit and self.shared["allocated"] + extra <= CAPS["archive_total_bytes"],
                "ARCHIVE_PREWRITE_BYTES")
        self.high = max(self.high, end)
        self.shared["allocated"] += extra
        view = memoryview(data)
        while view:
            amount = self.stream.write(view)
            require(type(amount) is int and 0 < amount <= len(view), "ARCHIVE_SHORT_WRITE")
            view = view[amount:]
        return len(data)

    def flush(self):
        return self.stream.flush()


def write_zip(root, destination, rows, bound, shared):
    failure, stream, archive = Failure(), None, None
    try:
        fd = os.open(destination, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            stream = os.fdopen(fd, "w+b", buffering=0)
        except BaseException as error:
            failure.remember("archive.fdopen", error)
            failure.attempt("archive.close_unwrapped_fd", lambda: os.close(fd))
            failure.raise_first()
        archive = zipfile.ZipFile(BoundedStream(stream, bound, shared), "w",
                                  compression=zipfile.ZIP_STORED, allowZip64=False)
        for row in rows:
            raw = bounded_read(root / row["path"])
            require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                    "ARCHIVE_MEMBER_BEFORE_EXACT")
            item = zipfile.ZipInfo(row["path"], date_time=(1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_STORED
            item.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(item, raw)
    except BaseException as error:
        failure.remember("archive.write", error)
    finally:
        if archive is not None:
            failure.attempt("archive.close", archive.close)
        if stream is not None:
            failure.attempt("archive.flush", stream.flush)
            failure.attempt("archive.fsync", lambda: os.fsync(stream.fileno()))
            failure.attempt("archive.stream_close", stream.close)
    failure.raise_first()
    result = identity(destination, bound)
    return {"name": destination.name, **result, "archive_complete": True, "members": rows,
            "member_bytes": sum(row["bytes"] for row in rows), "empty_group": not rows,
            "prewrite_archive_bound_bytes": bound}


def retain_archives(root, destination, failure, scientific, quiescent, started, elapsed):
    require(quiescent, "ECHILD_REQUIRED_BEFORE_ARCHIVE")
    require(all(not (destination / name).exists() and not (destination / name).is_symlink()
                for name in ARCHIVE_NAMES + (DELIVERY_NAME,)), "DELIVERY_CREATE_ONLY")
    rows = stage_inventory(root)
    groups = grouping(rows)
    archived, incomplete, observations = [], [], []
    shared = {"allocated": 0}
    for name, (members, bound) in zip(ARCHIVE_NAMES, groups):
        try:
            archived.append(write_zip(root, destination / name, members, bound, shared))
        except BaseException as error:
            failure.remember("retention." + name, error)
            incomplete.append({"name": name, "archive_complete": False,
                               "planned_members": members, "planned_bound_bytes": bound})
        def observe_existing():
            path = destination / name
            if path.exists():
                return {"name": name, "exists": True, **identity(path, bound)}
            return {"name": name, "exists": False, "bytes": 0, "sha256": None}
        observed = failure.attempt("retention.observe." + name, observe_existing)
        observations.append(observed if observed is not None else {
            "name": name, "exists": None, "bytes": None, "sha256": None})
    failure.attempt("retention.originals_after", lambda: require(
        stage_inventory(root) == rows, "ARCHIVE_ORIGINALS_AFTER_EXACT"))
    all_files = sum(row["bytes"] for row in rows)
    known = all(row["bytes"] is not None for row in observations)
    observed_bytes = sum(row["bytes"] for row in observations) if known else None
    # Even an unreadable partial archive has a prior non-refundable high-water budget.
    accounted = shared["allocated"]
    if known:
        require(observed_bytes <= accounted <= CAPS["archive_total_bytes"], "ARCHIVE_ACCOUNTING")
    value = {"schema": "hepta.f64-residual32.delivery.v1", "scientific_passed": scientific,
             "complete_tree_quiescent": quiescent,
             "passed_before_final_exit": failure.primary is None and scientific is True,
             "final_authoritative_exit_and_remote_readback_required": True,
             "archives": archived, "incomplete_archives": incomplete,
             "archive_observations": observations, "original_files": len(rows),
             "original_bytes": all_files, "archive_bytes_observed": observed_bytes,
             "archive_bytes_accounted_high_water": accounted, "delivery_bytes": 0,
             "source_launch_file_reserved_bytes": 262144,
             "platform_logs_reserved_bytes": CAPS["platform_log_reserved_bytes"],
             "host_text_reserved_bytes": CAPS["host_text_bytes"],
             "worker_bytes_including_delivery_and_reserves": 0,
             "collect_bytes_including_platform_log_reserve": 0,
             "maximum_worker_bytes": CAPS["worker_with_archives_bytes"],
             "maximum_collect_bytes": CAPS["collect_with_platform_logs_bytes"],
             "elapsed_before_delivery": elapsed, "outer_started_monotonic": started,
             "zip_members_not_numerically_regenerated": True, **failure.record()}
    for _ in range(16):
        length = len(raw_json(value))
        worker = all_files + accounted + length + 262144 + CAPS["host_text_bytes"]
        collected = accounted + length + CAPS["platform_log_reserved_bytes"]
        if (value["delivery_bytes"] == length
                and value["worker_bytes_including_delivery_and_reserves"] == worker
                and value["collect_bytes_including_platform_log_reserve"] == collected):
            break
        value["delivery_bytes"] = length
        value["worker_bytes_including_delivery_and_reserves"] = worker
        value["collect_bytes_including_platform_log_reserve"] = collected
    else:
        raise ValueError("DELIVERY_SIZE_FIXPOINT")
    require(length <= CAPS["delivery_bytes"] and worker <= CAPS["worker_with_archives_bytes"]
            and collected <= CAPS["collect_with_platform_logs_bytes"], "INCLUSIVE_DELIVERY_CAP")
    result = put(destination, DELIVERY_NAME, value, CAPS["delivery_bytes"])
    return {"name": DELIVERY_NAME, **{k: result[k] for k in ("bytes", "sha256")},
            "archives": [{k: row[k] for k in ("name", "bytes", "sha256")} for row in archived],
            "incomplete_archives": incomplete}
