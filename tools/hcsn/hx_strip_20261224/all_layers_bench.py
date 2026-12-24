"""Evaluator for a write from sparse boundary observations."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter as tick
import torch
from all_layers import observe, calibration, write_network
from boundary_teachers import split, SEEDS
from hepta_flow import HeptaContinuousSpiking


def digest(t):
    return sha256(t.contiguous().numpy().tobytes()).hexdigest()


@torch.no_grad()
def measure(root):
    torch.set_num_threads(1)
    x = (
        torch.randn(256, 8, 8, dtype=torch.double, generator=torch.Generator().manual_seed(901))
        * 0.55
    )
    _, test, _, y = split()
    meta = json.loads((root / "teachers.json").read_text())
    t = tick()
    calibration()
    start = tick() - t
    rows = []
    for seed, item in zip(SEEDS, meta["results"], strict=True):
        state = torch.load(root / f"source_{seed}.pt", weights_only=True, map_location="cpu")
        assert item["seed"] == seed
        assert (
            sha256(b"".join(v.numpy().tobytes() for k, v in sorted(state.items()))).hexdigest()
            == item["weight_hash"]
        )
        source = HeptaContinuousSpiking(8, 10, dtype=torch.double).eval()
        assert set(state) == dict(source.named_parameters()).keys()
        source.load_state_dict({**source.state_dict(), **state})
        target = source(test)
        z = target.argmax(-1)
        assert digest(z.byte()) == item["prediction"]
        t = tick()
        obs = observe(source, x)
        source_cost = tick() - t
        for precision in (torch.float64, torch.float32):
            packet = obs.cast(precision)
            row = dict(
                seed=seed, wire=str(precision), bytes=packet.bytes(), measurement=source_cost
            )
            t = tick()
            try:
                candidate, stats = write_network(x, packet)
            except ValueError as ex:
                row.update(error=str(ex))
            else:
                elapsed = tick() - t
                pred = candidate(test)
                selected = pred.argmax(-1)
                errors = {
                    k: float((v - state[k]).abs().max()) for k, v in candidate.named_parameters()
                }
                row.update(
                    write=elapsed,
                    stats=stats,
                    blocks=errors,
                    max_score=float((pred - target).abs().max()),
                    prediction=digest(selected.byte()),
                    correct=int((selected == y).sum()),
                    flips=int((selected != z).sum()),
                )
            print(
                seed,
                precision,
                row.get("error"),
                row.get("max_score"),
                row.get("flips"),
                file=sys.stderr,
                flush=True,
            )
            rows.append(row)
    return dict(source=meta, init=start, probe=digest(x), results=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    args = p.parse_args()
    print(json.dumps(measure(args.root), separators=(",", ":"), allow_nan=False))
