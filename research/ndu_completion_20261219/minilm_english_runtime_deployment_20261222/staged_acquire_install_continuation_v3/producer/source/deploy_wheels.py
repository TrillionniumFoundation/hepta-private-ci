"""Read every fixed wheel before offline installation; no inference imports."""
from hashlib import sha256
from pathlib import Path, PurePosixPath
from email.parser import BytesParser
import base64
import csv
import io
import json
import re
import stat
import sys
import zipfile
import byte_inputs as files

need = files.require

def normalized(name):
    return re.sub(r"[-_.]+", "-", name).lower()

def one_header(message, name):
    values = message.get_all(name, [])
    need(len(values) == 1 and type(values[0]) is str, "one_metadata_header:" + name)
    return values[0]

def safe_name(name):
    path = PurePosixPath(name.rstrip("/"))
    need(type(name) is str and 0 < len(name) <= 1024 and "\\" not in name
         and "\x00" not in name and not path.is_absolute()
         and str(path) == name.rstrip("/")
         and all(p not in ("", ".", "..") for p in path.parts),
         "bounded_safe_wheel_member")
    return path

def inspect_archive(path, expected, deadline, work, *, bootstrap=False):
    record = {"path": str(path), "bootstrap": bootstrap, "expected": expected, "actual": None,
              "members": [], "complete": False, "metadata": None,
              "wheel": None, "record_pin": None}
    work["archives"].append(record)
    pin, raw, stamp = files.read_file(path, deadline, 32 << 20, keep=True)
    record["actual"], record["stamp"] = pin, stamp
    need(pin == expected, "exact_archive_before_parse")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        need(0 < len(infos) <= 20000 - work["entries"], "wheel_entry_cap")
        work["entries"] += len(infos)
        names = [x.filename for x in infos]
        need(len(set(names)) == len(names) and len({x.casefold() for x in names}) == len(names),
             "wheel_duplicate_or_case_colliding_member")
        files_only, payloads = {}, {}
        for item in infos:
            files.check_time(deadline)
            safe_name(item.filename)
            mode = item.external_attr >> 16
            kind = stat.S_IFMT(mode)
            need(not item.flag_bits & 1 and item.compress_type in (0, 8)
                 and (kind in (0, stat.S_IFDIR) if item.is_dir()
                      else kind in (0, stat.S_IFREG)), "ordinary_unencrypted_wheel")
            if item.is_dir():
                need(item.file_size == 0, "empty_zip_directory")
                continue
            need(0 <= item.file_size <= (512 << 20)
                 and item.file_size <= (1 << 30) - work["uncompressed_bytes"],
                 "wheel_uncompressed_cap")
            work["uncompressed_bytes"] += item.file_size
            keep = item.filename.endswith((".dist-info/METADATA", ".dist-info/WHEEL",
                                            ".dist-info/RECORD"))
            cap = 8 << 20 if keep else 512 << 20
            need(item.file_size <= cap, "wheel_metadata_member_cap")
            digest, size, chunks = sha256(), 0, []
            with archive.open(item, "r") as stream:
                while True:
                    files.check_time(deadline)
                    part = stream.read(min(1 << 20, item.file_size - size + 1))
                    if not part:
                        break
                    size += len(part)
                    work["expanded_read_bytes"] += len(part)
                    need(size <= item.file_size and work["expanded_read_bytes"] <= 1 << 30,
                         "wheel_expansion_actual_cap")
                    digest.update(part)
                    if keep:
