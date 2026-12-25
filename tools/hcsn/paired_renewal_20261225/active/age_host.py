"""Independent CPU seeds, confirmed old controls and cut-specific outlier costs."""

from pathlib import Path
import torch
import json, sys, os, tempfile
from torch.nn import functional as F
import byte_net
import maturity
import math


def main(path):
    data = Path(path).read_bytes()[524288 : 524288 + 131073]
    prefix = byte_net.raw(path)
    output = Path.cwd() / "maturity_host.json"
    counter = []
    base = byte_net.assess

    def check(net, panel):
        a = base(net, panel)
        if panel[0].numel() == 131072:
            with torch.inference_mode():
                scores = net(panel[0][:64])
                losses = F.cross_entropy(
                    scores.transpose(1, 2), panel[1][:64], reduction="none"
                )
                a["first64_windows_by_position"] = (
                    losses.double().mean(0) / math.log(2)
                ).tolist()
                counter.append(a["bpb"])
        return a

    byte_net.assess = check
    try:
        with tempfile.TemporaryDirectory() as loc:
            os.chdir(loc)
            info = maturity.study(prefix, data, "cpu", seeds=[461, 577, 619])
            if len(counter) != 33:
                raise ValueError("incomplete replay")
            output.write_text(
                json.dumps(info, separators=(",", ":"), allow_nan=False) + "\n"
            )
    finally:
        os.chdir(output.parent)
        byte_net.assess = base


if __name__ == "__main__":
    main(sys.argv[1])
