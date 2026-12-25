"""Independent host study. Preserve validation-selected models for physical replay."""

import json, sys, os
from pathlib import Path
import torch
import byte_net, longer

SEEDS = [1459, 1559, 1663, 1733]


def run(path, folder):
    data = Path(path)
    prefix = byte_net.raw(data)
    passage = data.read_bytes()[700000:831073]
    dest = Path(folder).resolve()
    dest.mkdir(exist_ok=False, parents=True)
    output = Path.cwd() / "longer_host.json"
    original = byte_net.fit
    current = byte_net.assess
    active = []
    saved = {}

    def store(model, panel):
        if active and panel[0].numel() == 32768 and id(panel) == active[-1][2]:
            seed, name, _ = active[-1]
            label = f"{seed}-{name}"
            if label in saved:
                raise ValueError("multiple test reads")
            checkpoint = dest / (label + ".pt")
            torch.save(model.state_dict(), checkpoint)
            saved[label] = sum(p.numel() for p in model.parameters())
        return current(model, panel)

    def fit(name, seed, train, val, test, steps, interval, device):
        real = steps == 900 and seed in SEEDS
        if real:
            active.append((seed, name, id(test)))
        result = original(name, seed, train, val, test, steps, interval, device)
        if real:
            active.pop()
            assert saved[f"{seed}-{name}"] == result["parameters"]
        return result

    byte_net.fit = fit
    byte_net.assess = store
    os.chdir(dest)
    try:
        stats = longer.run_long(prefix, passage, "cpu", seeds=SEEDS)
        if len(saved) != len(longer.ARMS) * len(SEEDS):
            raise ValueError("incomplete")
        output.write_text(
            json.dumps(stats, allow_nan=False, separators=(",", ":")) + "\n"
        )
    finally:
        byte_net.fit, byte_net.assess = original, current
        os.chdir(output.parent)


if __name__ == "__main__":
    run(*sys.argv[1:])
