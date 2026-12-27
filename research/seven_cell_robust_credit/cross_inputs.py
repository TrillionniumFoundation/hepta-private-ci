"""Balanced twins of the pinned independent plant. No policy is run here."""
import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from tools.hcsn.foundation_20261227 import plant_task as plant


HERE = Path(__file__).resolve().parent
FOLDER = HERE / "research/hcsn_foundation_20261227"
SEEDS = tuple(range(84270001, 84270065))
REVISION = "9f30703313a5e8f9f50860792524c18e8f3fc642"
SPECS = ("constant", "reversal", "two_switch", "ramp")


def check(ok):
    if not ok:
        raise ValueError("plant evidence check failed")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def settings():
    payload = (HERE / "cross_dependencies.json").read_bytes()
    check(sha(payload) == "31c083e0f05630996289abf59f8d24e9bdaeb2734b81ff255ee0c071c3439b89")
    manifest = json.loads(payload)
    check(manifest["rev"] == REVISION and len(manifest["files"]) == 25)
    for name, digest in manifest["files"].items():
        check(sha((HERE / name).read_bytes()) == digest)
    protocol = json.loads((FOLDER / "budget_controller_protocol.json").read_bytes())
    check(tuple(protocol["target"]["families"]) == SPECS)
    return protocol


def scenarios(protocol, seeds=SEEDS):
    """Same force, initial state, amplitude and standardized noise over a block."""
    for seed in seeds:
        q = dict(protocol, seeds=[seed] * 4)
        source = [plant.make_scenario(q, j) for j in range(4)]
        for j, item in enumerate(source):
            check(item.family == SPECS[j])
            check(item.initial_position == source[0].initial_position)
            check(item.initial_velocity == source[0].initial_velocity)
            check(np.array_equal(source[0].forces, item.forces))
            check(np.array_equal(source[0].standardized_noise, item.standardized_noise))
            check(np.max(np.abs(item.targets)) == abs(source[0].targets[0]))
        for sigma in protocol["sensor"]["noise_standard_deviations"]:
            for delay in protocol["sensor"]["delay_ticks"]:
                for item in source:
                    yield replace(item, delay_ticks=delay, noise_sigma=sigma)


def sensor_key(s, protocol):
    # Negative control only. Policies cannot receive this classification.
    u0, u3 = [plant.observe(s, [0.0] * 4, i, .9, protocol)[0][2] for i in (0, 3)]
    j = min(range(4), key=lambda k: abs(protocol["sensor"]["noise_standard_deviations"][k] / .12 - u0))
    delay = round((u3 - u0) / .06)
    return j, delay


def distribution(items, protocol):
    counts = np.zeros((4, 4, 4), dtype=int)
    ids = []
    for item in items:
        j, d = sensor_key(item, protocol)
        check(d == item.delay_ticks and protocol["sensor"]["noise_standard_deviations"][j] == item.noise_sigma)
        counts[j, d, SPECS.index(item.family)] += 1
        ids.append(item.identity())
    check(len(set(ids)) == len(ids))
    return dict(count=len(ids), cells=counts.tolist(),
                sensor_only=sum(int(counts[j, d, (d-j) % 4]) for j in range(4) for d in range(4)),
                best_sensor_only=int(counts.max(axis=2).sum()),
                digest=sha(("\n".join(ids)+"\n").encode()))


def freeze():
    protocol = settings()
    old = distribution([plant.make_scenario(protocol, i) for i in range(16)], protocol)
    check(old["digest"] == "833b38d59bccdac746b3ad126502a8940bee39d5500a53753708ca108a2267b0")
    new = distribution(scenarios(protocol), protocol)
    check(old["sensor_only"] == 16 and new["best_sensor_only"] == 1024)
    check(np.all(np.asarray(new["cells"]) == 64))
    return dict(upstream=REVISION, old=old, new=new, seed_start=SEEDS[0],
                seed_end=SEEDS[-1], blocks=len(SEEDS), policy_calls=0)


if __name__ == "__main__":
    print(json.dumps(freeze(), sort_keys=True, indent=2))
