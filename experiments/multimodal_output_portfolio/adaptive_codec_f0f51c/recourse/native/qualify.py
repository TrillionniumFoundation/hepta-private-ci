"""All 99 terminal choices and paid vs rejected feedback on synthetic-only requests."""

import argparse
import hashlib
import os
import subprocess
from pathlib import Path

import numpy as np
import torch
from generator import Generator
from live_request import request
from live_request import serve as reference
from nine_data import normal
from policy_tree import AT, MENU
from recursive_value import Table, solve
from select_rule import save, sha
from test_generator import fixture
from verify import finish

import lower
import service


def scenarios():
    mass = np.full((4, 4), 1 / 16)
    for first in range(0, 99, 4):
        q = np.zeros((4, 4, 99))
        cases = []
        for b in range(4):
            j = (first + b) % len(MENU)
            q[b, :, j] = 0.18
            if first + b < len(MENU):
                cases.append((b, 0, j, 0))
        yield Table(mass, q), cases
    for skip in (False, True):
        q = np.zeros((4, 4, 99))
        cases = []
        for b in range(4):
            g = 1 + b % 2
            second = 3 - g
            for z in range(4):
                if not skip and (z & g) == 0:
                    j = int(AT[(g,)][2])
                    bits = 1
                else:
                    j = int(AT[(g, second)][1 + int(bool(z & second))])
                    bits = 1 if skip else 2
                q[b, z, j] = 0.17
                cases.append((b, z, j, bits))
        yield Table(mass, q), cases


def run(folder, work):
    torch.set_num_threads(1)
    model = Generator("hepta", 71)
    binary, gate = service.tools(folder)
    raw, _, _ = fixture()
    stats = normal(raw)
    blocks = list(scenarios())
    n = sum(len(cases) for t, cases in blocks)
    calls = [0, 0]
    aggregate = hashlib.sha256()
    visited = []
    read = 0
    used = 0
    seen = set()
    coverage = 0
    for _, cases in blocks:
        for _, _, j, _ in cases:
            seen.add(j)
    if seen != set(range(len(MENU))):
        raise ArithmeticError("incomplete menu")
    with subprocess.Popen(
        [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        proc.stdin.write(service.header(model, n))
        for i, (tab, cases) in enumerate(blocks):
            _, plan = solve(tab)
            name = f"probe{i}"
            _, tables = lower.index(plan)
            proof = lower.compile_all(work, name, tables)
            coverage += sum(r["tested"] for r in proof["coverage"].values())
            controller = service.Controller(work, name, proof, plan, tab)
            visited.append(proof["source"])
            for b, z, expected, width in cases:
                k = (b + z + 3 * i) % len(raw["actor"])
                cut = [-1.0 if u else 1e12 for u in (b & 1, z & 1, z & 2)]
                init, account = request(raw, k, b >= 2)
                j, bits, out, digest, mac = service.serve(
                    proc, gate, controller, stats, cut, init, account
                )
                _, broker = request(raw, k, b >= 2)
                a, m, packets = reference(
                    model, stats, cut, plan, init, broker.purchase
                )
                broker.settle(a)
                if (j, bits) != (a, m) or (j, bits) != (expected, width):
                    raise ValueError("bad conditional decision")
                if service.encode(out)[0] != packets[0]:
                    raise ValueError("text mismatch")
                other = service.decode(packets)
                for field in service.FIELDS:
                    np.testing.assert_array_equal(
                        getattr(out, field), getattr(other, field)
                    )
                aggregate.update(digest)
                used += mac
                read += bits
            for k, role in enumerate(lower.ROLES):
                calls[k] += controller.program.calls[role]
        finish(proc)
    if gate.calls["credits"] != calls[0] or calls[0] != n + calls[1]:
        raise ArithmeticError("inconsistent requests")
    return {
        "requests": n,
        "files": n * 4,
        "tested_options": len(seen),
        "trees": len(visited),
        "stage_calls": calls,
        "read_bits": read,
        "dense": used,
        "coverage": coverage,
        "seals": aggregate.hexdigest(),
        "programs": visited,
        "owner": sha(binary),
        "files_sha": {
            p: sha(service.HERE / p)
            for p in (
                "lower.py",
                "qualify.py",
                "service.py",
                "../test_generator.py",
                "../outcome.py",
                "../live_request.py",
            )
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("folder", "work", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    report = run(a.folder, a.work)
    print({k: v for k, v in report.items() if k not in ("programs", "files_sha")})
    save(a.out, report)
