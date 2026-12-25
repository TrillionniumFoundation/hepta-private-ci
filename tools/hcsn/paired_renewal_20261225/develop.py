"""HAR validation-only screening of proxy scale and covariance regularization."""

import itertools
import json
import sys
from pathlib import Path
import torch
from bench import build, PENALTIES
from sensors import data
from fisher import fisher_body
from write import normalized_solve, set_weights


@torch.no_grad()
def develop(train, valid):
    x, y = train
    vx, vy = valid
    labels = torch.nn.functional.one_hot(y, 6).to(x)
    records = []
    for gain, ridge in itertools.product(
        [0.35, 0.7, 1.4, 2.1, 3.2, 4.8], [0.001, 0.003, 0.01, 0.03, 0.1, 1.0]
    ):
        model = build("hx_write", 113, x.device)
        z = fisher_body(model, x, y, gain, ridge)
        h = model.stream(vx)[0].mean(1)
        stats = []
        for p in PENALTIES:
            set_weights(model.head, normalized_solve(z, labels, p))
            stats.append(int((model.head(h).argmax(1) == vy).sum()))
        records.append(dict(gain=gain, ridge=ridge, n=len(vy), correct=stats))
    return records


if __name__ == "__main__":
    torch.set_num_threads(1)
    print(
        json.dumps(develop(*data("cpu", Path(sys.argv[1]).read_bytes())[:2]), indent=2)
    )
