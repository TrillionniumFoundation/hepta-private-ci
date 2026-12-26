"""Build and load the two scalar HIA decision entry points."""

import argparse
import ctypes
import hashlib
import json
import struct
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = "efc25976cddc127aca6ec763aea404a723adc7e1"
BAD = 65535
NAMES = ("admit", "next_order")
LOCK = HERE / "build_v1.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files():
    return {
        t.name: sha(t) for t in (Path(__file__), *(HERE / (q + ".hia") for q in NAMES))
    }


def build(dest):
    import hepta
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import compile_program_machine, emit_program_machine

    repo = Path(hepta.__file__).resolve().parents[1]
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    if head != PIN:
        raise ValueError("Hepta compiler")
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
        cwd=repo,
        check=True,
    )
    dest.mkdir(mode=0o700)
    out = {}
    for name in NAMES:
        lib = dest / (name + ".so")
        obj = assemble_program((HERE / (name + ".hia")).read_bytes())
        kwargs = {"foreign_buffer_exports": ((name, 72),)} if name == "admit" else {}
        image = emit_program_machine(obj, **kwargs)
        if (
            image.exports != (name,)
            or not compile_program_machine(image, program=obj, output=lib, linker="ld")[
                "ok"
            ]
        ):
            raise ValueError("machine")
        out[name] = {
            "profile": image.profile,
            "machine": image.sha256,
            "bytes": len(image.text_bytes),
            "library": sha(lib),
        }
    return {"compiler": head, "sources": files(), "images": out}


def pack(counts):
    if len(counts) != 4 or any(
        type(k) is not int or not 0 <= k <= 65535 for k in counts
    ):
        raise ValueError("rows")
    return sum(v << (16 * j) for j, v in enumerate(counts))


def encode(matrix):
    if len(matrix) != 4 or any(len(row) != 9 for row in matrix):
        raise ValueError("menu dimensions")
    flat = [k for row in matrix for k in row]
    if any(type(k) is not int or not 0 <= k <= 65535 for k in flat):
        raise ValueError("counts")
    return struct.pack("<36H", *flat)


def valid(*args):
    if any(type(i) is not int or not 0 <= i < 2**32 for i in args):
        raise ValueError("not u32")


class Native:
    def __init__(self, dest, spec=None):
        spec = json.loads(LOCK.read_text()) if spec is None else spec
        if spec["compiler"] != PIN or spec["sources"] != files():
            raise ValueError("wrong version")
        for name in NAMES:
            path = dest / (name + ".so")
            if sha(path) != spec["images"][name]["library"]:
                raise ValueError("wrong library")
            f = getattr(ctypes.CDLL(str(path.resolve())), name)
            if name == "admit":
                f.argtypes = [
                    ctypes.c_char_p,
                    ctypes.c_uint64,
                    ctypes.c_uint32,
                    ctypes.c_uint32,
                    ctypes.c_uint64,
                ]
                f.restype = ctypes.c_uint64
                self.pick = f
            else:
                f.argtypes = [ctypes.c_uint32] * 4
                f.restype = ctypes.c_uint32
                self.step = f

    def admit(self, raw, root, rank, counts):
        valid(root, rank)
        if type(raw) is not bytes or len(raw) != 72:
            raise ValueError("table extent")
        return self.pick(raw, len(raw), root, rank, pack(counts))

    def next(self, tree, escrow, first, second):
        valid(tree, escrow, first, second)
        return self.step(tree, escrow, first, second)


def main(dest):
    spec = build(dest)
    print(spec, flush=True)
    api = Native(dest, spec)
    table = encode([[1] * 2 + [0] * 7 for _ in range(4)])
    if any(
        api.admit(table, i, j, [2] * 4) != j * 17 for i in range(4) for j in range(2)
    ):
        raise ArithmeticError("assignment")
    if api.next(3, 2, 3, 0) != 38 or api.next(3, 2, 3, 2) != 44:
        raise ArithmeticError("execution")
    if LOCK.exists():
        if json.loads(LOCK.read_text()) != spec:
            raise ArithmeticError("build mismatch")
    else:
        with LOCK.open("x") as f:
            print(json.dumps(spec, sort_keys=True), file=f)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dest", type=Path)
    main(**vars(p.parse_args()))
