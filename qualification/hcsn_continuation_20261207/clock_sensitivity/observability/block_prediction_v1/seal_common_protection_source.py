"""Seal reviewed source and metadata only; never import a numerical module."""
import ast
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import time

ROOT = Path(__file__).resolve().parent
OUT = Path("/tmp/hepta-dynamics-20261208-transport/common-protection-source-v1")


def main():
    began, cpu = time.monotonic(), time.process_time()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if commit != "bc019867839a0b7a8bba386a7160369a8f197312":
        raise ValueError("exact reviewed source epoch required")
    tree = ast.parse((ROOT / "diagnose_common_protection.py").read_bytes())
    assignment = next(n for n in tree.body if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "SOURCE_FILES")
    names = ast.literal_eval(assignment.value.args[0])
    if len(names) != 19 or len(set(names)) != 19:
        raise ValueError("exact 19 source and metadata files required")
    files, contents, compilation = {}, {}, []
    for name in sorted(names):
        raw = (ROOT / name).read_bytes()
        files[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        contents[name] = raw
        if name.endswith(".py"):
            parsed = ast.parse(raw, filename=name)
            compile(parsed, name, "exec")
            compilation.append({"file": name, "AST_compile": "PASS", "imported": False})
    manifest = {"schema": "hepta.common-protection-frozen-source.v1", "source_commit": commit,
        "status": "SEALED_NOT_EXECUTED", "files": files, "new_model_fits_or_finite_trials": 0,
        "at_most_original_points": 8, "at_most_small_KKT_solves": 504, "at_most_direction_proposals": 8,
        "original_UNKNOWN_cost_remains_UNKNOWN": True, "authority": "UNANCHORED", "adoption": "HOLD"}
    raw_manifest = (json.dumps(manifest, indent=2, allow_nan=False) + "\n").encode()
    with (ROOT / "COMMON_PROTECTION_SOURCE_PINS.json").open("xb") as stream:
        stream.write(raw_manifest)
    contents["SOURCE_PINS.json"] = raw_manifest
    OUT.mkdir()
    target = OUT / "common_protection_source_v1.tar.gz"
    with target.open("xb") as stream:
        with gzip.GzipFile(fileobj=stream, mode="wb", mtime=0, filename="") as compressed:
            with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as archive:
                for name, raw in sorted(contents.items()):
                    info = tarfile.TarInfo(name)
                    info.size, info.mode, info.mtime, info.uid, info.gid = len(raw), 0o644, 0, 0, 0
                    archive.addfile(info, io.BytesIO(raw))
    readback = target.read_bytes()
    with tarfile.open(fileobj=io.BytesIO(readback), mode="r:gz") as archive:
        members = archive.getmembers()
        if [m.name for m in members] != sorted(contents):
            raise ValueError("complete source archive roster differs")
        for member in members:
            if not member.isfile() or archive.extractfile(member).read() != contents[member.name]:
                raise ValueError("complete source member readback differs")
    receipt = {"schema": "hepta.common-protection-source-packet.v1", "source_commit": commit,
        "manifest_bytes": len(raw_manifest), "manifest_sha256": hashlib.sha256(raw_manifest).hexdigest(),
        "path": str(target), "bytes": len(readback), "sha256": hashlib.sha256(readback).hexdigest(),
        "members": len(contents), "uncompressed_bytes": sum(map(len, contents.values())),
        "files": files, "AST_compilation_only": compilation, "NumPy_imported": False,
        "NPZ_opened": 0, "gradient_KKT_direction_executions": 0, "predictive_fits": 0,
        "wall_seconds": time.monotonic() - began, "CPU_seconds": time.process_time() - cpu}
    with (ROOT / "COMMON_PROTECTION_SOURCE_PACKET.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: v for k, v in receipt.items() if k not in ("files", "AST_compilation_only")}))


if __name__ == "__main__":
    main()
