"""Independent, offline CPU executions of each context-transfer seed."""

import argparse
import json
from pathlib import Path
import context_job as a


def run(root, seed):
    a.torch.set_num_threads(1)
    device = a.torch.device("cpu")
    stream = a.Stream(device)
    eng = a.units(stream)
    parts = a.corpus(Path(root) / "shakespeare_bytes.txt")
    checks = a.check(stream)
    lif = a.check_lif(eng[-1])
    warm = a.framing(parts, True, stream)
    for k in a.KINDS:
        a.fit(warm, eng, k, 131, True)
    data = a.framing(parts, False, stream)
    order = list(a.KINDS)
    a.random.Random(seed + 7933).shuffle(order)
    rows = []
    for k in order:
        z = a.fit(data, eng, k, seed, False)
        rows.append(z)
        print(k, z["seconds"], [r["online"]["bits"] for r in z["scores"]], flush=True)
    return dict(
        source=a.CHAR_SHA,
        device="cpu",
        torch=str(a.torch.__version__),
        check=checks,
        lif=lif,
        lengths=[len(data[0][0]), len(data[1][1][0][0]), len(data[1][1][1][0])],
        counts=[r[-1] for r in data[1]],
        results=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root")
    parser.add_argument("seed", type=int, choices=(409, 557, 683))
    args = parser.parse_args()
    doc = run(args.root, args.seed)
    Path(f"context_cpu_{args.seed}.json").write_text(
        json.dumps(doc, allow_nan=False, separators=(",", ":")) + "\n"
    )
