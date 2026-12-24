"""Replay only the preselected rolling models. Export the weights for blinded inverse tests."""

import argparse
import json
from pathlib import Path
import torch
from torch.nn import functional as F

from roll_har import load, BATCH, SEEDS, Encoder, output, info


def refit(seed, train, val, test):
    data = json.loads(Path(f"roll_har_{seed}.json").read_text())["arms"]["roll"]
    torch.manual_seed(seed)
    net = Encoder("roll")
    opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
    g = torch.Generator().manual_seed(seed + 333)
    for ep in range(data["chosen"]):
        net.train()
        for idx in torch.randperm(len(train[0]), generator=g).split(BATCH):
            opt.zero_grad(set_to_none=True)
            F.cross_entropy(net(train[0][idx]), train[1][idx]).backward()
            opt.step()
        net.eval()
        valid = int((output(net, val[0]).argmax(1) == val[1]).sum())
        assert valid == data["history"][ep][0]
        print(seed, ep + 1, valid, flush=True)
    got = info(output(net, test[0]), test[1])
    assert got["guesses"] == data["guesses"]
    return dict(
        seed=seed, epoch=data["chosen"], params={k: t.tolist() for k, t in net.state_dict().items()}
    )


def restore(seed):
    obj = json.loads(Path(f"roll_teacher_{seed}.json").read_text())
    assert obj["seed"] == seed
    net = Encoder("roll")
    net.load_state_dict({k: torch.tensor(v) for k, v in obj["params"].items()})
    return net.eval()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("seed", type=int, choices=SEEDS)
    seed = p.parse_args().seed
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train, val, test, key = load()
    weights = refit(seed, train, val, test)
    Path(f"roll_teacher_{seed}.json").write_text(json.dumps(weights, allow_nan=False) + "\n")
