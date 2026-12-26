"""Resolve branch versions to their actual tree identities and independently assemble HIA inputs."""

import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import hepta
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import emit_program_machine

from inventory import checked_batch

VERSION = "efc25976cddc127aca6ec763aea404a723adc7e1"


def area(tips, bare):
    branches = {}
    with subprocess.Popen(
        ["git", "--no-lazy-fetch", "--git-dir", str(bare), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as p:
        trees = {}

        def step(oid, part):
            if oid not in trees:
                d = checked_batch(p, oid.encode(), b"tree")
                i = 0
                entries = {}
                while i < len(d):
                    j = d.index(0, i)
                    _, name = d[i:j].split(b" ", 1)
                    entries[name] = d[j + 1 : j + 21].hex()
                    i = j + 21
                trees[oid] = entries
            return trees[oid].get(part)

        for row in tips:
            src = step(row[9], b"src") if row[9] != "-" else None
            oid = step(src, b"output_portfolio.rs") if src else None
            if oid:
                branches.setdefault(oid, []).append((row[1], row[9]))
        p.stdin.close()
    if p.returncode:
        raise ValueError("tree lookup")
    return branches


def check(work, index):
    compiler = Path(hepta.__file__).resolve().parents[1]
    if (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=compiler, text=True
        ).strip()
        != VERSION
    ):
        raise ValueError("compiler mismatch")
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
        cwd=compiler,
        check=True,
    )
    data = json.loads(index.read_bytes())
    tips = [t.split("\t") for t in (work / "tips.tsv").read_text().splitlines()]
    branches = area(tips, work / "inventory.git")
    versions = data["codex-rs/hepta-ndu"]["src/output_portfolio.rs"]
    if set(branches) != set(versions):
        raise ValueError("versions")
    files = data["experiments/multimodal_output_portfolio"]
    assembly = {
        oid for name, items in files.items() if name.endswith(".hia") for oid in items
    }
    report = {
        "selector_tips": sum(map(len, branches.values())),
        "selector_variants": {},
        "compiler": VERSION,
        "hia_paths": sum(p.endswith(".hia") for p in files),
        "hia_assembly": {},
    }
    exports = Counter()
    with subprocess.Popen(
        ["git", "--no-lazy-fetch", "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as git:
        for oid in sorted(versions):
            raw = checked_batch(git, oid.encode(), b"blob")
            functions = re.findall(r"(?m)^pub fn (\w+)", raw.decode("utf8"))
            exports.update(set(functions))
            report["selector_variants"][oid] = {
                "representative": branches[oid][0][0],
                "tips": len(branches[oid]),
                "bytes": len(raw),
                "functions": functions,
            }
        for oid in sorted(assembly):
            raw = checked_batch(git, oid.encode(), b"blob")
            entry = {
                "schema": raw.split()[1].decode(),
                "source_sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
            }
            report["hia_assembly"][oid] = entry
            try:
                program = assemble_program(raw)
                entry["assembled"] = True
                image = emit_program_machine(program)
                entry.update(
                    {
                        "image": image.sha256,
                        "exports": image.exports,
                        "profile": image.profile,
                    }
                )
            except (ValueError, RuntimeError, ArithmeticError) as e:
                entry["failure"] = type(e).__name__
                print(
                    "unable",
                    oid,
                    entry.get("assembled", False),
                    type(e).__name__,
                    str(e)[:130],
                )
        git.stdin.close()
    if git.returncode:
        raise ValueError("object read")
    report["symbols"] = dict(exports)
    report["assembled"] = sum(
        bool(v.get("assembled")) for v in report["hia_assembly"].values()
    )
    report["emitted"] = sum("image" in v for v in report["hia_assembly"].values())
    print(
        report["selector_tips"],
        report["symbols"],
        report["hia_paths"],
        len(assembly),
        report["assembled"],
        report["emitted"],
    )
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("index", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    report = check(a.work, a.index)
    with a.output.open("x") as f:
        print(json.dumps(report, indent=2), file=f)
