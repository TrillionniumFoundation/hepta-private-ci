"""Produce native tensor truth in an independent process without loading the wheel."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import torch
from literal_fv import FinancialChannelFVNetwork

torch.set_num_threads(1)
records = {}
for dtype in (torch.float32, torch.float64):
    torch.manual_seed(4572)
    model = FinancialChannelFVNetwork(3, 3, 2, layers=2, atoms=6, risk_channel="american_put", dtype=dtype)
    x = torch.randn(11, 6, 3, dtype=dtype) * .8
    y, states = model(x)
    observed_risk = states[-1].risk_value.detach()
    records[str(dtype)] = {"x": x, "logits": y.detach(), "put": observed_risk,
                           "state": [[t.detach() for t in row] for row in states],
                           "weights": model.state_dict()}
torch.save(records, sys.argv[2])
