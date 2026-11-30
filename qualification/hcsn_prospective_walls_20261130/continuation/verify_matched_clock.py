"""Read-only verification of the registered Flickr8k matched-clock checkpoints."""
import argparse
import datetime
import hashlib
import json
import math
from pathlib import Path


SEEDS = (1543, 1559, 1571)
ARMS = ("full", "noprice", "lif", "attention")
BUDGETS = (60, 240, 960, 3840, 6120)


def checksum(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def inspect(root, budget):
    points = []
    missing = []
    initial = {}
    clock = f"s{budget}"
    for seed in SEEDS:
        for arm in ARMS:
            folder = root / f"{seed}-{arm}"
            manifest = folder / "progress.json"
            if not manifest.is_file():
                missing.append(folder.name)
                continue
            info = json.loads(manifest.read_bytes())
            if (info["seed"], info["arm"]) != (seed, arm):
                raise ValueError(f"wrong seed/arm in {folder.name}")
            initial[seed, arm] = info["initial_trainable_sha256"]
            point = info["points"].get(clock)
            if point is None:
                missing.append(folder.name)
                continue
            if not (math.isfinite(point["active_s"]) and math.isfinite(info["active_s"])
                    and type(point["step"]) is int and type(info["step"]) is int
                    and budget <= point["active_s"] <= info["active_s"]
                    and 0 < point["step"] <= info["step"]):
                raise ValueError(f"checkpoint accounting inconsistent in {folder.name}")
            weight = folder / f"{clock}.pt"
            physical_digest = checksum(weight)
            if physical_digest != point["sha256"]:
                raise ValueError(f"digest mismatch in {folder.name}/{clock}.pt")
            points.append(dict(seed=seed, arm=arm, active_s=point["active_s"],
                               step=point["step"], weight_sha256=physical_digest,
                               weight_bytes=weight.stat().st_size))
    for seed in SEEDS:
        if (seed, "full") in initial and (seed, "noprice") in initial:
            if initial[seed, "full"] != initial[seed, "noprice"]:
                raise ValueError(f"full/noprice initial trainables differ for seed {seed}")
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    return dict(observed_utc=stamp, budget_per_seed_arm_s=budget,
                matched_panel_complete=len(points) == len(SEEDS) * len(ARMS),
                verified_points=points, pending=missing,
                total_active_s_at_points=sum(p["active_s"] for p in points),
                total_steps_at_points=sum(p["step"] for p in points),
                binding_sha256=checksum(root / "BINDING.json"),
                normalization_sha256=checksum(root / "NORMALIZATION.json"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output_directory", type=Path)
    cli.add_argument("--budget", required=True, type=int, choices=BUDGETS)
    args = cli.parse_args()
    print(json.dumps(inspect(args.output_directory, args.budget), sort_keys=True))
