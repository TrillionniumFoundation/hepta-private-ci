"""Evaluation choices fixed before generating or scoring the new seed panel."""
import hashlib
import json
from pathlib import Path

import numpy as np

SEED_BASE = 91031000
PAIRS = 128
BASE_COMMIT = "589c5815f21d8612d0dcc931cd27a98addd58649"
SCENARIOS = (
    ("static_iid", ((64, .65, 0.),), ()),
    ("markov_iid", ((64, .8, .125),), ()),
    ("forced_iid", ((64, .8, 0.),), (48,)),
    ("static_long_shift", ((128, .6, 0.),), ()),
    ("markov_high_hazard", ((64, .8, .25),), ()),
    ("double_switch", ((96, .8, 0.),), (32, 80)),
    ("regime_static_to_markov", ((128, .8, 0.), (256, .8, .25)), ()),
    ("regime_markov_to_static", ((128, .8, .25), (256, .8, 0.)), ()),
    ("regime_reliability_drop", ((128, .9, .1), (256, .6, .1)), ()),
    ("regime_multiple", ((64, .9, 0.), (128, .6, .3),
                        (192, .75, .02), (256, .9, .1)), ()),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def histories():
    for group, (name, phases, switches) in enumerate(SCENARIOS):
        length = phases[-1][0]
        for pair in range(PAIRS):
            seed = SEED_BASE + group * 100000 + pair
            rng = np.random.Generator(np.random.PCG64(seed))
            flip, correct = rng.random(length), rng.random(length)
            truth, observations = np.ones(length, dtype=int), np.ones(length, dtype=int)
            phase = 0
            for index in range(length):
                while index >= phases[phase][0]:
                    phase += 1
                _, reliability, hazard = phases[phase]
                if index:
                    changed = index in switches or flip[index] < hazard
                    truth[index] = -truth[index - 1] if changed else truth[index - 1]
                observations[index] = truth[index] * (1 if correct[index] < reliability else -1)
            for mirror in (1, -1):
                yield dict(family=name, pair=pair, seed=seed, mirror=mirror,
                           label=int(mirror * truth[-1]),
                           observations="".join("+" if x * mirror == 1 else "-"
                                                for x in observations))


def validate_baseline(root):
    root = Path(root).resolve(strict=True)
    manifest = json.loads((root / "BASELINE_FILES.json").read_text())
    if manifest["commit"] != BASE_COMMIT or len(manifest["files"]) != 102:
        raise ValueError("wrong historical source manifest")
    for relative, expected in manifest["files"].items():
        if sha((root / relative).read_bytes()) != expected:
            raise ValueError("historical source changed: " + relative)
    for relative in ("tools/__init__.py", "tools/hcsn/__init__.py"):
        if (root / relative).read_bytes() != b"":
            raise ValueError("only the two declared empty local import markers are allowed")
    return manifest


def source_hashes(root):
    root = Path(root)
    selected = (
        "tools/hcsn/numeric_belief_20261231/model.py",
        "tools/hcsn/numeric_belief_20261231/compiler.py",
        "tools/hcsn/regime_belief_20261231/model.py",
        "tools/hcsn/regime_belief_20261231/compiler.py",
        "tools/hcsn/regime_belief_evaluation_20261231/protocol.py",
        "tools/hcsn/regime_belief_evaluation_20261231/panel.py",
        "tools/hcsn/regime_belief_evaluation_20261231/historical.py",
        "tools/hcsn/regime_belief_evaluation_20261231/reaggregate.py",
    )
    return {name: sha((root / name).read_bytes()) for name in selected}
