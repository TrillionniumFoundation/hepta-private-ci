"""Compile the four fixed empirical programs as separate permission, encoder and decoder kernels."""

import argparse
import ctypes
import itertools
import json
import os
import subprocess
from pathlib import Path

import hepta
from build_order import COMPILER
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import compile_program_machine, emit_program_machine
from market import policies
from select_rule import save, sha

HERE = Path(__file__).resolve().parent
SPECS = tuple(itertools.product(("crema", "rav"), ("primary", "free")))
ROLES = ("ndu_buy", "ndu_encode", "ndu_decode")


def selected(corpus, mode):
    seal = json.loads((HERE.parent / "validation_v1.json").read_bytes())
    report = json.loads((HERE.parent / "study_v1.json").read_bytes())
    if report["seal"] != sha(HERE.parent / "validation_v1.json"):
        raise ValueError("foreign programs")
    if mode == "primary":
        candidates = seal[corpus]["choices"]["flex"]
        return policies(candidates["options"][candidates["selected"]]["plan"])
    if mode != "free":
        raise ValueError("unregistered mode")
    return policies(
        next(
            row["plan"]
            for row in report[corpus]["sensitivity"]
            if row["price"] == 0 and row["chi"] == 1
        )
    )


def entries(rule, role):
    if role == "ndu_buy":
        return {0: 1 + rule.width if rule.purchase else 0}
    if not rule.purchase:
        return {}
    if role == "ndu_encode":
        return {i: rule.encode(i) for i in range(8)} if rule.width else {}
    if role != "ndu_decode":
        raise ValueError("kernel")
    return dict(enumerate(rule.choices))


def lower(plan, role):
    """Every missing cell, symbol, width or root must map to rejection."""
    rows = [entries(p, role) for p in plan]
    constants = sorted(
        {255, *range(4), *(v for row in rows for pair in row.items() for v in pair)}
    )
    lines = [
        f"fn {role}(root:u8,item:u8) -> (u8) effects(trap) entry(entry)",
        "block entry(*)",
        *(f"  c{v}:u8 = const {v}" for v in constants),
    ]
    carry = "c255"
    for b, row in enumerate(rows):
        if not row:
            continue
        cell = "c255"
        for x, y in row.items():
            lines.append(f"  eq{b}_{x}:bool = compare.eq(item,c{x})")
            lines.append(f"  val{b}_{x}:u8 = select(eq{b}_{x},c{y},{cell})")
            cell = f"val{b}_{x}"
        lines.append(f"  match{b}:bool = compare.eq(root,c{b})")
        lines.append(f"  out{b}:u8 = select(match{b},{cell},{carry})")
        carry = f"out{b}"
    lines.extend((f"  ret({carry})", "end"))
    return "\n".join(lines) + "\n"


def render(plan):
    return (
        "hia-asm.v2 hepta.hia.program.v8 ndu_formation_decisions\n"
        + "".join(lower(plan, role) for role in ROLES)
    ).encode()


def compile_hia(source, out, names):
    program = assemble_program(source)
    image = emit_program_machine(program)
    if image.exports != tuple(sorted(names)) or out.exists():
        raise ValueError("wrong ABI or occupied destination")
    if not compile_program_machine(image, program=program, output=out, linker="ld")[
        "ok"
    ]:
        raise ValueError("link failed")
    return {
        "profile": image.profile,
        "implementation": image.implementation_sha256,
        "object": image.sha256,
        "shared": sha(out),
    }


def table_check(path, plan):
    library = ctypes.CDLL(str(path))
    counts = {}
    for role in ROLES:
        f = getattr(library, role)
        f.argtypes = [ctypes.c_uint8] * 2
        f.restype = ctypes.c_uint8
        denied = 0
        for b, s in itertools.product(range(256), repeat=2):
            answer = 255
            if b < 4:
                law = plan[b]
                if role == "ndu_buy" and s == 0:
                    answer = 0 if not law.purchase else law.width + 1
                elif role == "ndu_decode" and law.purchase and s < len(law.choices):
                    answer = law.decode(s)
                elif role == "ndu_encode" and law.purchase and law.width > 0 and s < 8:
                    answer = next(j for j, m in enumerate(law.blocks) if (m >> s) & 1)
            if f(b, s) != answer:
                raise ArithmeticError((role, b, s))
            denied += int(answer == 255)
        counts[role] = {"total": 65536, "rejected": denied}
    return counts


def pixels(dest):
    source = HERE / "mix.hia"
    path = dest / "mix.so"
    info = compile_hia(source.read_bytes(), path, ("mixbyte",))
    driver = dest / "driver.so"
    subprocess.run(
        [
            "cc",
            "-fPIC",
            "-O2",
            "-std=c17",
            "-Wextra",
            "-Wall",
            "-Werror",
            "-shared",
            HERE / "driver.c",
            "-o",
            driver,
        ],
        check=True,
    )
    module = ctypes.CDLL(str(path))
    wrapper = ctypes.CDLL(str(driver))
    func = module.mixbyte
    func.argtypes = [ctypes.c_uint32] * 3
    func.restype = ctypes.c_uint32
    check = wrapper.verify_pixels
    check.argtypes = [ctypes.c_void_p]
    check.restype = ctypes.c_int
    if check(func):
        raise ArithmeticError("exhaustive raster check failed")
    n = 0
    for a, b, k in itertools.product((0, 1, 254, 255, 256, 65535, 2**32 - 1), repeat=3):
        y = ((8 - k) * a + k * b + 4) // 8 if max(a, b) < 256 and k <= 8 else 256
        if func(a, b, k) != y:
            raise ValueError("bad overflow handling")
        n += 1
    return {
        **info,
        "source": sha(source),
        "wrapper": sha(HERE / "driver.c"),
        "driver": sha(driver),
        "byte_triples": 2**24,
        "wide_cases": n,
    }


def build(dest):
    checkout = Path(hepta.__file__).resolve().parents[1]
    if (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=checkout, text=True
        ).strip()
        != COMPILER
    ):
        raise ValueError("wrong compiler")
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
        cwd=checkout,
        check=True,
    )
    dest.mkdir(mode=0o700, exist_ok=False)
    evidence = {
        "compiler": COMPILER,
        "study": sha(HERE.parent / "study_v1.json"),
        "pixels": pixels(dest),
        "decisions": {},
    }
    for data, mode in SPECS:
        plan = selected(data, mode)
        key = f"{data}_{mode}"
        source = render(plan)
        file = dest / (key + ".hia")
        file.write_bytes(source)
        binary = dest / (key + ".so")
        info = compile_hia(source, binary, ROLES)
        evidence["decisions"][key] = {
            **info,
            "source": sha(file),
            "checks": table_check(binary, plan),
        }
        print(key, evidence["decisions"][key]["checks"], flush=True)
    return evidence


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("dest", type=Path)
    arg.add_argument("output", type=Path)
    args = arg.parse_args()
    os.umask(0o077)
    save(args.output, build(args.dest.resolve()))
