"""Compare a minimal layer observation scheme, fixed rows, and direct parameter transfer."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter as tick
import torch
from all_layers import observe, calibration
from all_layers_bench import digest
from boundary_teachers import split, SEEDS
from hepta_flow import HeptaContinuousSpiking
from minimal_layers import reduce_packet, write_minimal


@torch.no_grad()
def measure(root):
    torch.set_num_threads(1)
    x = (
        torch.randn(256, 8, 8, dtype=torch.double, generator=torch.Generator().manual_seed(901))
        * 0.55
    )
    _, test, _, y = split()
    meta = json.loads(Path("all_layers.json").read_text())
    assert digest(x) == meta["probe"]
    calibration()
    rows = []
    for seed, item in zip(SEEDS, meta["source"]["results"], strict=True):
        state = torch.load(root / f"source_{seed}.pt", weights_only=True, map_location="cpu")
        assert item["seed"] == seed
        assert (
            sha256(b"".join(v.numpy().tobytes() for k, v in sorted(state.items()))).hexdigest()
            == item["weight_hash"]
        )
        source = HeptaContinuousSpiking(8, 10, dtype=torch.double).eval()
        source.load_state_dict({**source.state_dict(), **state})
        target = source(test)
        z = target.argmax(-1)
        assert digest(z.byte()) == item["prediction"]
        obs = observe(source, x)
        for label in ["qr", "fixed", "parameters"]:
            t = tick()
            if label != "parameters":
                sparse = reduce_packet(obs, x, source, label == "qr")
            prepare = tick() - t
            for precision in (torch.float64, torch.float32, torch.float16):
                row = dict(seed=seed, method=label, wire=str(precision))
                if label == "parameters":
                    theta = {k: v.to(precision) for k, v in state.items()}
                    net = deepcopy(source)
                    net.load_state_dict({**net.state_dict(), **theta})
                    row["sizes"] = [sum(v.numel() * v.element_size() for v in theta.values()), 0]
                else:
                    packet = sparse.cast(precision)
                    row.update(
                        sizes=packet.sizes(),
                        prepare=prepare,
                        indices=[digest(p) for p in packet.rows],
                    )
                    t = tick()
                    try:
                        net, stats = write_minimal(x, packet)
                    except ValueError as e:
                        row.update(error=str(e))
                        rows.append(row)
                        print(seed, label, precision, str(e), file=sys.stderr, flush=True)
                        continue
                    row.update(write=tick() - t, stats=stats)
                pred = net(test)
                h = pred.argmax(-1)
                delta = {k: float((v - state[k]).abs().max()) for k, v in net.named_parameters()}
                row.update(
                    blocks=delta,
                    max_score=float((pred - target).abs().max()),
                    prediction=digest(h.byte()),
                    correct=int((h == y).sum()),
                    flips=int((h != z).sum()),
                )
                print(
                    seed,
                    label,
                    precision,
                    row["max_score"],
                    row["flips"],
                    file=sys.stderr,
                    flush=True,
                )
                rows.append(row)
    return dict(probe=meta["probe"], torch=str(torch.__version__), results=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    args = p.parse_args()
    print(json.dumps(measure(args.root), separators=(",", ":"), allow_nan=False))
