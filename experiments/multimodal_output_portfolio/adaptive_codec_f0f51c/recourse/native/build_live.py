"""Build the experimental CLI on the same unmodified HCSN and NDU libraries as the earlier stream."""

import argparse
import json
import os
import subprocess
from pathlib import Path

import build_session
from select_rule import save, sha

import lower

HERE = Path(__file__).resolve().parent


def build(folder):
    compiler = lower.check_toolchain()
    folder = folder.resolve()
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    base = folder / "baseline"
    build_session.build(base)
    ref = json.loads(
        (HERE.parents[1] / "content/shared/ndu_rebuild_v1.json").read_bytes()
    )
    if sha(base / "session-owner") != ref["owner"]:
        raise ValueError("unchanged session failed to reproduce")
    lib = base / "build" / "target" / "release"
    dest = folder / "ordered"
    subprocess.run(
        [
            "rustc",
            "--edition=2024",
            "-O",
            "-Dwarnings",
            "-L",
            f"dependency={lib}/deps",
            "--extern",
            f"codex_hepta_types={lib}/libcodex_hepta_types.rlib",
            "--extern",
            f"hcsn_qvi={base}/libhcsn_qvi.rlib",
            "--extern",
            f"hepta_feedback={base}/libhepta_feedback.rlib",
            "engine.rs",
            "-o",
            dest,
        ],
        cwd=HERE,
        check=True,
    )
    money = lower.compile_all(folder, "credits", lower.charge())
    return {
        "compiler": compiler,
        "baseline": ref["owner"],
        "owner": sha(dest),
        "rustc": subprocess.check_output(["rustc", "--version"], text=True).strip(),
        "code": {
            k: sha(HERE / k)
            for k in (
                "engine.rs",
                "owner.rs",
                "build_live.py",
                "lower.py",
                "../policy_tree.py",
            )
        },
        "credits": money,
    }


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("folder", type=Path)
    a.add_argument("report", type=Path)
    opt = a.parse_args()
    os.umask(0o077)
    save(opt.report, build(opt.folder))
