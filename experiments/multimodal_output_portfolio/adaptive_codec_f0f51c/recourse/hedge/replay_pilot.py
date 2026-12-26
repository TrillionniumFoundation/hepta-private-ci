"""Exercise each compiled draw mode on the same short training-only slice."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
import service
import torch
import train_guard as tg
from freeze_nine import digest, normal
from recursive_value import history
from screen import groups, load
from select_rule import sha
from train_nine import restore

import freeze_hedge as fh
import ticketing
from realize import Generator, execute


def run(
    repo, study, dest, primary, folder, new, policies, receipt, artifacts, build, work
):
    lock = json.loads(policies.read_bytes())
    bins = json.loads(receipt.read_bytes())
    if bins["lock"] != sha(policies) or bins["source"] != sha(Path(ticketing.__file__)):
        raise ValueError("wrong dispatch")
    stats, cut, source = normal(dest)
    raw, meta = load(study, "train", groups(repo))
    if source != meta["panel_sha256"]:
        raise ValueError("training data")
    n = len(raw["actor"])
    ids = np.arange(0, n, 97)
    raw = {k: v[ids] for k, v in raw.items() if len(v) == n}
    law = history(raw, cut)
    _, gate = service.tools(build)
    work.mkdir(mode=0o700, parents=True)
    info = {
        "program": sha(Path(__file__)),
        "run": sha(Path(__file__).with_name("realize.py")),
        "lock": sha(policies),
        "programs": sha(receipt),
        "checks": {},
    }
    for task, kind, seed in (
        ("R", "hepta", 17),
        ("SN", "hepta", 71),
        ("N", "hepta", 131),
        ("N", "direct", 131),
    ):
        model = f"{kind}-{seed}"
        label = model + "-" + task
        rows = lock["models"][model]["plans"][task]["lottery"]
        machine = ticketing.Dispatcher(
            artifacts, label, rows, task, bins["programs"][label]
        )
        models = {}
        panels = {}
        for arm in sorted({a.arm for a in machine.assets}):
            old = arm in ("E", "S")
            ref = json.loads((primary if old else new).read_bytes())["rules"][
                model + "-" + arm
            ]
            report, net = (
                restore(dest, kind, seed, arm)
                if old
                else tg.recover(dest, folder, primary, kind, seed, arm)
            )
            if report["weight"] != ref["training" if old else "summary"]["weight"]:
                raise ValueError("changed model")
            models[arm] = Generator(net.eval())
            g = np.load(
                (dest if old else folder)
                / "training-grades"
                / (model + "-" + arm + ".npy"),
                allow_pickle=False,
            )
            if digest(g) != ref["grades"]:
                raise ValueError("wrong grades")
            panels[arm] = g[np.r_[ids, ids + n]]
        row = execute(
            raw, law, stats, cut, models, panels, gate, machine, work / label, seed
        )
        info["checks"][label] = {
            k: row[k]
            for k in (
                "rendered",
                "files",
                "steps",
                "max_err",
                "actions",
                "seal",
                "seconds",
                "ticket_hash",
            )
        }
        print(label, row["rendered"], row["max_err"], row["steps"], flush=True)
    return info


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in (
        "repo",
        "study",
        "dest",
        "primary",
        "folder",
        "new",
        "policies",
        "receipt",
        "artifacts",
        "build",
        "work",
        "out",
    ):
        p.add_argument(k, type=Path)
    a = vars(p.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    fh.compact(a.pop("out"), run(**a))
