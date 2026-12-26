"""Couple the actual Hepta session to paid predicates and verify it against the Python rules."""

import argparse
import json
import os
from pathlib import Path

import lower
import numpy as np
import service as srv
import torch
from blend_rule import SEEDS
from freeze_nine import canonical, digest, verify
from nine_data import paired
from outcome import actual
from recursive_value import history
from screen import load
from select_rule import save, sha
from study import generate
from train_nine import key, restore

import measure_revision as mr
import native_reuse as native
import priced as pr


def run(repo, study, dest, primary, training, final, reference, build, work):
    lock = json.loads(primary.read_bytes())
    frozen = json.loads(training.read_bytes())
    observed = json.loads(final.read_bytes())
    original = json.loads(reference.read_bytes())
    if (
        frozen["code"] != mr.code()
        or observed["code"] != mr.code()
        or frozen["primary"] != sha(primary)
        or observed["frozen"] != sha(training)
        or observed["reference"] != sha(reference)
        or observed["stage"] != "final"
        or original["lock"] != sha(primary)
    ):
        raise ValueError("different experiment")
    group, stats, cut, known = verify(study, repo, dest, lock)
    data = {}
    for stage in ("train", "final"):
        raw, meta = load(study, stage, group)
        if canonical(meta) != canonical(lock["integrity"][stage]) or (
            stage == "final" and known & set(raw["actor"])
        ):
            raise ValueError("wrong split")
        data[stage] = (raw, history(raw, cut), *paired(raw, stats))
    binary, gate = srv.tools(build)
    evidence = {
        "primary": sha(primary),
        "training": sha(training),
        "scores": sha(final),
        "build": sha(srv.HERE / "build_v1.json"),
        "programs": {},
        "runs": {},
        "files": {
            k: sha(Path(__file__).with_name(k))
            for k in ("native_reuse.py", "run_reuse.py")
        },
    }
    codes = {}
    for mode in native.MODES:
        tbl = native.tables(mode)
        info = lower.compile_all(work, mode, tbl)
        evidence["programs"][mode] = info
        codes[mode] = lower.Program(work, mode, tbl, info)
    for seed in SEEDS:
        name = key("hepta", seed, "E")
        _, net = restore(dest, "hepta", seed, "E")
        sig = {}
        grades = {}
        rules = frozen["models"][name]["rules"]["choose"]
        for stage, source, record in (
            ("train", "training", frozen),
            ("final", "final", observed),
        ):
            raw, law, x, allowed = data[stage]
            logits = generate(net, x)
            if digest(logits) != record["models"][name]["logits"]:
                raise ArithmeticError("wrong logits")
            sig[stage] = pr.signals(logits, allowed)
            grades[stage] = np.load(
                dest / (source + "-grades") / (name + ".npy"), allow_pickle=False
            )
            expected = (
                lock["rules"][name]["grades"]
                if stage == "train"
                else original["grade_digests"][name]
            )
            if digest(grades[stage]) != expected:
                raise ValueError("wrong outcomes")
        raw, law, *_ = data["final"]
        for mode in native.MODES:
            levels = native.values(
                data["train"][1], grades["train"], sig["train"], rules, mode
            )
            log, report = native.live(
                binary, gate, codes[mode], levels, net, raw, stats, cut, rules, mode
            )
            want = (
                pr.fixed(law.b, sig["final"], mode)
                if mode == "public-reuse"
                else pr.route(law.b, sig["final"], rules)
            )
            np.testing.assert_array_equal(log[:, :2], want.T)
            err = float(abs(log[:, 2:] - actual(grades["final"], want[0])).max())
            if err > 1e-14:
                raise ArithmeticError("quality changed")
            if (
                report["macs"]
                != (srv.BEGIN + srv.EMIT) * len(log) + report["purchases"] * srv.REFINE
            ):
                raise ArithmeticError("MAC count")
            report.update(
                max_error=err, J=observed["models"][name]["results"][mode]["J"]
            )
            evidence["runs"][name + "-" + mode] = report
            print(
                name,
                mode,
                report["requests"],
                report["purchases"],
                report["revisions"],
                report["bits"],
                err,
                flush=True,
            )
    evidence["calls"] = {mode: p.calls for mode, p in codes.items()}
    evidence["credits"] = gate.calls
    return evidence


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in (
        "repo",
        "study",
        "dest",
        "primary",
        "training",
        "final",
        "reference",
        "build",
        "work",
        "out",
    ):
        p.add_argument(name, type=Path)
    args = vars(p.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    out = args.pop("out")
    save(out, run(**args))
