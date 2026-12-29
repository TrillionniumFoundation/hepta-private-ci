"""Create a bounded local copy of the exact frozen bank; never decode media."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

ARCHIVE_SHA = "173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5"
BANK_SHA = "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
TIME_SHA = "f89b0491ca79742527289c8b8d939a9f4acad332871cc03977ca06dad167361d"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def regular(path):
    p = Path(path)
    if not p.is_absolute() or p.is_symlink() or not p.is_file():
        raise ValueError("Absolute regular input required")
    return p


def install(archive, destination, time_admission, receipt):
    src = regular(archive)
    before = identity(src.read_bytes())
    if before != {"bytes": 2803293, "sha256": ARCHIVE_SHA}:
        raise ValueError("Original opaque bank archive required")
    timing_raw = regular(time_admission).read_bytes()
    timing = json.loads(timing_raw)
    if (identity(timing_raw)["sha256"] != TIME_SHA
            or timing["all_phases_admitted"] is not True
            or max(timing["estimated_seconds"].values()) > 500):
        raise ValueError("This actual local prospective time admission is required")
    dest = Path(destination)
    if not dest.is_absolute() or any(p.is_symlink() for p in (dest, *dest.parents)):
        raise ValueError("New absolute non-symlink destination required")
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    members = {}
    with zipfile.ZipFile(src) as z:
        infos = z.infolist()
        if len(infos) > 512 or sum(i.file_size for i in infos) > 4 << 20:
            raise ValueError("Frozen archive exceeds declared extraction capacity")
        for item in infos:
            name = item.filename
            rel = PurePosixPath(name)
            kind = stat.S_IFMT(item.external_attr >> 16)
            if (rel.is_absolute() or ".." in rel.parts or str(rel) != name
                    or "\\" in name or "\x00" in name or name in members
                    or item.is_dir() or kind not in (0, stat.S_IFREG)
                    or item.flag_bits & 1 or not 0 <= item.file_size <= 4 << 20):
                raise ValueError("Only bounded canonical regular archive members are accepted")
            raw = z.read(item)
            if len(raw) != item.file_size:
                raise ValueError("Archive member size differs")
            target = dest / rel
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            members[name] = identity(raw)
    if members.get("BANK_MANIFEST.json", {}).get("sha256") != BANK_SHA:
        raise ValueError("Original bank manifest identity differs")
    for name, expected in members.items():
        if identity((dest/name).read_bytes()) != expected:
            raise ValueError("Installed opaque bytes changed")
    if identity(src.read_bytes()) != before:
        raise ValueError("Original archive changed")
    result = {"schema": "hepta.local-opaque-bank-install.v1", "archive": before,
              "bank_root": str(dest), "time_admission_sha256": TIME_SHA,
              "members": members, "decoded_media": 0, "encoder_calls": 0,
              "scientific_execution": False, "colab_identity_claimed": False}
    payload = (json.dumps(result, indent=2, sort_keys=True)+"\n").encode()
    with open(receipt, "xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"installed": True, "members": len(members),
                      "expanded_bytes": sum(v["bytes"] for v in members.values()),
                      "receipt": identity(payload)}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("archive", "destination", "time-admission", "receipt"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    install(args.archive, args.destination, args.time_admission, args.receipt)
