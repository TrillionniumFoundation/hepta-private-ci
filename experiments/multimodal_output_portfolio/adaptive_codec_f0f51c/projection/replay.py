"""Compile the actual selector from an archived source tree, without patching it."""

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from project import BASE

PIN = {
    "error.rs": "4bbfd280d1e686cc153e528caac6bbc95df9531f",
    "fixed.rs": "eb6b1fe339c7ebdfc2d647cebebd899e7a0a507a",
    "output_portfolio.rs": "e4caef6c13d619481f572f35d5b0c776b987b644",
    "output_portfolio_types.rs": "5a6a6a3529e25a7fa293a5914bd77853bde04581",
}
TYPES = "a9e7b726f3abe3e69890b980f9268385a3e38cdd"


def compile_grid(bare, repo, dependencies, destination):
    dest = destination.resolve()
    dest.mkdir(parents=True, mode=0o700, exist_ok=False)

    def git(where, *args):
        return subprocess.check_output(["git", "--no-lazy-fetch", "-C", where, *args])

    def blob(oid):
        body = git(repo, "cat-file", "blob", oid)
        if hashlib.sha1(f"blob {len(body)}\0".encode() + body).hexdigest() != oid:
            raise ValueError("object")
        return body

    if (
        git(bare, "rev-parse", BASE + ":codex-rs/hepta-types/src").strip().decode()
        != TYPES
    ):
        raise ValueError("wrong type directory")
    for row in git(bare, "ls-tree", "-r", TYPES).decode().splitlines():
        mode, kind, oid, name = row.split(maxsplit=3)
        if not name.endswith(".rs"):
            continue
        target = dest / "types" / name
        if (
            kind != "blob"
            or mode != "100644"
            or not target.resolve().is_relative_to(dest / "types")
        ):
            raise ValueError("unexpected type source")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob(oid))
    for name, oid in PIN.items():
        if (
            git(bare, "rev-parse", BASE + ":codex-rs/hepta-ndu/src/" + name)
            .strip()
            .decode()
            != oid
        ):
            raise ValueError(name)
        (dest / name).write_bytes(blob(oid))
    (sha2,) = dependencies.resolve().glob("libsha2-*.rlib")
    common = [
        "rustc",
        "--edition=2024",
        "-L",
        "dependency=" + str(dependencies.resolve()),
    ]
    types = dest / "libcodex_hepta_types.rlib"
    subprocess.run(
        [
            *common,
            "--crate-type=rlib",
            "--crate-name=codex_hepta_types",
            "--extern",
            "sha2=" + str(sha2),
            dest / "types/lib.rs",
            "-o",
            types,
        ],
        check=True,
    )
    shutil.copyfile(Path(__file__).with_name("benchmark.rs"), dest / "benchmark.rs")
    app = dest / "replay"
    subprocess.run(
        [
            *common,
            "--extern",
            "codex_hepta_types=" + str(types),
            dest / "benchmark.rs",
            "-o",
            app,
        ],
        check=True,
    )
    out = dest / "grid.tsv"
    with out.open("xb") as f:
        subprocess.run([app], stdout=f, check=True)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    reference = Path(__file__).with_name("project_v1.json")
    if (
        reference.exists()
        and digest != json.loads(reference.read_bytes())["receipt_grid_sha256"]
    ):
        raise ValueError("selector changed")
    print(digest)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("bare", "repo", "deps", "dest"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    compile_grid(a.bare, a.repo, a.deps, a.dest)
