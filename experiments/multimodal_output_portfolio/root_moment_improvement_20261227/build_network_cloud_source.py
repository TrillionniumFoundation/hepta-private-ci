"""Small source-bound training workers with fixed public input downloads."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile


WORKER = '''"""Frozen R2 train-only worker; fixed public archives, no MNIST."""
import base64
import hashlib
import io
import json
import pathlib
import resource
import subprocess
import sys
import time
import urllib.request
import zipfile

SEED = @SEED@
CORE_SHA256 = "@SHA@"
CORE = """@PAYLOAD@"""
DOWNLOADS = @DOWNLOADS@
INPUT_MANIFEST = @MANIFEST@

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def fetch(contract):
    request = urllib.request.Request(contract["url"], headers={"User-Agent": "hepta-ndu-r2-frozen-training"})
    with urllib.request.urlopen(request, timeout=30) as response:
        blob = response.read(contract["bytes"] + 1)
    if len(blob) != contract["bytes"] or digest(blob) != contract["sha256"]:
        raise ValueError("Public input fragment identity mismatch")
    return blob

def main():
    started = time.monotonic()
    core = base64.b85decode(CORE)
    if digest(core) != CORE_SHA256:
        raise ValueError("Embedded source identity mismatch")
    work = pathlib.Path("r2_network_work_seed" + str(SEED))
    work.mkdir(exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(core)) as archive:
        for name in archive.namelist():
            if name not in INPUT_MANIFEST or not name.startswith("r2/"):
                raise ValueError("Unregistered core member")
            target = work / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(name))
    fragments = [fetch(contract) for contract in DOWNLOADS["restored_parts"]]
    restored = b"".join(fragments)
    if digest(restored) != DOWNLOADS["restored_sha256"]:
        raise ValueError("Restored input archive identity mismatch")
    source = fetch(DOWNLOADS["legacy_source"])
    for blob, prefix in ((restored, "inputs/"), (source, "legacy/")):
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            for name in INPUT_MANIFEST:
                if name.startswith(prefix):
                    target = work / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(name[len(prefix):]))
    for name, expected in INPUT_MANIFEST.items():
        value = (work / name).read_bytes()
        if len(value) != expected["bytes"] or digest(value) != expected["sha256"]:
            raise ValueError("Materialized source/input identity mismatch: " + name)
    preparation_seconds = time.monotonic() - started
    output = work / "result"
    command = [sys.executable, str(work / "r2/run_experiment.py"), "--phase", "train",
               "--input-root", str(work / "inputs"), "--legacy-source", str(work / "legacy"),
               "--method", str(work / "r2/method.py"), "--seed", str(SEED), "--output", str(output)]
    status = subprocess.run(command, check=False).returncode
    artifact = pathlib.Path("r2_seed" + str(SEED) + "_artifacts.zip")
    with zipfile.ZipFile(artifact, "x", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for directory in (work / "r2", work / "legacy", output):
            if directory.exists():
                for path in sorted(directory.rglob("*")):
                    if path.is_file() and "__pycache__" not in path.parts:
                        archive.write(path, str(path.relative_to(work)))
        archive.writestr("INPUT_MANIFEST.json", json.dumps(INPUT_MANIFEST, indent=2, sort_keys=True))
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"schema": "hepta.ndu.r2.network-source-training.v1", "checkpoint_seed": SEED,
               "worker_sha256": digest(pathlib.Path(__file__).read_bytes()), "core_sha256": CORE_SHA256,
               "exit_code": status, "wall_seconds": time.monotonic() - started,
               "input_preparation_seconds": preparation_seconds,
               "child_cpu_seconds": usage.ru_utime + usage.ru_stime,
               "child_peak_rss_platform_units": usage.ru_maxrss,
               "artifact": {"name": artifact.name, "bytes": artifact.stat().st_size,
                            "sha256": digest(artifact.read_bytes())},
               "evaluation_arrays_extracted": False, "evaluation_arrays_parsed": False,
               "mnist_accessed": False,
               "archived_policy_file_contains_historical_validation_aggregates": True,
               "historical_validation_aggregates_used_for_new_selection": False,
               "download_contracts": DOWNLOADS, "input_members": INPUT_MANIFEST}
    with pathlib.Path("r2_seed" + str(SEED) + "_receipt.json").open("x") as handle:
        json.dump(receipt, handle, sort_keys=True, indent=2)
        handle.write("\\n")
    print(json.dumps({"seed": SEED, "exit_code": status, "artifact": receipt["artifact"]}), flush=True)
    return status

if __name__ == "__main__":
    sys.exit(main())
'''


def build(args):
    args.output.mkdir(parents=True, exist_ok=False)
    old_index = json.loads(args.old_cloud_index.read_text())
    restored = args.restored_zip.read_bytes()
    restored_sha = hashlib.sha256(restored).hexdigest()
    if restored_sha != "8a442f04a64c857d8fc73f288a0a9c4b812ac18ce0f09dc58d453db4ff9cab78":
        raise ValueError("Registered restored archive mismatch")
    prefix = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/"
    parts = []
    for index in range(4):
        fragment = restored[index * 480000:(index + 1) * 480000]
        parts.append({"url": prefix + f"evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part{index:03d}",
                      "bytes": len(fragment), "sha256": hashlib.sha256(fragment).hexdigest()})
    downloads = {"restored_parts": parts, "restored_sha256": restored_sha,
                 "legacy_source": {"url": prefix + "frozen_digits_entropic/run_01/SOURCE.zip",
                                   "bytes": 18438, "sha256": "154df6603c724a17dbf5844c08784d3c2468ac3ea2f9f91897728416eb91be33"}}
    members = {"r2/" + name: (args.r2 / name).read_bytes()
               for name in ("generator_adapter.py", "run_experiment.py", "PROTOCOL.json")}
    members["r2/method.py"] = args.method.read_bytes()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, blob in sorted(members.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, blob)
    core = stream.getvalue()
    source_index = {}
    for seed in (1103, 2207, 3301):
        name = f"train_seed{seed}.py"
        manifest = old_index[name]["input_members"]
        for key, blob in members.items():
            if manifest[key]["sha256"] != hashlib.sha256(blob).hexdigest():
                raise ValueError("Scientific source differs from previous frozen payload")
        source = WORKER.replace("@SEED@", str(seed)).replace("@SHA@", hashlib.sha256(core).hexdigest())
        source = source.replace("@PAYLOAD@", base64.b85encode(core).decode())
        source = source.replace("@DOWNLOADS@", repr(downloads)).replace("@MANIFEST@", repr(manifest))
        path = args.output / name
        path.write_text(source)
        source_index[name] = {"bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                              "core_bytes": len(core), "input_members": manifest,
                              "expected_artifacts": [f"r2_seed{seed}_receipt.json", f"r2_seed{seed}_artifacts.zip"],
                              "download_contracts": downloads}
    (args.output / "CLOUD_SOURCE_INDEX.json").write_text(json.dumps(source_index, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--r2", type=Path, required=True)
    parser.add_argument("--method", type=Path, required=True)
    parser.add_argument("--old-cloud-index", type=Path, required=True)
    parser.add_argument("--restored-zip", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args())
