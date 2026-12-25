"""Offline fixtures only; no imported jieba code, build or installation."""
import base64
import csv
from email.parser import Parser
import hashlib
import io
from pathlib import Path, PurePosixPath
import tarfile
import time
from official_wheels import JIEBA_SOURCE, OfficialWheels
from loaded_closure import LoadedClosure

ROOT = "jieba-0.42.1"
DIST = "jieba-0.42.1.dist-info"
META = b"Metadata-Version: 2.1\nName: jieba\nVersion: 0.42.1\n"
WHEEL = b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def tar_bytes(entries):
    chunks = []
    for name, data, kind, link, declared in entries:
        item = tarfile.TarInfo(name)
        item.type, item.linkname, item.size = kind, link, len(data) if declared is None else declared
        chunks.extend((item.tobuf(format=tarfile.GNU_FORMAT), data, bytes((-len(data)) % 512)))
    return b"".join(chunks) + bytes(1024)


def simple_entries():
    return [(ROOT + "/PKG-INFO", b"Name: jieba\nVersion: 0.42.1\n", b"0", "", None),
            (ROOT + "/jieba/x.py", b"x=1\n", b"0", "", None)]


class Response(io.BytesIO):
    status = 200
    def __init__(self, raw, size=None):
        super().__init__(raw)
        self.headers = {"Content-Length": str(len(raw) if size is None else size),
                        "Content-Encoding": "identity"}
    def geturl(self):
        return JIEBA_SOURCE["url"]


class OfflineOpener:
    def __init__(self, raw, size=None):
        self.raw, self.size, self.calls = raw, size, []
    def open(self, request, timeout):
        if request.full_url != JIEBA_SOURCE["url"] or not 0 < timeout <= 30:
            raise AssertionError("unexpected offline HTTP request")
        self.calls.append(request.full_url)
        return Response(self.raw, self.size)


class Dist:
    def __init__(self, base, name="jieba", version="0.42.1"):
        self.base, self.version = Path(base), version
        self.metadata = Parser().parsestr("Name: " + name + "\nVersion: " + version + "\n")
    @property
    def files(self):
        raw = (self.base / DIST / "RECORD").read_text()
        return [PurePosixPath(row[0]) for row in csv.reader(io.StringIO(raw))]
    def locate_file(self, name):
        return self.base / str(name)
    def read_text(self, leaf):
        return (self.base / DIST / leaf).read_text()


def official(output, raw, deadline, emit, size=None):
    value = OfficialWheels(output, deadline, emit)
    value.opener = OfflineOpener(raw, size)
    return value


def fixture(base, archive_bytes, rows):
    base.mkdir()
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
        for name, expected in sorted(rows.items()):
            member = archive.getmember(ROOT + "/" + name)
            if not member.isfile() or member.size != expected["bytes"]:
                raise AssertionError("fixed fixture source member")
            with archive.extractfile(member) as stream:
                raw = stream.read(expected["bytes"] + 1)
            if ident(raw) != expected:
                raise AssertionError("fixed fixture source identity")
            path = base / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(raw)
    directory = base / DIST
    directory.mkdir()
    for name, raw in (("METADATA", META), ("WHEEL", WHEEL)):
        with (directory / name).open("xb") as f:
            f.write(raw)
    record = []
    for name, expected in sorted({**rows, DIST + "/METADATA": ident(META),
                                  DIST + "/WHEEL": ident(WHEEL)}.items()):
        digest = base64.urlsafe_b64encode(bytes.fromhex(expected["sha256"])).decode().rstrip("=")
        record.append((name, "sha256=" + digest, str(expected["bytes"])))
    record.append((DIST + "/RECORD", "", ""))
    with (directory / "RECORD").open("x", newline="") as f:
        csv.writer(f).writerows(record)


def closure(wheels, deadline):
    value = object.__new__(LoadedClosure)
    value.wheels, value.deadline = wheels, deadline
    value.expected_base, value.known, value.distributions = {}, {}, {}
    value.provider_devices, value.provider_system, value.checked = {}, {}, {}
    value.observations, value.virtual_modules, value.official_source_members = [], {}, {}
    value.native_versions = {}
    return value


def edit_then(path, raw, action):
    old = path.read_bytes()
    try:
        path.write_bytes(raw)
        return action()
    finally:
        path.write_bytes(old)


def missing_then(path, action):
    backup = path.with_name(path.name + ".qualification_saved")
    path.rename(backup)
    try:
        return action()
    finally:
        backup.rename(path)


def link_then(path, action):
    backup = path.with_name(path.name + ".qualification_saved")
    path.rename(backup)
    try:
        path.symlink_to(backup.name, target_is_directory=True)
        return action()
    finally:
        path.unlink()
        backup.rename(path)
