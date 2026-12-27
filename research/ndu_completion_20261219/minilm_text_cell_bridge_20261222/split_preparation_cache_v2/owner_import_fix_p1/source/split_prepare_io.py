"""Bounded split-material IO. No subprocess, network, compiler, model, or removal."""
from pathlib import Path, PurePosixPath
from hashlib import sha1, sha256
import gzip
import json
import os
import stat
import time
import zlib

ROOT = Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
SOURCE = ROOT / "prepare_source_v1"
PART = 32 << 20
FREE = 12 << 30
OWNER_PIN = {"bytes": 18154, "sha256":
    "e4c1b17976b1079e768fc92ebabad290b52dbdbbeb918ee3e5f345f911ccda16"}
LICENSE = "checkout_v1/codex-rs/vendor/bubblewrap/LICENSE"
LIMITS = {
    "locate": (810, 870, 3 << 30, 0),
    "pack": (810, 870, 4 << 30, 512 << 20),
    "install": (1110, 1170, 4 << 30, 512 << 20),
    "pack_build": (1110, 1170, 6 << 30, 1280 << 20),
    "receive_build": (1110, 1170, 6 << 30, 1280 << 20),
    "git_export": (810, 870, 2 << 30, 256 << 20),
}


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def unique(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, "duplicate_JSON_key")
        result[k] = v
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("constant")))


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def relative(value):
    p = PurePosixPath(value)
    need(type(value) is str and value and not p.is_absolute()
         and str(p) == value and len(value) <= 512
         and all(x not in ("", ".", "..") for x in p.parts)
         and "\0" not in value and "\\" not in value, "safe_relative")
    return p


def valid_pin(value, cap):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= cap
         and type(value["sha256"]) is str and len(value["sha256"]) == 64
         and set(value["sha256"]) <= set("0123456789abcdef"), "whole_pin")


def complete_H(h):
    need(type(h) is dict and type(h.get("exit_code")) is int and h["exit_code"] == 0
         and type(h.get("job_id")) is str and h["job_id"]
         and type(h.get("request_digest")) is str and len(h["request_digest"]) == 64
         and all(h.get(k) is True for k in ("complete", "durable", "terminal_confirmed",
              "stdout_eof", "stderr_eof")), "accepted_original_H0")


class IO:
    def __init__(self, mode):
        need(mode in LIMITS, "fixed_operation")
        self.mode = mode
        self.started = time.monotonic()
        w, f, self.read_cap, self.write_cap = LIMITS[mode]
        self.work, self.final = self.started + w, self.started + f
        self.deadline = self.work
        self.read_bytes = self.read_requested = self.read_calls = 0
        self.write_bytes = self.write_calls = self.opens = self.metadata_calls = 0
        self.free_calls = 0
        self.close_errors = []
        self.external_write_upper = 0
        self.writes = []
        self.reads = []

    def check(self):
        need(time.monotonic() < self.deadline, "absolute_operation_deadline")

    def close(self, fd, primary=None):
        try:
            os.close(fd)
        except BaseException as exc:
            self.close_errors.append({"type": type(exc).__name__, "message": str(exc)[:512]})
            if primary is None:
                raise

    def close_many(self, fds, primary=None):
        first = primary
        raised = None
        for fd in fds:
            if fd is None:
                continue
            try:
                self.close(fd, first)
            except BaseException as exc:
                if first is None:
                    first, raised = exc, exc
        if primary is None and raised is not None:
            raise raised

    def meta(self, name, fd=None):
        self.check()
        self.metadata_calls += 1
        need(self.metadata_calls <= 2000000, "metadata_call_cap")
        return os.stat(name, dir_fd=fd, follow_symlinks=False)

    def parent(self, path):
        path = Path(path)
        need(path.is_absolute() and str(path) == str(PurePosixPath(path))
             and ".." not in path.parts, "absolute_parent_path")
        self.check()
        need(self.opens < 2000000, "fd_open_cap")
        fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        self.opens += 1
        try:
            for part in path.parts[1:-1]:
                self.check()
                need(self.opens < 2000000, "fd_open_cap")
                nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                self.opens += 1
                old, fd = fd, nxt
                self.close(old)
                need(self.opens <= 2000000, "fd_open_cap")
            return fd
        except BaseException as exc:
            self.close(fd, exc)
            raise

    def read(self, path, cap, keep=False, consume=None, allow_multiple_links=False):
        self.check()
        parent = self.parent(path)
        fd = None
        primary = None
        digest, chunks, size = sha256(), [], 0
        try:
            before = self.meta(Path(path).name, parent)
            need(stat.S_ISREG(before.st_mode) and (before.st_nlink == 1 or allow_multiple_links)
                 and 0 <= before.st_size <= cap, "ordinary_bounded_input")
            need(self.opens < 2000000, "fd_open_cap")
            fd = os.open(Path(path).name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
            self.opens += 1
            need(self.opens <= 2000000, "fd_open_cap")
            need(stamp(os.fstat(fd)) == stamp(before), "opened_input_identity")
            while size < before.st_size:
                self.check()
                amount = min(1 << 20, before.st_size - size)
                need(self.read_requested + amount <= 8 << 30
                     and self.read_bytes + amount <= self.read_cap
                     and self.read_calls < 250000, "read_budget")
                self.read_requested += amount
                self.read_calls += 1
                block = os.read(fd, amount)
                self.read_bytes += len(block)
                need(block, "premature_EOF")
                size += len(block)
                digest.update(block)
                if keep:
                    chunks.append(block)
                if consume is not None:
                    consume(block)
            need(self.read_requested + 1 <= 8 << 30 and self.read_calls < 250000
                 and self.read_bytes + 1 <= self.read_cap, "EOF_budget")
            self.read_requested += 1
            self.read_calls += 1
            extra = os.read(fd, 1)
            self.read_bytes += len(extra)
            need(extra == b"" and self.read_bytes <= self.read_cap
                 and stamp(os.fstat(fd)) == stamp(before), "complete_stable_input")
            need(stamp(self.meta(Path(path).name, parent)) == stamp(before), "same_named_input")
        except BaseException as exc:
            primary = exc
            raise
        finally:
            self.close_many((fd, parent), primary)
        value = {"pin": {"bytes": size, "sha256": digest.hexdigest()},
                 "metadata": stamp(before)}
        return value, b"".join(chunks)

    def json(self, path, expected=None, cap=16 << 20):
        row, raw = self.read(path, cap, keep=True)
        need(expected is None or row["pin"] == expected, "fixed_JSON_pin")
        return decode(raw), row, raw

    def link(self, path):
        parent = self.parent(path)
        primary = None
        try:
            before = self.meta(Path(path).name, parent)
            need(stat.S_ISLNK(before.st_mode), "only_declared_license_link")
            raw = os.readlink(Path(path).name, dir_fd=parent).encode()
            need(raw == b"COPYING" and stamp(self.meta(Path(path).name, parent)) == stamp(before),
                 "source_license_payload")
            return {"pin": pin(raw), "metadata": stamp(before)}, raw
        except BaseException as exc:
            primary = exc
            raise
        finally:
            self.close(parent, primary)

    def free(self):
        self.check()
        self.free_calls += 1
        need(self.free_calls <= 20000, "free_observation_cap")
        target = ROOT if os.path.lexists(ROOT) else ROOT.parent
        s = os.statvfs(target)
        remaining = self.write_cap - self.write_bytes
        required = FREE + max(0, remaining)
        available = s.f_bavail * s.f_frsize
        need(available >= required, "original_12GiB_plus_remaining_write_headroom")
        return {"available": available, "required": required, "reservation": False}

    def mkdirs(self, path):
        path = Path(path)
        need(path == ROOT or path.is_relative_to(ROOT), "owned_directory_path")
        self.check()
        need(self.opens < 2000000, "fd_open_cap")
        fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        self.opens += 1
        primary = None
        try:
            parts = path.parts[1:]
            for i, part in enumerate(parts):
                current = Path("/").joinpath(*parts[:i+1])
                if current == ROOT or current.is_relative_to(ROOT):
                    try:
                        os.mkdir(part, 0o700, dir_fd=fd)
                        os.fsync(fd)
                    except FileExistsError:
                        pass
                need(self.opens < 2000000, "fd_open_cap")
                nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                self.opens += 1
                old, fd = fd, nxt
                self.close(old)
                need(self.opens <= 2000000, "fd_open_cap")
                if current == ROOT:
                    s = os.fstat(fd)
                    need(s.st_uid == os.getuid() and s.st_mode & 0o7777 == 0o700,
                         "private_owned_root")
                self.check()
            return fd
        except BaseException as exc:
            primary = exc
            self.close(fd, primary)
            raise

    def new_dir(self, path):
        created_parent = self.mkdirs(Path(path).parent)
        self.close(created_parent)
        parent = self.parent(path)
        primary = None
        try:
            os.mkdir(Path(path).name, 0o700, dir_fd=parent)
            os.fsync(parent)
        except BaseException as exc:
            primary = exc
            raise
        finally:
            self.close(parent, primary)

    def open_new(self, path, total, mode=0o644):
        self.check()
        need(0 <= total <= self.write_cap - self.write_bytes - self.external_write_upper, "remaining_writer_bytes")
        self.free()
        parent = self.mkdirs(Path(path).parent)
        fd = None
        primary = None
        try:
            need(self.opens < 2000000 and len(self.writes) < 14000, "new_file_open_and_count_cap")
            fd = os.open(Path(path).name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=parent)
            self.opens += 1
            need(self.opens <= 2000000, "fd_open_cap")
            row = {"path": str(path), "expected_bytes": total, "written_bytes": 0,
                   "complete": False, "pin": None, "metadata": None}
            self.writes.append(row)
            need(len(self.writes) <= 14000, "fixed_write_file_cap")
            return fd, parent, row, sha256(), mode
        except BaseException as exc:
            primary = exc
            self.close_many((fd, parent), primary)
            raise

    def append(self, handle, raw):
        fd, parent, row, digest, mode = handle
        self.check()
        need(len(raw) <= self.write_cap - self.write_bytes - self.external_write_upper
             and row["written_bytes"] + len(raw) <= row["expected_bytes"], "write_prefix_bound")
        view = memoryview(raw)
        while view:
            self.check()
            need(self.write_calls < 250000, "write_call_cap")
            self.write_calls += 1
            n = os.write(fd, view)
            self.write_bytes += n
            row["written_bytes"] += n
            digest.update(view[:n])
            need(0 < n <= len(view), "short_write_progress")
            view = view[n:]

    def finish(self, handle, expected=None):
        fd, parent, row, digest, mode = handle
        primary = None
        try:
            need(row["written_bytes"] == row["expected_bytes"], "complete_new_file")
            value = {"bytes": row["written_bytes"], "sha256": digest.hexdigest()}
            need(expected is None or value == expected, "new_whole_pin")
            os.fchmod(fd, mode)
            os.fsync(fd)
            row["pin"] = value
            row["metadata"] = stamp(os.fstat(fd))
            os.fsync(parent)
        except BaseException as exc:
            primary = exc
            raise
        finally:
            self.close_many((fd, parent), primary)
        observed, _ = self.read(row["path"], row["expected_bytes"])
        need(observed["pin"] == row["pin"] and observed["metadata"] == row["metadata"],
             "full_destination_readback")
        row["complete"] = True
        return row

    def put(self, path, raw, mode=0o644):
        handle = self.open_new(path, len(raw), mode)
        try:
            self.append(handle, raw)
        except BaseException as exc:
            self.close(handle[0], exc)
            self.close(handle[1], exc)
            raise
        return self.finish(handle, pin(raw))

    def symlink(self, path, raw):
        need(Path(path) == ROOT / LICENSE and raw == b"COPYING"
             and self.write_bytes + len(raw) + self.external_write_upper <= self.write_cap,
             "only_fixed_output_symlink")
        self.free()
        need(self.write_calls < 250000 and len(self.writes) < 14000,
             "symlink_call_and_prefix_cap")
        parent = self.mkdirs(Path(path).parent)
        primary = None
        row = {"path": str(path), "expected_bytes": len(raw), "written_bytes": 0,
               "created": False, "complete": False, "pin": None, "metadata": None}
        self.writes.append(row)
        try:
            self.write_calls += 1
            os.symlink("COPYING", Path(path).name, dir_fd=parent)
            self.write_bytes += len(raw)
            row.update(created=True, written_bytes=len(raw), pin=pin(raw))
            os.fsync(parent)
        except BaseException as exc:
            primary = exc
            raise
        finally:
            self.close(parent, primary)
        observed, value = self.link(path)
        need(value == raw, "written_license_readback")
        row.update(metadata=observed["metadata"], complete=True)
        return row

    def report(self):
        return {"returned_bytes": self.read_bytes, "requested_bytes": self.read_requested,
                "read_calls": self.read_calls, "write_bytes": self.write_bytes,
                "write_calls": self.write_calls, "external_write_upper": self.external_write_upper,
                "opens": self.opens,
                "metadata_calls": self.metadata_calls, "free_observations": self.free_calls,
                "close_errors": list(self.close_errors),
                "wall_seconds": time.monotonic() - self.started}


def verify_content(spec, raw):
    need(len(raw) == spec["bytes"], "material_exact_length")
    if spec.get("sha256") is not None:
        need(sha256(raw).hexdigest() == spec["sha256"], "material_expected_SHA256")
    if spec.get("git_blob") is not None:
        need(sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
             == spec["git_blob"], "material_expected_Git_blob")
    if spec["mode"] == "120000":
        need(spec["path"] == LICENSE and raw == b"COPYING", "only_source_symlink")
    return pin(raw)


def unpack_part(raw, expected_bytes):
    need(0 <= expected_bytes <= PART, "part_raw_bound")
    decoder = zlib.decompressobj(31)
    result = decoder.decompress(raw, expected_bytes + 1)
    need(len(result) == expected_bytes and decoder.eof and not decoder.unconsumed_tail
         and not decoder.unused_data, "complete_single_gzip_member_CRC_size")
    return result
