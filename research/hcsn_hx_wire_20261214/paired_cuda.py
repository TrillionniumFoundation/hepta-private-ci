"""Add matched on-device attention controls to the fused-kernel check."""
import json
from pathlib import Path
import traceback

import numpy as np
import torch
import cuda_hx as hx
import torch_compare as tc


def test():
    out = hx.main()
    if not torch.cuda.is_available():
        return out
    task = hx.load_digits()
    x = (task.images-task.images[:1078].mean((0,1)))/(task.images[:1078].std((0,1))+1e-6)
    data = torch.tensor(x,device="cuda",dtype=torch.float32)
    target = torch.tensor(task.target,device="cuda",dtype=torch.long)
    pos = torch.tensor(tc.baselines._positions(8,16),device="cuda",dtype=torch.float32)
    c = torch.tensor(np.stack([hx.flow._CALL.c.T,hx.flow._PANIC.c.T],axis=2),device="cuda").float()
    out["controls"] = {}
    for name in ("transformer","wide"):
        term = tc.scale_test(name,256,c)
        term["fit"] = tc.fit(name,13,data,target,c,pos)
        out["controls"][name] = term
    return out


if __name__=="__main__":
    try:
        result = test()
        serialized = json.dumps(result,allow_nan=False,separators=(",",":"))
        if len(serialized)>8500:
            raise ValueError("large result")
    except Exception as exc:
        serialized = json.dumps(dict(failure=type(exc).__name__,context=traceback.format_exc()[-3000:]))
    Path("result.json").write_text(serialized)
