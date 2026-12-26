"""HIA source normalization, exhaustively checked over the complete u8 ABI."""

import argparse
import ctypes
import hashlib
import json
import os
import subprocess
from pathlib import Path

import hepta
from build_order import COMPILER
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import compile_program_machine, emit_program_machine


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Normalize:
    def __init__(self, path, expected):
        if sha(path) != expected:
            raise ValueError("canonical source mismatch")
        self.lib = ctypes.CDLL(str(path.resolve(strict=True)))
        self.call = self.lib.canonical
        self.call.argtypes = [ctypes.c_uint8] * 3
        self.call.restype = ctypes.c_uint8

    def __call__(self, mask, src, equal):
        if any(type(v) is not int or v not in range(256) for v in (mask, src, equal)):
            raise ValueError("bad ABI")
        return self.call(mask, src, equal)


def build(path):
    base = Path(hepta.__file__).resolve().parents[1]
    if (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=base, text=True
        ).strip()
        != COMPILER
    ):
        raise ValueError("unexpected compiler")
    subprocess.run(
        [
            "git",
            "diff",
            "--quiet",
            "--exit-code",
            "HEAD",
            "--",
            "hepta",
            "docs/HIA_*ABI.json",
        ],
        cwd=base,
        check=True,
    )
    source = Path(__file__).with_name("source.hia")
    p = assemble_program(source.read_bytes())
    image = emit_program_machine(p)
    if path.exists() or image.exports != ("canonical",):
        raise ValueError("wrong module")
    if not compile_program_machine(image, program=p, output=path, linker="ld")["ok"]:
        raise ValueError("compilation failed")
    return {
        "compiler": COMPILER,
        "implementation": image.implementation_sha256,
        "profile": image.profile,
        "source_sha256": sha(source),
        "object_sha256": image.sha256,
        "shared_sha256": sha(path),
    }


def check(dest):
    dest.mkdir(exist_ok=False)
    out = dest / "canonical.so"
    info = build(out)
    gate = Normalize(out, info["shared_sha256"])
    for word in (-1, 256, True, 1.0, None):
        for fields in ((word, 1, 0), (1, word, 0), (1, 1, word)):
            try:
                gate(*fields)
            except ValueError:
                continue
            raise ArithmeticError("ABI narrowing")
    # Avoid a Python call per word in the 2^24 exhaustive reference.
    case = Path(__file__).with_name("qualify.c")
    exe = dest / "checker"
    subprocess.run(
        ["cc", "-Wall", "-Wextra", "-Werror", "-std=c17", "-O2", case, out, "-o", exe],
        check=True,
    )
    counts = list(map(int, subprocess.check_output([exe], text=True).split()))
    if sum(counts) != 2**24:
        raise ArithmeticError("incomplete")
    info.update(
        {
            "checker_sha256": sha(case),
            "invalid_abi": 15,
            "exhaustive": sum(counts),
            "counts": dict(zip(("root", "A", "V", "reject"), counts, strict=True)),
        }
    )
    return info


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("build", type=Path)
    p.add_argument("report", type=Path)
    a = p.parse_args()
    os.umask(0o077)
    r = check(a.build.resolve())
    with a.report.open("x") as f:
        print(json.dumps(r, sort_keys=True, indent=2), file=f)
    print(r["counts"])
