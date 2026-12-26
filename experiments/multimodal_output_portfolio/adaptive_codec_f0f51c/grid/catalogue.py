"""Read only public ZIP directories and selected GRID MPEG members. CC BY 4.0."""

import argparse
import hashlib
import io
import itertools
import json
import os
import re
import struct
import zipfile
import zlib
from pathlib import Path

from prepare import get

GROUPS = {
    "train": (3, 33, 31, 28, 4, 15, 25, 29, 17, 19, 32, 11, 18, 6, 12, 13, 10),
    "dev": (14, 26, 30, 23),
    "final": (2, 20, 27, 5, 34, 1, 16, 24, 7, 22, 8, 9),
}
ACTORS = sum(GROUPS.values(), ())
BASE = "https://zenodo.org/api/records/3625687"
PLAN = Path(__file__).resolve().parent / "DATA_ZH.md"


def describe(home, n):
    if n not in ACTORS:
        raise ValueError(n)
    record = json.loads((home / "record.json").read_text())
    (row,) = [x for x in record["files"] if x["key"] == f"s{n}.zip"]
    url = row["links"]["self"]
    if (
        record["metadata"]["doi"] != "10.5281/zenodo.3625687"
        or record["metadata"]["license"]["id"] != "cc-by-4.0"
        or url != f"{BASE}/files/s{n}.zip/content"
    ):
        raise ValueError("unverified source")
    return url, row["size"]


def members(home, n):
    url, total = describe(home, n)
    start = total - 1048576
    f = home / f"directory{n}.zip.tail"
    if not f.exists():
        data = get(url, (start, total, total))
        with f.open("xb") as dest:
            dest.write(data)
    if f.stat().st_size != total - start:
        raise ValueError("wrong tail")
    with zipfile.ZipFile(io.BytesIO(f.read_bytes())) as z:
        entries = z.infolist()
    roster = {}
    for t in entries:
        if re.fullmatch(rf"s{n}/[A-Za-z0-9]{{6}}\.[mM][pP][gG]", t.filename):
            t.header_offset += start
            key = Path(t.filename).stem.lower()
            if (
                key in roster
                or t.file_size > 2**21
                or t.compress_type not in (0, 8)
                or t.flag_bits & 1
            ):
                raise ValueError("unexpected MPEG member")
            roster[key] = t
    return roster


def selected(home, n):
    roster = members(home, n)
    groups = []
    for a, c in itertools.product("blps", "bgrw"):
        names = sorted(k for k in roster if k.startswith(a + c))
        if len(names) < 8:
            raise ValueError((n, a + c, len(names), len(roster)))
        key = hashlib.sha256(f"F0F51C/{n}/{a}{c}".encode()).digest()
        i = int.from_bytes(key, "big") % (len(names) - 7)
        group = names[i : i + 8]
        groups.append([roster[k] for k in group])
    return groups


def span(t):
    return t.header_offset, t.header_offset + 30 + len(t.filename) + len(
        t.extra
    ) + t.compress_size + 256


def packs(group):
    bunch = []
    for member in sorted(group, key=lambda t: t.header_offset):
        if bunch and member.header_offset > span(bunch[-1])[1] + 65536:
            yield bunch
            bunch = []
        bunch.append(member)
    if bunch:
        yield bunch


def extract(data, base, member):
    i = member.header_offset - base
    h = struct.unpack_from("<IHHHHHIIIHH", data, i)
    name = data[i + 30 : i + 30 + h[9]].decode("ascii")
    if (
        h[0] != 0x04034B50
        or h[2] & 1
        or h[3] != member.compress_type
        or name != member.filename
    ):
        raise ValueError("invalid ZIP record")
    j = i + 30 + h[9] + h[10]
    raw = data[j : j + member.compress_size]
    if len(raw) != member.compress_size:
        raise ValueError("cut short")
    if h[3] == 8:
        dec = zlib.decompressobj(-15)
        raw = dec.decompress(raw, member.file_size + 1)
        if not dec.eof or dec.unused_data:
            raise ValueError("deflate")
    if len(raw) != member.file_size or zlib.crc32(raw) != member.CRC:
        raise ValueError("corrupt recording")
    return raw


def download(home, n, group):
    url, total = describe(home, n)
    out = {}
    for pack in packs(group):
        lo = pack[0].header_offset
        hi = min(total, span(pack[-1])[1])
        if not 0 <= lo < hi <= total or hi - lo > 20 * 2**20:
            raise ValueError("extent")
        data = get(url, (lo, hi, total))
        for t in pack:
            out[t.filename] = extract(data, lo, t)
    return [out[t.filename] for t in group]


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("home", type=Path)
    a.add_argument("start", type=int)
    a.add_argument("step", type=int)
    args = a.parse_args()
    os.umask(0o077)
    for actor in ACTORS[args.start :: args.step]:
        try:
            entries = members(args.home, actor)
            groups = selected(args.home, actor)
            print(
                actor,
                len(entries),
                sum(len(list(packs(g))) for g in groups),
                sum(t.compress_size for g in groups for t in g),
                flush=True,
            )
        except (OSError, ValueError, zipfile.BadZipFile) as err:
            print(actor, repr(err), flush=True)
