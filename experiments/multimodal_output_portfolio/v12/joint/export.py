"""Export seed 11 without serializing executable Python objects."""
import base64
import io
import json
from pathlib import Path
import sys

import numpy as np
import torch

import positive_arm as train


def pack(net):
    buff = io.BytesIO()
    np.savez_compressed(buff, **{k: v.detach().numpy() for k, v in net.state_dict().items()})
    return base64.b64encode(buff.getvalue()).decode()


def main(root):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    net, state, *_ = train.fit(11, "hepta", train.make("train"))
    original = json.loads((root / "positive_result.json").read_text())
    row, = [r for r in original["runs"] if r["mode"] == "hepta" and r["seed"] == 11]
    assert train.checksum(state.values()) == row["final"]
    stopping = json.loads((root / "positive_stopping_result.json").read_text())
    s, = [r for r in stopping["runs"] if r["mode"] == "hepta" and r["seed"] == 11 and r["risk"]]
    assert s["sha256"] == row["final"]
    print(json.dumps(dict(seed=11, mode="hepta", sha256=row["final"], policy=s["selected"]["dynamic"],
                          weights_npz=pack(net)), separators=(",", ":")))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
