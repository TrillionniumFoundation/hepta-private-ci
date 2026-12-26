"""Load complete immutable Objective/types sources without a current-code fallback."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[2]
REVISION = "7ba7163d0fe4ff23a81fd524befe83e218017133"
ARCHIVE = "hia/tests/fixtures/objective_original.tar.gz"
MANIFEST = "hia/tests/fixtures/objective_original.manifest.json"
ARCHIVE_SHA256 = "57658ebdffc146fa33e80376c4851b4d7213d3bf4e5b136645fac0b80d7dc423"
MANIFEST_SHA256 = "7a1ca2acbea90560f2a0300eba4f12366773b15f39d4ded9540c5cfb0ee66485"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode_original(packed, manifest_raw):
    """Verify the full archive, every original Git blob, and its complete inventory."""
    require(sha(packed) == ARCHIVE_SHA256, "original archive differs")
    require(sha(manifest_raw) == MANIFEST_SHA256, "original manifest differs")
    manifest = json.loads(manifest_raw)
    require(manifest["revision"] == REVISION, "original revision differs")
    require(manifest["archive_sha256"] == ARCHIVE_SHA256, "original binding differs")
    require(manifest["archive_bytes"] == len(packed), "original archive length differs")
    raw = gzip.decompress(packed)
    require((len(raw), sha(raw)) == (manifest["tar_bytes"], manifest["tar_sha256"]),
            "original archive content differs")
    expected = {row["path"]: row for row in manifest["files"]}
    require(len(expected) == len(manifest["files"]), "duplicate original inventory entry")
    result = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for member in archive:
            require(member.name in expected and member.name not in result,
                    "unexpected or duplicate original file")
            row = expected[member.name]
            require(member.isfile() and member.mode == int(row["mode"], 8) & 0o777,
                    "original file kind or mode differs")
            require(member.uid == member.gid == member.mtime == 0,
                    "original archive metadata differs")
            stream = archive.extractfile(member)
            require(stream is not None, "original file cannot be read")
            content = stream.read()
            blob = hashlib.sha1(
                b"blob " + str(len(content)).encode() + b"\0" + content
            ).hexdigest()
            require((len(content), sha(content), blob) ==
                    (row["bytes"], row["sha256"], row["blob"]),
                    "complete immutable original differs: " + member.name)
            result[member.name] = content
    require(result.keys() == expected.keys(), "original archive is incomplete")
    return result, manifest


def frozen_sources():
    return decode_original((ROOT / ARCHIVE).read_bytes(), (ROOT / MANIFEST).read_bytes())
