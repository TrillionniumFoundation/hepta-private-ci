"""Create-only extraction of a phase package; this program never loads the ELF."""
from pathlib import Path
import argparse
import gzip
import hashlib
import io
import json
import os
import platform
import struct
import sys
import tarfile
import time

LIMIT = 2 * 1024 * 1024


def require(ok, code):
    if not ok:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pairs_unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "DUPLICATE_JSON_KEY")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw, object_pairs_hook=pairs_unique)


def write_new(path, raw):
    with path.open("xb", buffering=0) as stream:
        view = memoryview(raw)
        while view:
            count = stream.write(view)
            if not count:
                raise OSError("zero-length write")
            view = view[count:]
        os.fsync(stream.fileno())
    require(path.read_bytes() == raw, "DEPLOY_READBACK")


def verified_members(raw, phase, freeze_sha):
    require(len(raw) <= LIMIT, "COMPRESSED_PACKAGE_LIMIT")
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        expanded = stream.read(LIMIT + 1)
        require(len(expanded) <= LIMIT and stream.read(1) == b"", "EXPANDED_PACKAGE_LIMIT")
    with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as archive:
        members = archive.getmembers()
        require(len(members) == 9 and all(m.isfile() for m in members), "PACKAGE_MEMBER_KIND_COUNT")
        names = [m.name for m in members]
        require(len(names) == len(set(names)), "PACKAGE_DUPLICATE")
        for name in names:
            path = Path(name)
            require(not path.is_absolute() and len(path.parts) == 1
                    and name not in (".", ".."), "PACKAGE_MEMBER_PATH")
        contents = {}
        for member in members:
            require(0 <= member.size <= LIMIT, "MEMBER_SIZE")
            stream = archive.extractfile(member)
            require(stream is not None, "MEMBER_STREAM")
            value = stream.read(LIMIT + 1)
            require(len(value) == member.size, "MEMBER_READ")
            contents[member.name] = value
    require("freeze.json" in contents and sha(contents["freeze.json"]) == freeze_sha,
            "PACKAGE_FREEZE")
    freeze = decode(contents["freeze.json"])
    require(freeze["schema"] == "pft-hia-native-twohost-freeze-v1", "FREEZE_SCHEMA")
    expected = freeze["phase_files"][phase] + ["freeze.json"]
    require(set(contents) == set(expected) and len(expected) == 9, "PACKAGE_SCOPE")
    for name in freeze["phase_files"][phase]:
        spec = freeze["files"][name]
        require(len(contents[name]) == spec["bytes"] and sha(contents[name]) == spec["sha256"],
                "PACKAGE_FILE_IDENTITY:" + name)
    return contents, freeze, decode(contents["plan.json"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--phase", choices=("left", "right", "aggregate"), required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--expected-package-sha256", required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    raw = args.package.read_bytes()
    require(sha(raw) == args.expected_package_sha256, "UPLOADED_PACKAGE_IDENTITY")
    contents, freeze, plan = verified_members(raw, args.phase, args.freeze_sha256)
    host = plan["aggregation_host"] if args.phase == "aggregate" else plan["assignments"][args.phase]["host"]
    expected = plan["hosts"][host]
    actual = {
        "system":platform.system(), "machine_arch":platform.machine(), "byteorder":sys.byteorder,
        "machine_id_sha256":sha(Path("/etc/machine-id").read_bytes().strip()),
        "hostname_sha256":sha(platform.node().encode()),
        "python_executable_sha256":sha(Path(sys.executable).resolve().read_bytes())}
    require(all(actual[k] == expected[k] for k in actual), "DEPLOY_HOST_IDENTITY")
    require(struct.calcsize("P") == 8, "DEPLOY_POINTER_WIDTH")
    intended = Path(plan["deployment_directory_template"].format(
        freeze_first12=args.freeze_sha256[:12], phase=args.phase))
    require(args.target == intended and args.target.parent == Path(expected["runtime_base"]),
            "DEPLOY_TARGET")
    require(args.target.parent.is_dir() and not args.target.parent.is_symlink(), "DEPLOY_PARENT")
    intent = {
        "schema":"pft-native-twohost-deploy-intent-v1","phase":args.phase,"configured_host":host,
        "freeze_sha256":args.freeze_sha256,"package_sha256":sha(raw),"package_bytes":len(raw),
        "deployer_sha256":sha(Path(__file__).read_bytes()),"identity":actual,
        "started_unix_ns":str(time.time_ns()),"candidate_loaded":False,"native_calls":0,
        "automatic_retry":False}
    args.target.mkdir(exist_ok=False)
    write_new(args.target/"DEPLOY_INTENT.json",canonical(intent)+b"\n")
    for name, value in sorted(contents.items()):
        write_new(args.target/name,value)
    result = {
        **intent,"schema":"pft-native-twohost-deployment-v1","completed":True,
        "files":{name:{"bytes":len(value),"sha256":sha(value)}
                 for name,value in sorted(contents.items())},
        "finished_unix_ns":str(time.time_ns()),"post_import_wall_ns":time.perf_counter_ns()-started,
        "directory_fsync_or_power_loss_guarantee":False}
    write_new(args.target/"DEPLOYMENT.json",canonical(result)+b"\n")
    print(canonical(result).decode(),flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
