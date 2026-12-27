"""Single-process public reference. Pin results before accepting any worker message."""
import argparse
import json
from pathlib import Path

from prefix import root
from student.features import demonstrations, inventory, tasks
from student.fit import fit, collect
from student.retail import LABELS, check, partitions, source_tools

from .blocks import SRC, NODES, SOURCES, bucket, digest, pack, shard, stats


def freeze():
    data = (SRC / "student/freeze.json").read_bytes()
    check(digest(data) == "8048b11d22da1c9f4e66efbf1448749a001f27ef7605c8ed4f2ee409124e43dd", "freeze")
    ref = json.loads(data)
    check(ref["actions"] == list(LABELS), "labels")
    return ref


def panel(db, repo, name):
    check(name in ("A", "feedback"), "panel")
    # The public database and the original exposure filter fix this roster.
    selected = partitions(db, repo / "data/tau2/results/final")[name]
    check([len(selected), root(selected)] == freeze()["groups"][name], "panel identity")
    return selected


def profile():
    paths = ["student/" + p for p in ("features.py", "retail.py", "fit.py", "evaluate.py",
                                       "freeze.json", "results_A.json")]
    paths += ["inputs.json", "prefix.py", "moments.py", "replay.rs"]
    return {name: digest((SRC / name).read_bytes()) for name in paths}


def reference(repo):
    ref = freeze()
    archive = repo / "data/tau2/results/final"
    tools, db = source_tools(repo)
    pilot = list(tasks(db, panel(db, repo, "feedback"), "feedback"))
    slots, demos = [], {}
    for source in SOURCES:
        records = demonstrations(archive, source)
        check(inventory(records) == ref["training"][source], "frozen inventory")
        demos[source] = records
        for node in range(NODES):
            meta, _ = shard(source, node, [r for r in records if bucket(r[0]) == node])
            slots.append(meta)
    gpt = demos["gpt"]
    initial = gpt + demos["claude"]
    old, _, curve = collect(tools, db, pilot, initial)
    check(inventory(old) == ref["training"]["corrections"] and curve == ref["feedback_curve"],
          "frozen corrections")
    fresh, _, _ = collect(tools, db, pilot, gpt)
    feedback = {}
    for base, corrections in ((initial, old), (gpt, fresh)):
        key = digest(pack(stats(base)))
        feedback[key] = dict(rows=len(corrections), records=root(corrections),
                             block=digest(pack(stats(corrections))))
    recipes = dict(combined=initial, gpt=gpt, corrected=initial + old,
                   retain_old=gpt + old, reconstructed=gpt + fresh)
    models = {}
    for name, records in recipes.items():
        heads = root(fit(records, True))
        if name in ref["models"]:
            check(heads == ref["models"][name], "reference fit")
        models[name] = dict(heads=heads, rows=len(records), block=digest(pack(stats(records))))
    check(root(old) != root(fresh) and models["retain_old"]["heads"] != models["reconstructed"]["heads"],
          "no divergence")
    return dict(profile=profile(), slots=slots, feedback=feedback, models=models)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tau_root", type=Path)
    print(json.dumps(reference(parser.parse_args().tau_root), indent=2, sort_keys=True))
