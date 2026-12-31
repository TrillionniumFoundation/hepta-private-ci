"""Preserve fixed completed g002 artifacts and inputs; no numerical rerun."""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import zipfile

ROOT = Path("/home/qian-qi/ndu-r383-g002-strict-node-282018-v1")
ENTRIES = json.loads("[{\"name\":\"ROOT_RUN.py\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/ROOT_RUN.py\",\"bytes\":9582,\"sha256\":\"3894e912b3dfe2c4944b5d643ca4d91a88790c9f7f8f02ec4346d42aed9a8dc0\"},{\"name\":\"SOURCE_PACKET.json\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/SOURCE_PACKET.json\",\"bytes\":49050,\"sha256\":\"7a9f66f9c9334e87cd7b3594341476526548fd1c30a1b4899a2cb058cb9817ff\"},{\"name\":\"source/dyadic_interval.py\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/source/dyadic_interval.py\",\"bytes\":4622,\"sha256\":\"bd8c4364d8d93e30180b8a9a65cc5d9f9daf4efc3d191b250851b10cbdffb706\"},{\"name\":\"source/strict_h.py\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/source/strict_h.py\",\"bytes\":11467,\"sha256\":\"ccedf731f9b60505d5938231c158d269dd93218197cc7a09096c875ae5a98add\"},{\"name\":\"source/prepare_g002_node.py\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/source/prepare_g002_node.py\",\"bytes\":17661,\"sha256\":\"04cf9e1ca53b4b818e46de98be136f23917cc8838f2121c9390f4e89ac83a785\"},{\"name\":\"source/QUALIFY_G002_STRICT_NODE.py\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/source/QUALIFY_G002_STRICT_NODE.py\",\"bytes\":9178,\"sha256\":\"449f3ec0cec9d2e4c49e53141260a7c3dc01bfe48e19d45f3a4248e132077772\"},{\"name\":\"source/PROPOSED_SOURCE_FREEZE.json\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/source/PROPOSED_SOURCE_FREEZE.json\",\"bytes\":1551,\"sha256\":\"73b24edbb6c909b599706e4ce45a88333c9474472e11e0bc9b0b73b0d0adcb8b\"},{\"name\":\"source/SOURCE_FREEZE.json\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/source/SOURCE_FREEZE.json\",\"bytes\":1126,\"sha256\":\"1178e7f3c50a66c6d44111befcfe9f604b65dfd9d202b25b98ef9f558dd803fd\"},{\"name\":\"output/BEFORE.json\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/output/BEFORE.json\",\"bytes\":804,\"sha256\":\"37ff2c56aaebbad3993f6726a6dd2532069ecb321efc4e517ef415d6cf8308e0\"},{\"name\":\"output/AFTER.json\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/output/AFTER.json\",\"bytes\":804,\"sha256\":\"37ff2c56aaebbad3993f6726a6dd2532069ecb321efc4e517ef415d6cf8308e0\"},{\"name\":\"output/REQUEST.json\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/output/REQUEST.json\",\"bytes\":1225,\"sha256\":\"31a1b0bf0856810ce2a617b1a8dd0ca2343aac7faa9266d9867e805eee80b4e3\"},{\"name\":\"output/RESULT.json\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/output/RESULT.json\",\"bytes\":765,\"sha256\":\"d671a30cad1dfd04b751047998230e6deef2218789c2f10b3984dafc94882902\"},{\"name\":\"output/STDOUT.original.json\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/output/STDOUT.original.json\",\"bytes\":365510,\"sha256\":\"70da86dacc8cfe6696e034ba1627fde4686085be0ad0e0234a7e34984659073f\"},{\"name\":\"output/STDERR.original.txt\",\"path\":\"/home/qian-qi/ndu-r383-g002-strict-node-282018-v1/output/STDERR.original.txt\",\"bytes\":0,\"sha256\":\"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\"},{\"name\":\"inputs/METADATA.original.json\",\"path\":\"/home/qian-qi/ndu-r382-g002-h-node-inputs-282018-v1/METADATA.original.json\",\"bytes\":418086,\"sha256\":\"d0e7fccde07db2cf059440f21fd4272ffe1850cd37454e826701bdeddbe86d25\"},{\"name\":\"inputs/EVENTS.000.jsonl\",\"path\":\"/home/qian-qi/ndu-r382-g002-h-node-inputs-282018-v1/EVENTS.000.jsonl\",\"bytes\":875583,\"sha256\":\"4bfdc14bffa036e35fbdf0a1dac5d6f2f835fbdeea8739c4f12de20a17712632\"},{\"name\":\"inputs/RISK_CERTIFICATES.jsonl\",\"path\":\"/home/qian-qi/ndu-r382-g002-h-node-inputs-282018-v1/RISK_CERTIFICATES.jsonl\",\"bytes\":868567,\"sha256\":\"e3aa1bd2a87d7509b3b34d8c8741a6919018828cecf6ddb354de5de92d972cbb\"}]")
CAP = 4 << 20


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_exact(path, expected):
    path = Path(path)
    current = Path("/")
    for part in path.parts[1:-1]:
        current /= part
        if not stat.S_ISDIR(os.lstat(current).st_mode):
            raise ValueError("parent is not a real directory")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        first = os.fstat(stream.fileno())
        if not stat.S_ISREG(first.st_mode) or first.st_nlink != 1:
            raise ValueError("regular single-link source required")
        raw = stream.read(CAP + 1)
        last = os.fstat(stream.fileno())
        identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        if identity(first) != identity(last) or len(raw) != first.st_size or len(raw) > CAP:
            raise ValueError("source changed or exceeded cap")
    if pin(raw) != expected:
        raise ValueError("fixed source pin mismatch")
    return raw


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (CAP,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64,) * 2)
    payload = {}
    for item in ENTRIES:
        if item["name"] in payload:
            raise ValueError("duplicate archive member")
        payload[item["name"]] = read_exact(item["path"],
            {"bytes": item["bytes"], "sha256": item["sha256"]})
    manifest = {"schema": "g002-completed-artifacts-pack-v1", "members": ENTRIES,
                "scientific_rerun": False, "new_H_or_sqrt_calls": 0}
    payload["PACK_MANIFEST.json"] = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    archive = ROOT / "COMPLETE_ACTUAL.zip"
    with archive.open("xb") as stream:
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name, raw in payload.items():
                z.writestr(name, raw)
        stream.flush()
        os.fsync(stream.fileno())
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist()) != len(payload) or set(z.namelist()) != set(payload):
            raise ValueError("archive membership")
        for name, original in payload.items():
            if z.read(name) != original:
                raise ValueError("archive CRC/full bytes")
    for item in ENTRIES:
        if read_exact(item["path"], {"bytes": item["bytes"], "sha256": item["sha256"]}) != payload[item["name"]]:
            raise ValueError("original changed after archive")
    raw = archive.read_bytes()
    if len(raw) > CAP:
        raise ValueError("archive exceeds cap")
    print(json.dumps({"status": "PASS", "archive": str(archive), **pin(raw),
                      "members": len(payload), "all_originals_unchanged": True,
                      "new_H_or_sqrt_calls": 0, "new_model_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
