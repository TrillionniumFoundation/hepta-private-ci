"""Feed component digests to unmodified mainline scope and transition functions, offline."""

import argparse
import hashlib
import json
import math
import os
import subprocess
from pathlib import Path

import torch
from blend_rule import SEEDS
from select_rule import save, sha
from train_nine import STEPS, key, restore

import lock_readout
import readout
import train_readout as training

HERE = Path(__file__).resolve().parent
CRATES = HERE.parents[4] / "codex-rs"
MODULES = (
    "cell_bundle",
    "iteration",
    "learning_iteration",
    "learning_iteration_digest",
    "learning_iteration_scope",
    "learning_iteration_types",
)


def profile(obj):
    text = json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


def build(baseline, out):
    lib = baseline / "baseline/build/target/release"
    compiled = lib / "libcodex_hepta_types.rlib"
    if out.exists():
        raise ValueError("destination occupied")
    sources = {
        m: sha(CRATES / "hepta-learning-artifacts/src" / (m + ".rs")) for m in MODULES
    }
    subprocess.run(
        [
            "rustc",
            "--edition=2024",
            "-O",
            "-Dwarnings",
            "-L",
            f"dependency={lib}/deps",
            "--extern",
            f"codex_hepta_types={compiled}",
            "compatibility.rs",
            "-o",
            str(out.resolve()),
        ],
        cwd=HERE,
        check=True,
    )
    return {
        "binary": sha(out),
        "entry": sha(HERE / "compatibility.rs"),
        "types": sha(compiled),
        "modules": sources,
        "rustc": subprocess.check_output(["rustc", "--version"], text=True).strip(),
    }


def components(net, plans):
    obj = readout.identity(net)
    return [obj[k] for k in ("base", "encoder", "heads", "composition")] + [
        profile(plans["flex"]["nodes"])
    ]


def execute(binary, fields, within):
    line = " ".join(map(str, fields))
    result = subprocess.run(
        [str(binary.resolve())], input=line, text=True, capture_output=True, check=True
    )
    rows = result.stdout.splitlines()
    if len(rows) != 5:
        raise ValueError("bad ABI")
    report = {}
    for row in rows:
        tag, *d = row.split()
        if (
            not d
            or len(d[-1]) != 64
            or bytes.fromhex(d[-1]) == bytes(32)
            or tag in report
        ):
            raise ValueError("digest")
        if tag in ("Cell", "Organ"):
            state = "within" if within else "outside"
            if d[0] != state or len(d) != 2:
                raise ArithmeticError("unexpected scope")
            report[tag] = {"scope": state, "fixture_binding": d[-1]}
        else:
            if tag not in ("reset", "candidate", "parent") or len(d) != 1:
                raise ValueError("record")
            report[tag] = d[-1]
    return report


def run(repo, study, dest, folder, primary, locked, build_dir, binary):
    main = json.loads(primary.read_bytes())
    local = json.loads(locked.read_bytes())
    lock_readout.validate(repo, study, dest, folder, main, local)
    compile_record = build(build_dir, binary)
    results = {}
    for seed in SEEDS:
        par, original = restore(dest, "hepta", seed, "W")
        info = main["rules"][key("hepta", seed, "W")]
        prev = components(original, info["plans"])
        for arm in ("S", "E"):
            for scope in ("all", "heads"):
                within = scope == "heads"
                if within:
                    name = training.label(seed, arm)
                    report, model = training.recover(folder, dest, seed, arm)
                    plan = local["models"][name]["plans"]
                    path = folder / (name + ".pt")
                    rule = profile([training.code(), arm, scope])
                    elapsed = report["wall"] + report["cache_wall"]
                else:
                    name = key("hepta", seed, arm)
                    report, model = restore(dest, "hepta", seed, arm)
                    plan = main["rules"][name]["plans"]
                    path = dest / (name + ".pt")
                    rule = profile([report["code"], arm, scope])
                    elapsed = report["time"]
                current = components(model, plan)
                change = readout.changed(original, model)
                groups = sorted({readout.group(k) for k in change})
                if (
                    within
                    and groups != ["heads"]
                    or not within
                    and not {"encoder", "base"}.issubset(groups)
                ):
                    raise ArithmeticError("unexpected component update")
                payload = [
                    par["weight"],
                    main["integrity"]["train"]["panel_sha256"],
                    rule,
                    profile(
                        [sha(HERE / "PLAN_ZH.md"), sha(HERE / "../TRAINING_ZH.md")]
                    ),
                    sha(HERE / "../roster.py"),
                    main["normalization"],
                    profile(["float64", main["torch"]]),
                    sha(HERE / "../outcome.py"),
                    sha(HERE / "../generator.py"),
                    sha(HERE / "../../qvi_torch.py"),
                    *prev,
                    *current,
                    STEPS,
                    math.ceil(1000 * elapsed),
                    path.stat().st_size,
                ]
                inspection = execute(binary, payload, within)
                results[name] = {
                    "parent_sha256": par["weight"],
                    "candidate_sha256": report["weight"],
                    "components": groups,
                    "changed": change,
                    "audit": inspection,
                    "input": profile(payload),
                }
    return {
        "code": sha(Path(__file__)),
        "main": sha(primary),
        "readout": sha(locked),
        "build": compile_record,
        "checks": results,
        "release_authority": False,
        "receipt_created": False,
        "executed_cutovers": 0,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in (
        "repo",
        "study",
        "dest",
        "folder",
        "primary",
        "locked",
        "build_dir",
        "binary",
        "out",
    ):
        p.add_argument(k, type=Path)
    a = vars(p.parse_args())
    os.umask(0o077)
    torch.set_num_threads(1)
    path = a.pop("out")
    save(path, run(**a))
