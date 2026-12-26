"""Compare a pinned native greedy receipt with a certified two-coordinate projection."""

import argparse
import ctypes
import hashlib
import itertools
import json
import random
import subprocess
from fractions import Fraction
from pathlib import Path

VERSION = "efc25976cddc127aca6ec763aea404a723adc7e1"
BASE = "d8dd6114516b19fc588d619c052622e6a004b8d7"
Q = 1 << 32
LIMIT = (1 << 64) - 1


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def build(output):
    import hepta
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import compile_program_machine, emit_program_machine

    src = Path(__file__).with_name("project.hia")
    checkout = Path(hepta.__file__).resolve().parents[1]
    if (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=checkout, text=True
        ).strip()
        != VERSION
    ):
        raise ValueError("compiler")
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
        check=True,
        cwd=checkout,
    )
    program = assemble_program(src.read_bytes())
    image = emit_program_machine(program)
    if image.exports != ("optimal_left",) or output.exists():
        raise ValueError("export")
    if not compile_program_machine(image, program=program, output=output, linker="ld")[
        "ok"
    ]:
        raise ValueError("compile")
    return {
        "compiler": VERSION,
        "source": sha(src),
        "object": image.sha256,
        "profile": image.profile,
        "binary": sha(output),
    }


def check_exact(u, v, x, y):
    # Twice utility in raw Q^2 units, before any intermediate rounding.
    if not 0 <= x <= Q - y or y < 0:
        raise ArithmeticError("budget")
    r = (x - u) ** 2 + (y - v) ** 2
    excess = max(0, u + v - Q)
    bound = (excess * excess + 1) // 2
    if r != bound:
        raise ArithmeticError("strictly below lattice optimum")
    return u * u + v * v - r


def solve(f, u, v):
    if type(u) is not int or type(v) is not int or min(u, v) < 0 or max(u, v) > LIMIT:
        raise ValueError("outside u64")
    x = f(u, v)
    if max(u, v) > Q:
        if x != Q + 1:
            raise ValueError("invalid signal accepted")
        return None
    y = min(v, Q - x)
    return x, y, check_exact(u, v, x, y)


def verify(input_path, library):
    artifact = build(library)
    owner = ctypes.CDLL(str(library.resolve()))
    f = owner.optimal_left
    f.argtypes = [ctypes.c_uint64] * 2
    f.restype = ctypes.c_uint64
    grid = {}
    for row in input_path.read_text().splitlines():
        i, j, z, a, b, r, s = map(int, row.split())
        u, v = i << 27, j << 27
        if (
            (i, j) in grid
            or min(z, a, b) < 0
            or z + a + b != Q
            or r * Q != u * a + v * b
            or 2 * s * Q != a * a + b * b
        ):
            raise ValueError("inconsistent receipt")
        if (a, b) != ((u, min(Q - u, v)) if u >= v else (min(Q - v, u), v)):
            raise ArithmeticError("greedy rule")
        x, y, optimal = solve(f, u, v)
        achieved = 2 * Q * (r - s)
        gap = Fraction(optimal - achieved, 2 * Q * Q)
        if gap != Fraction(max(0, u + v - Q) ** 2, 4 * Q * Q):
            raise ArithmeticError("regret formula")
        grid[i, j] = {
            "old": [str(Fraction(a, Q)), str(Fraction(b, Q))],
            "new": [str(Fraction(x, Q)), str(Fraction(y, Q))],
            "previous": str(Fraction(achieved, 2 * Q * Q)),
            "optimized": str(Fraction(optimal, 2 * Q * Q)),
            "gap": str(gap),
        }
    if set(grid) != set(itertools.product(range(33), repeat=2)):
        raise ValueError("grid coverage")
    gaps = [Fraction(s["gap"]) for s in grid.values()]
    edge = [
        0,
        1,
        2,
        3,
        Q // 2 - 1,
        Q // 2,
        Q // 2 + 1,
        Q - 3,
        Q - 2,
        Q - 1,
        Q,
        Q + 1,
        LIMIT,
    ]
    rejected = sum(solve(f, u, v) is None for u, v in itertools.product(edge, repeat=2))
    gen = random.Random(7124)
    odd = active = 0
    for _ in range(65536):
        u, v = gen.randrange(Q + 1), gen.randrange(Q + 1)
        solve(f, u, v)
        active += int(u + v > Q)
        odd += int(u + v > Q and (u + v) % 2 == 1)
    return {
        "commit": BASE,
        "receipt_grid_sha256": sha(input_path),
        "machine": artifact,
        "menu_pairs": len(grid),
        "improved": sum(g > 0 for g in gaps),
        "tied": sum(g == 0 for g in gaps),
        "worst": str(max(gaps)),
        "mean": str(sum(gaps) / len(gaps)),
        "example": grid[32, 24],
        "boundary_pairs": len(edge) ** 2,
        "rejected": rejected,
        "random_pairs": 65536,
        "active_random": active,
        "odd_excess_random": odd,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("grid", type=Path)
    p.add_argument("library", type=Path)
    p.add_argument("report", type=Path)
    args = p.parse_args()
    result = verify(args.grid, args.library)
    print(result)
    with args.report.open("x") as f:
        print(json.dumps(result, indent=2), file=f)
