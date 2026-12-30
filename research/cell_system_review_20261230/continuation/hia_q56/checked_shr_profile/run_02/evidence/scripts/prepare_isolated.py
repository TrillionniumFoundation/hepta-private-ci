"""Copy a pinned upstream package and apply the research patch in isolation."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess


RESOURCE_PINS = {
    "pyproject.toml": "97b48ef4d10f96bab48f1149d8f4093e4080c4bfb9cb361a9e4951bbbf54eb0e",
    "docs/HIA_CORE_LOWERING_ABI.json": "65cdb5562871bcf0f17f37d9efe61ba56021bccb52825294e8ae09e66ce93491",
    "docs/HIA_CORE_EMITTER_ABI.json": "431aa7a5f6566f912bcc33302853e4f5952c1e54f19c3a601ee54122954fb1d6",
    "docs/HIA_BYTE_WRAPPER_ABI.json": "2c190f967a740b7c72b0ebf854a06361886e407fb1c8cbcb83ea7a5ddfe89d51",
    "docs/HIA_MACHINE_OBJECT_ABI.json": "1cf2884ca1b5da7fd43d0e29ca8a575e4240e0a55548e0ca6d1fa430d75714c3",
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    profile = json.loads((here / "PROFILE.json").read_text())
    source = Path(profile["installed_baseline"])
    package = source / "hepta"
    for name, expected in profile["baseline_checker_sources"].items():
        path = package / name
        if path.is_symlink() or sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("installed baseline source mismatch: " + name)
    patch = here / "checked_shr_profile.patch"
    if sha256(patch.read_bytes()).hexdigest() != profile["patch_sha256"]:
        raise ValueError("review patch identity mismatch")
    args.output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(package, args.output / "hepta", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for name, expected in RESOURCE_PINS.items():
        raw = (source / name).read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError("source-owned resource identity mismatch: " + name)
        target = args.output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    before = {str(p.relative_to(args.output)): sha256(p.read_bytes()).hexdigest()
              for p in sorted((args.output / "hepta").rglob("*")) if p.is_file()}
    before.update(RESOURCE_PINS)
    operation = subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(patch)],
                               cwd=args.output, capture_output=True, text=True, timeout=30)
    (args.output / "PATCH.stdout.txt").write_text(operation.stdout)
    (args.output / "PATCH.stderr.txt").write_text(operation.stderr)
    if operation.returncode:
        raise RuntimeError("isolated patch failed: " + operation.stderr)
    for name, change in profile["changes"].items():
        if before["hepta/" + name] != change["baseline_sha256"]:
            raise ValueError("copied baseline mismatch: " + name)
        if sha256((args.output / "hepta" / name).read_bytes()).hexdigest() != change["candidate_sha256"]:
            raise ValueError("patched source mismatch: " + name)
    after = {str(p.relative_to(args.output)): sha256(p.read_bytes()).hexdigest()
             for p in sorted((args.output / "hepta").rglob("*")) if p.is_file()}
    after.update({name: sha256((args.output / name).read_bytes()).hexdigest() for name in RESOURCE_PINS})
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    if changed != {"hepta/" + name for name in profile["changes"]}:
        raise ValueError("unexpected isolated source changes")
    for name, expected in profile["baseline_checker_sources"].items():
        if sha256((package / name).read_bytes()).hexdigest() != expected:
            raise ValueError("installed source changed during copy: " + name)
    record = {"schema": "hepta.hia.u64-shr-isolated-checkout.v1", "source": str(source),
              "destination": str(args.output.resolve()), "baseline_sources": before,
              "candidate_sources": after, "patch_sha256": profile["patch_sha256"],
              "installed_baseline_unchanged": True, "installed_or_selected": False}
    (args.output / "FREEZE.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({"copied_files": len(before), "changed_files": sorted(changed),
                      "installed_baseline_unchanged": True}))


if __name__ == "__main__":
    main()
