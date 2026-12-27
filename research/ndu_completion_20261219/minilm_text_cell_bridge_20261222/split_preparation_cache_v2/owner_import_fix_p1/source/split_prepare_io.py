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
