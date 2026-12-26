"""Checkpoint the frozen encoder protocol locally, one tested arm per atomic write."""

from pathlib import Path
import sys
import json
import hashlib
from time import process_time
import torch
from relation_net import SEEDS, ARMS, train, INPUT, coefficients, digest


def run(path, out):
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != INPUT:
        raise ValueError("data")
    out.mkdir(exist_ok=True)
    torch.set_num_threads(1)
    tables = coefficients()
    fixed = dict(
        inputs=INPUT,
        device="cpu",
        torch=str(torch.__version__),
        steps=192,
        tables=[digest(x) for x in tables],
        source={
            f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
            for f in [
                "relation_host.py",
                "relation_net.py",
                "abandonment.py",
                "amount_pair.py",
                "contract_table.py",
                "../quotes.py",
            ]
        },
    )
    for j, seed in enumerate(SEEDS):
        for mode, item in json.loads(payload).items():
            dest = out / f"learn_{mode}_{seed}.json"
            base = dict(**fixed, mode=mode, seed=seed)
            data = (
                json.loads(dest.read_text())
                if dest.exists()
                else dict(**base, records=[])
            )
            assert all(data[k] == v for k, v in base.items())
            arms = ARMS[2 * j :] + ARMS[: 2 * j]
            assert [x["model"] for x in data["records"]] == arms[: len(data["records"])]
            for arm in arms[len(data["records"]) :]:
                t = process_time()
                row = train(item, seed, arm, 192, "cpu", tables, False)
                row["process_with_checks"] = process_time() - t
                data["records"].append(row)
                tmp = dest.with_suffix(".incomplete")
                tmp.write_text(
                    json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n"
                )
                tmp.replace(dest)
                print(
                    mode,
                    seed,
                    arm,
                    row["history"][-1],
                    row["train"],
                    row.get("physical"),
                    flush=True,
                )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
