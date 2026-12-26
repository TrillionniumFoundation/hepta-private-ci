"""Use the native HIA result for both actual metered decisions in each trial."""

import argparse
import json
from pathlib import Path

import torch
from control import T
from evaluate import inventory, load_model, read_seal, sha, sources
from hia_order import SCALE, Order
from live import SEED, replay
from media import evaluate_panel, load, observe, roster, train_expert


class Native:
    def __init__(self, model, gate):
        self.model = model
        self.gate = gate
        self.count = 0
        self.uncertain = 0
        self.mismatches = 0
        self.minimum = None

    def choose(self, logits, held):
        values = logits[0].tolist()
        ordered = sorted(values, reverse=True)
        margin = ordered[0] - ordered[1]
        self.minimum = margin if self.minimum is None else min(margin, self.minimum)
        self.uncertain += int(margin <= 1 / SCALE)
        action, after = self.gate.decide(values, held, 3 - held)
        self.count += 1
        expected = values.index(ordered[0])
        if held and expected:
            expected = 3 - held
        # The FP64 check only monitors the action. There is no silent fallback.
        if action != expected:
            self.mismatches += 1
            raise ArithmeticError("HIA changed the model's selected action")
        return action, after

    def begin(self, x):
        score, carry = self.model.begin(torch.as_tensor(x, dtype=T))
        action, after = self.choose(score, 0)
        return action, (carry, after)

    def resume(self, state, first, x):
        carry, mask = state
        if first != mask or mask not in (1, 2):
            raise ValueError("wrong observation acknowledgment")
        score = self.model.resume(
            carry, torch.tensor([first]), torch.as_tensor(x, dtype=T)
        )
        chosen, new = self.choose(score, mask)
        if new not in (mask, 3):
            raise ValueError("invalid next mask")
        return bool(chosen)


@torch.no_grad()
def run(root, stage, seal, image, build):
    torch.set_num_threads(1)
    if sha(Path(__file__).with_name("order.hia")) != build["source_sha256"]:
        raise ValueError("different HIA source")
    gate = Order(image, build["shared_sha256"])
    bank = root / "rav"
    people = range(13, 17) if stage == "tune" else range(17, 25)
    fits = inventory(root / "fits")
    if (
        seal["stage"] != "tune"
        or seal["identity"]["source"] != sources()
        or seal["identity"]["weights"]
        != {k: v["checkpoint_sha256"] for k, v in fits.items()}
    ):
        raise ValueError("unrecognized frozen policy")
    roster(bank, range(1, people.stop))
    train = load(bank, range(1, 13))
    experts = [train_expert(train, i) for i in range(4)]
    data = load(bank, people)
    x, q = evaluate_panel(experts, data)
    forecasts = [
        [experts[i].predict(observe(data, i, t)) for i in range(4)]
        for t in (False, True)
    ]
    result = {
        "stage": stage,
        "seed": SEED,
        "native_sha256": build["shared_sha256"],
        "runs": {},
    }
    for arm in ("qvi", "direct"):
        model = load_model(root / "fits", fits, arm, SEED)
        actor = Native(model, gate)
        paths = torch.cat(
            [model.greedy(a) for a in torch.as_tensor(x, dtype=T).split(96)]
        ).numpy()
        row = replay(actor, experts, data, forecasts, paths, q)
        row.update(
            native_calls=actor.count,
            within_quantization_bound=actor.uncertain,
            minimum_margin=actor.minimum,
            mismatches=actor.mismatches,
        )
        result["runs"][arm] = row
        print(
            arm,
            row["native_calls"],
            row["minimum_margin"],
            row["mismatches"],
            row["result"]["ce"],
            flush=True,
        )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("stage", choices=("tune", "held"))
    p.add_argument("seal", type=Path)
    p.add_argument("digest")
    p.add_argument("image", type=Path)
    p.add_argument("build", type=Path)
    p.add_argument("result", type=Path)
    args = p.parse_args()
    if args.result.exists():
        raise ValueError("would overwrite evidence")
    result = run(
        args.root,
        args.stage,
        read_seal(args.seal, args.digest),
        args.image,
        json.loads(args.build.read_bytes()),
    )
    result["seal_sha256"] = args.digest
    with args.result.open("x") as f:
        print(json.dumps(result, indent=2, allow_nan=False), file=f)
