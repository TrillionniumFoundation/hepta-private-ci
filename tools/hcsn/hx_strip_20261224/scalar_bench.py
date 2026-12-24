"""All sixteen independent precision patterns and the three low-bandwidth alternatives."""

import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from time import perf_counter as tick
import torch
from all_layers import observe, calibration, decode_contract, first_drive
from all_layers_bench import digest
from boundary_teachers import split, SEEDS
from hepta_flow import HeptaContinuousSpiking
from minimal_layers import Minimal, reduce_packet, write_minimal
from scalar_transport import encode, decode, unpack


def failure(flow, p):
    try:
        a = decode_contract(p.calibration.double())
    except ValueError:
        return "calibration"
    for i, m in enumerate(p.first):
        try:
            first_drive(flow, a[i], m.double())
        except ValueError:
            return "layer" + str(i + 1)
    return "solve"


def cast(obs, bits):
    fields = [
        a.to(torch.half if bit == "1" else torch.float)
        for bit, a in zip(bits, [obs.calibration, *obs.first, obs.scores], strict=True)
    ]
    return Minimal(fields[0], tuple(fields[1:-1]), fields[-1], obs.rows)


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
        obs = reduce_packet(observe(source, x), x, source, True)

        def run(tag, transform=None, integer=None):
            t = tick()
            row = dict(seed=seed, method=tag)
            if transform is None:
                packet = cast(obs, tag)
                row["bytes"] = sum(packet.sizes())
            else:
                code = encode(obs, transform, integer)
                row["bytes"] = code.bytes()
            row["pack"] = tick() - t
            t = tick()
            try:
                net, stats = write_minimal(x, packet) if transform is None else decode(x, code)
            except ValueError as e:
                row.update(
                    error=str(e),
                    where=(
                        "decode"
                        if transform
                        else failure(source.flow, packet if transform is None else unpack(code))
                    ),
                )
            else:
                row["write"] = tick() - t
                pred = net(test)
                h = pred.argmax(-1)

                def maximum(prefix):
                    return max(
                        float((v - state[k]).abs().max())
                        for k, v in net.named_parameters()
                        if k.startswith(prefix)
                    )

                row.update(
                    blocks=[maximum(k) for k in ("contract_logit", "blocks.0", "blocks.1", "head")],
                    max_score=float((pred - target).abs().max()),
                    prediction=digest(h.byte()),
                    correct=int((h == y).sum()),
                    flips=int((h != z).sum()),
                )
            rows.append(row)
            print(seed, tag, row.get("flips"), row.get("where"), file=sys.stderr, flush=True)

        for bits in product("01", repeat=4):
            run("".join(bits))
        run("raw16", False, True)
        run("inverse_half", True, False)
        run("inverse16", True, True)
    return dict(probe=meta["probe"], torch=str(torch.__version__), results=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    args = p.parse_args()
    print(json.dumps(measure(args.root), separators=(",", ":"), allow_nan=False))
