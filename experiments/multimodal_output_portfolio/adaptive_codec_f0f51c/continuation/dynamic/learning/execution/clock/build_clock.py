"""Compile the single-clock HIA transducer from a clean fixed assembler."""

import argparse
import json
import os
import subprocess
from pathlib import Path

import dispatcher as dp
import empirical as e
import hepta
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import compile_program_machine, emit_program_machine

HERE = Path(__file__).resolve().parent
SRC = HERE / "reserve.hia"


def build(directory):
    dest = directory / "reserve.so"
    check = Path(hepta.__file__).resolve().parents[1]
    git = ["git", "-C", str(check)]
    head = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    if head != dp.VERSION or dest.exists():
        raise ValueError("compiler or destination")
    subprocess.run(
        [
            *git,
            "diff",
            "--quiet",
            "--exit-code",
            "HEAD",
            "--",
            "hepta",
            "docs/HIA_*ABI.json",
        ],
        check=True,
    )
    item = assemble_program(SRC.read_bytes())
    image = emit_program_machine(item)
    if (
        image.exports != ("reserve",)
        or not compile_program_machine(image, program=item, output=dest, linker="ld")[
            "ok"
        ]
    ):
        raise RuntimeError("compile")
    return {
        "compiler": head,
        "profile": image.profile,
        "source": e.digest(SRC),
        "machine": image.sha256,
        "text": len(image.text_bytes),
        "library": e.digest(dest),
        "builder": e.digest(Path(__file__)),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    args = p.parse_args()
    os.umask(0o077)
    record = build(args.directory)
    with (args.directory / "artifact.json").open("x") as out:
        print(json.dumps(record, sort_keys=True), file=out)
    print(record)
