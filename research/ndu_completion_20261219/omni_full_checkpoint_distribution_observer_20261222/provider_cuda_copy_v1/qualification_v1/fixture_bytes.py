"""Read a frozen official wheel as bytes; never install or load its member."""
import base64
import csv
import hashlib
import io
import json
import os
from pathlib import PurePosixPath
import stat
import time
import zipfile

WHEEL_SIZE = 2243632
WHEEL_SHA = "7f82250d7782aa23b6cfe765ecc7db554bd3c2870c43f3d1821f1d18aebf0548"
MEMBER = "nvidia/cu13/lib/libcudart.so.13"
MEMBER_SIZE = 704288
MEMBER_SHA = "96c42e418cec19054186b9429c321603cc190bf26a18104e19408117a2a817b0"
RECORD = "nvidia_cuda_runtime-13.0.96.dist-info/RECORD"
RECORD_SHA = "34c7a65651597fd8a376b049b69bb26db399a9ea443a7a142ccd34f5a10f79c4"
RECEIPT_SHA = "d2d4be6b9af6294afbc70c1c92a679d08c2aeae33dc6769a6dc979c7ed0b9113"
URL = "https://files.pythonhosted.org/packages/2e/24/d1558f3b68b1d26e706813b1d10aa1d785e4698c425af8db8edc3dced472/nvidia_cuda_runtime-13.0.96-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl"


def need(ok, code):
    if not ok:
        raise ValueError("qualification_" + code)


def pin(body):
    return {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


def checked_bytes(path, limit, deadline):
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit, "regular_input_bound")
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    wanted = tuple(getattr(before, k) for k in fields)
    fd, chunks, total = None, [], 0
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
        need(tuple(getattr(os.fstat(fd), k) for k in fields) == wanted, "input_changed_before_open")
        for _ in range(4096):
            need(time.monotonic() < deadline, "input_deadline")
            block = os.read(fd, min(65536, limit + 1 - total))
            if not block:
                break
            total += len(block)
            need(total <= limit, "input_byte_bound")
            chunks.append(block)
        else:
            raise ValueError("qualification_input_read_count")
        need(total == before.st_size and tuple(getattr(os.fstat(fd), k) for k in fields) == wanted
             and tuple(getattr(path.lstat(), k) for k in fields) == wanted, "input_changed_during_read")
    finally:
        if fd is not None:
            os.close(fd)
    need(time.monotonic() < deadline, "input_return_deadline")
    return b"".join(chunks)


def load_fixture(wheel_path, receipt_path, deadline):
    raw = checked_bytes(wheel_path, WHEEL_SIZE, deadline)
    need(pin(raw) == {"bytes": WHEEL_SIZE, "sha256": WHEEL_SHA}, "official_whole_wheel")
    receipt_raw = checked_bytes(receipt_path, 903, deadline)
    need(pin(receipt_raw) == {"bytes": 903, "sha256": RECEIPT_SHA}, "saved_official_receipt")
    receipt = json.loads(receipt_raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [item.filename for item in infos]
        need(0 < len(infos) <= 256 and len(names) == len(set(names)), "zip_unique_bounded_members")
        for item in infos:
            p = PurePosixPath(item.filename)
            mode = item.external_attr >> 16
            need(not p.is_absolute() and ".." not in p.parts and "\\" not in item.filename and
                 not stat.S_ISLNK(mode) and not item.flag_bits & 1, "safe_official_zip_member")
        need(archive.getinfo(MEMBER).file_size == MEMBER_SIZE and
             archive.getinfo(RECORD).file_size == 9697, "official_member_extents")
        body, record = archive.read(MEMBER), archive.read(RECORD)
    need(pin(body) == {"bytes": MEMBER_SIZE, "sha256": MEMBER_SHA} and
         pin(record) == {"bytes": 9697, "sha256": RECORD_SHA}, "official_member_and_record_identity")
    rows = {}
    for row in csv.reader(io.StringIO(record.decode("utf-8"), newline="")):
        need(len(row) == 3 and row[0] not in rows, "official_record_unique")
        if row[1] == row[2] == "":
            need(row[0] == RECORD, "only_record_self_blank")
            rows[row[0]] = None
        else:
            need(row[1].startswith("sha256=") and row[2].isascii() and row[2].isdigit(), "official_record_fields")
            encoded = row[1][7:]
            digest = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
            need(len(digest) == 32, "official_record_digest")
            rows[row[0]] = {"bytes": int(row[2]), "sha256": digest.hex()}
    need(len(rows) == 99 and rows[MEMBER] == pin(body), "official_record_member")
    need(time.monotonic() < deadline, "fixture_return_deadline")
    return body, {"receipt": receipt, "rows": rows}, {"whole_wheel": pin(raw),
        "member": pin(body), "record": pin(record), "zip_entries": len(infos),
        "source": "frozen_official_whole_wheel_bytes", "provider_file_observed": False}
