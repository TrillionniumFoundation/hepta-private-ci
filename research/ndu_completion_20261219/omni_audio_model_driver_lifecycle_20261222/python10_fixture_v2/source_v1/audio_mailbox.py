"""Private one-request business files; no process, network, or model owner."""
import hashlib
import json
import os
from pathlib import Path
import stat
from full_common import require

NAMES = {"READY.json", "REQUEST.json", "CANCEL.json", "OWNER_READY.json", "OWNER_TERMINAL.json", "ATTACH.json", "OWNER_ATTACHED.json"}
CAP = 65536


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


class Mailbox:
    """Root is newly owned by the original launcher. No rename, unlink or retry."""
    def __init__(self, root):
        self.path = Path(root)
        require(self.path.is_absolute() and ".." not in self.path.parts,
                "absolute_audio_mailbox")
        self.fd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            st = os.fstat(self.fd)
            require(stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid() and
                    stat.S_IMODE(st.st_mode) == 0o700, "private_audio_mailbox")
            self.directory = (st.st_dev, st.st_ino, st.st_uid, st.st_mode)
        except BaseException:
            os.close(self.fd)
            raise
        self.read_calls = self.read_bytes = self.write_calls = self.write_bytes = 0

    def check(self):
        st = os.fstat(self.fd)
        path = os.stat(self.path, follow_symlinks=False)
        require((st.st_dev, st.st_ino, st.st_uid, st.st_mode) == self.directory and
                (path.st_dev, path.st_ino, path.st_uid, path.st_mode) == self.directory,
                "audio_mailbox_directory_unchanged")

    def _read(self, name, cap, missing=False):
        self.check()
        self.read_calls += 1
        require(self.read_calls <= 20000 and self.read_bytes <= 4 << 20, "audio_mailbox_read_budget")
        try:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self.fd)
        except FileNotFoundError:
            if missing:
                return None
            raise
        try:
            before = os.fstat(fd)
            require(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid() and
                    before.st_nlink == 1 and stat.S_IMODE(before.st_mode) == 0o600 and
                    before.st_size <= cap, "ordinary_audio_business_file")
            remaining = (4 << 20) - self.read_bytes
            require(before.st_size + 1 <= remaining, "audio_mailbox_byte_reservation")
            raw = b""
            while True:
                remaining = (4 << 20) - self.read_bytes
                require(remaining > 0, "audio_mailbox_eof_reservation")
                block = os.read(fd, min(4096, cap + 1 - len(raw), remaining))
                self.read_bytes += len(block)
                require(self.read_bytes <= 4 << 20, "audio_mailbox_total_bytes")
                raw += block
                require(len(raw) <= cap, "audio_mailbox_member_size")
                if not block:
                    break
            after = os.fstat(fd)
            path = os.stat(name, dir_fd=self.fd, follow_symlinks=False)
            require(stamp(before) == stamp(after) == stamp(path) and
                    len(raw) == before.st_size, "audio_business_file_stable")
            return raw
        finally:
            os.close(fd)

    def read(self, name, missing=True):
        require(name in NAMES, "audio_business_name")
        marker = self._read(name + ".closed", 0, missing=missing)
        if marker is None:
            return None
        require(marker == b"", "closed_marker_empty")
        raw = self._read(name, CAP)
        value = json.loads(raw)
        require(type(value) is dict and canonical(value) == raw, "canonical_audio_business_json")
        return value, pin(raw)

    def write(self, name, value):
        require(name in NAMES, "audio_business_name")
        raw = canonical(value)
        frozen = json.loads(raw)
        require(len(raw) <= CAP and self.write_calls < 10 and
                self.write_bytes + len(raw) <= 5 * CAP, "audio_mailbox_write_budget")
        self.check()
        self.write_calls += 1
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=self.fd)
        try:
            os.fchmod(fd, 0o600)
            count = 0
            while count < len(raw):
                n = os.write(fd, raw[count:])
                require(n > 0, "audio_business_write_progress")
                count += n
                self.write_bytes += n
            os.fsync(fd)
        finally:
            os.close(fd)
        require(self._read(name, CAP) == raw, "audio_business_full_readback")
        # Empty marker is created only after data fsync, close, and full readback.
        marker = os.open(name + ".closed", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=self.fd)
        try:
            os.fchmod(marker, 0o600)
            os.fsync(marker)
        finally:
            os.close(marker)
        os.fsync(self.fd)
        require(self.read(name, missing=False) == (frozen, pin(raw)), "audio_committed_readback")
        return pin(raw)

    def close(self):
        if self.fd is not None:
            try:
                self.check()
            finally:
                fd, self.fd = self.fd, None
                os.close(fd)
