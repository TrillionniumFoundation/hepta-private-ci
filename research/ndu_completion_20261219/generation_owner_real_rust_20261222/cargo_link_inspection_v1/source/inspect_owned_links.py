"""Metadata-only inspection of one closed, owned Cargo assets directory."""
import json
import os
import stat
import sys
import time

START = time.monotonic()
ROOT = "/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/execution_assets_v1"
CAPS = {"work_seconds": 20, "final_seconds": 25, "entries": 100000,
        "directories": 30000, "directory_opens": 30016, "depth": 64,
        "name_bytes": 255, "relative_bytes": 4096, "readlink_bytes": 4096,
        "links": 256, "link_record_bytes": 524288,
        "one_failure_record_slack_bytes": 65536, "stdout_bytes": 1048576}
COUNTS = dict.fromkeys(("entries", "directories", "directory_next_calls",
    "directory_open_attempts", "directory_open_returns",
    "lstat_calls", "fstat_calls", "scandir_attempts", "scandir_returns", "regular_paths", "regular_bytes_by_path",
    "readlink_attempts", "readlink_returns", "readlink_returned_bytes",
    "link_record_bytes", "fd_close_attempts", "fd_close_returns",
    "iterator_close_attempts", "iterator_close_returns", "other_types"), 0)
LINKS, CLEANUP = [], []
ACTIVE = {"relative": "", "stage": "startup"}


class GateError(RuntimeError):
    pass


def need(value, code):
    if not value:
        raise GateError(code)


def tick():
    need(time.monotonic() - START <= CAPS["work_seconds"], "work_deadline")


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("ascii")


def failure(exc, scope):
    return {"type": type(exc).__name__, "errno": getattr(exc, "errno", None),
            "code": str(exc) if isinstance(exc, GateError) else "system_call",
            "scope": scope}


def metadata(st):
    return {"dev": st.st_dev, "ino": st.st_ino, "mode": st.st_mode,
            "uid": st.st_uid, "gid": st.st_gid, "nlink": st.st_nlink,
            "size": st.st_size, "mtime_ns": st.st_mtime_ns,
            "ctime_ns": st.st_ctime_ns}


def identity(value):
    return {key: value[key] for key in ("dev", "ino", "mode", "uid", "gid")}


def close_fd(fd, depth):
    COUNTS["fd_close_attempts"] += 1
    try:
        os.close(fd)
        COUNTS["fd_close_returns"] += 1
        return True
    except BaseException as exc:
        CLEANUP.append(failure(exc, {"kind": "directory_fd", "depth": depth}))
        return False


def fstat_fd(fd):
    COUNTS["fstat_calls"] += 1
    return os.fstat(fd)


def lstat_at(name, fd):
    COUNTS["lstat_calls"] += 1
    return os.stat(name, dir_fd=fd, follow_symlinks=False)


def open_dir(name, parent=None):
    tick()
    need(COUNTS["directory_open_attempts"] < CAPS["directory_opens"],
         "directory_open_cap")
    COUNTS["directory_open_attempts"] += 1
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW |
                 os.O_CLOEXEC, dir_fd=parent)
    COUNTS["directory_open_returns"] += 1
    return fd


def open_root():
    fd = open_dir("/")
    chain = [{"component": "/", "identity": identity(metadata(fstat_fd(fd)))}]
    try:
        for index, component in enumerate(ROOT.split("/")[1:], 1):
            tick()
            ACTIVE.update(relative="", stage="root_component_" + str(index))
            before = lstat_at(component, fd)
            need(stat.S_ISDIR(before.st_mode), "ancestor_not_ordinary_directory")
            child = open_dir(component, fd)
            try:
                opened = fstat_fd(child)
                need(metadata(before) == metadata(opened) ==
                     metadata(lstat_at(component, fd)), "ancestor_open_changed")
                need(stat.S_ISDIR(opened.st_mode), "opened_ancestor_not_directory")
                chain.append({"component": component,
                              "identity": identity(metadata(opened))})
            except BaseException:
                close_fd(child, -index)
                raise
            closed = close_fd(fd, -index)
            fd = child
            need(closed, "ancestor_close_failed")
        return fd, chain
    except BaseException:
        close_fd(fd, -99)
        raise


def walk(fd, relative, depth):
    tick()
    need(depth <= CAPS["depth"], "directory_depth_cap")
    need(COUNTS["directories"] < CAPS["directories"], "directory_count_cap")
    COUNTS["directories"] += 1
    first = metadata(fstat_fd(fd))
    need(stat.S_ISDIR(first["mode"]), "walk_not_ordinary_directory")
    COUNTS["scandir_attempts"] += 1
    iterator = os.scandir(fd)
    COUNTS["scandir_returns"] += 1
    seen = set()
    primary = None
    iterator_closed = True
    try:
        while True:
            tick()
            need(COUNTS["entries"] < CAPS["entries"], "entry_cap_before_next")
            COUNTS["directory_next_calls"] += 1
            try:
                entry = next(iterator)
            except StopIteration:
                break
            COUNTS["entries"] += 1
            name = entry.name
            child_relative = relative + "/" + name if relative else name
            ACTIVE.update(relative=child_relative, stage="entry_metadata")
            need(name not in seen, "duplicate_directory_entry")
            seen.add(name)
            need(0 < len(os.fsencode(name)) <= CAPS["name_bytes"], "name_bytes_cap")
            need(len(os.fsencode(child_relative)) <= CAPS["relative_bytes"],
                 "relative_bytes_cap")
            before = lstat_at(name, fd)
            saved = metadata(before)
            if stat.S_ISLNK(before.st_mode):
                need(len(LINKS) < CAPS["links"], "link_count_cap_before_read")
                ACTIVE["stage"] = "readlink"
                COUNTS["readlink_attempts"] += 1
                raw = os.readlink(os.fsencode(name), dir_fd=fd)
                COUNTS["readlink_returns"] += 1
                COUNTS["readlink_returned_bytes"] += len(raw)
                need(len(raw) <= CAPS["readlink_bytes"], "readlink_bytes_cap")
                after = metadata(lstat_at(name, fd))
                need(saved == after, "symlink_metadata_changed")
                record = {"relative": child_relative, "type": "symlink",
                          "raw_readlink_text": os.fsdecode(raw),
                          "raw_readlink_hex": raw.hex(), "raw_readlink_bytes": len(raw),
                          "metadata_before": saved, "metadata_after": after}
                count = len(encode(record))
                need(count <= CAPS["one_failure_record_slack_bytes"], "one_record_cap")
                LINKS.append(record)
                COUNTS["link_record_bytes"] += count
                need(COUNTS["link_record_bytes"] <= CAPS["link_record_bytes"],
                     "link_records_cap_after_retaining_last_record")
            elif stat.S_ISDIR(before.st_mode):
                child = open_dir(name, fd)
                try:
                    need(saved == metadata(fstat_fd(child)), "child_open_changed")
                    walk(child, child_relative, depth + 1)
                    need(saved == metadata(lstat_at(name, fd)), "child_path_changed")
                finally:
                    closed = close_fd(child, depth + 1)
                need(closed, "child_directory_close_failed")
            elif stat.S_ISREG(before.st_mode):
                COUNTS["regular_paths"] += 1
                COUNTS["regular_bytes_by_path"] += before.st_size
                need(saved == metadata(lstat_at(name, fd)), "regular_metadata_changed")
            else:
                COUNTS["other_types"] += 1
                raise GateError("unsupported_entry_type")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        COUNTS["iterator_close_attempts"] += 1
        try:
            iterator.close()
            COUNTS["iterator_close_returns"] += 1
        except BaseException as exc:
            iterator_closed = False
            CLEANUP.append(failure(exc, {"kind": "scandir", "depth": depth}))
        if primary is None:
            need(iterator_closed, "iterator_close_failed")
    ACTIVE.update(relative=relative, stage="directory_final_metadata")
    need(first == metadata(fstat_fd(fd)), "directory_metadata_changed")


def main():
    report = {"schema": "ndu.owner.cargo-link-metadata-inspection.v1",
              "root": ROOT, "scan_verified_before_stdout": False,
              "first_error": None, "cleanup_errors": CLEANUP,
              "links": LINKS, "counts": COUNTS, "caps": CAPS,
              "regular_payload_opens": 0, "symlink_target_opens": 0,
              "child_processes_started": 0,
              "success_requires_actual_exit_zero_after_stdout_flush": True}
    fd = None
    try:
        need(len(sys.argv) == 1, "no_caller_selected_paths")
        fd, chain = open_root()
        report["ancestor_identities_before"] = chain
        report["root_metadata_before"] = metadata(fstat_fd(fd))
        walk(fd, "", 0)
        report["root_metadata_after"] = metadata(fstat_fd(fd))
        need(report["root_metadata_before"] == report["root_metadata_after"],
             "root_metadata_changed")
        again, after_chain = open_root()
        try:
            need(chain == after_chain, "ancestor_identity_changed")
            need(report["root_metadata_before"] == metadata(fstat_fd(again)),
                 "root_path_identity_changed")
        finally:
            closed = close_fd(again, 0)
        need(closed, "root_recheck_close_failed")
        report["ancestor_identities_after"] = after_chain
        tick()
        report["scan_verified_before_stdout"] = True
    except BaseException as exc:
        report["first_error"] = failure(exc, dict(ACTIVE))
    finally:
        if fd is not None:
            close_fd(fd, 0)
    if CLEANUP:
        report["scan_verified_before_stdout"] = False
    report["elapsed_seconds_before_stdout"] = time.monotonic() - START
    raw = encode(report) + b"\n"
    if len(raw) > CAPS["stdout_bytes"]:
        sys.stderr.write('{"error":"inspection_stdout_cap"}\n')
        return 1
    try:
        written = sys.stdout.buffer.write(raw)
        need(written == len(raw), "stdout_short_write")
        sys.stdout.buffer.flush()
    except BaseException as exc:
        sys.stderr.write(json.dumps(failure(exc, "stdout_flush")) + "\n")
        return 1
    if time.monotonic() - START > CAPS["final_seconds"]:
        sys.stderr.write('{"error":"inspection_final_deadline_after_stdout_flush"}\n')
        return 1
    return 0 if report["scan_verified_before_stdout"] and report["first_error"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
