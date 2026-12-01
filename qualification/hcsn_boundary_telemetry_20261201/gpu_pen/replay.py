"""Reload all CUDA-trained weights on CPU; check predictions and a 25-row logit trace."""
import argparse
import base64
import io
import json
import tempfile
import zlib
from pathlib import Path
import numpy as np
import torch
from build import build
from experiment import Net

def run(archive,result):
    torch.set_num_threads(1)
    r=json.loads(result.read_bytes())
    assert r["device"]=="cuda" and r["device_check"]==10416 and "T4" in r["model"]
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"payload.py"
        build(archive,path)
        s=path.read_text().split("\nPAYLOAD=",1)[1].splitlines()[0].strip("'")
        n=np.load(io.BytesIO(zlib.decompress(base64.b64decode(s))))
        x=torch.tensor(n["x"],dtype=torch.float32).reshape(-1,8,2)
        xt=torch.tensor(n["xt"],dtype=torch.float32).reshape(-1,8,2)
        y=torch.from_numpy(n["yt"])
        xt=(xt-x.mean((0,1)))/x.std((0,1),unbiased=False)
        out=[]
        for row in r["rows"]:
            tab=torch.from_numpy(n["generic" if row["name"]=="generic" else "native"])
            net=Net(row["name"],tab)
            for key,p in net.named_parameters():
                p.data.copy_(torch.tensor(row["state"][key]))
            with torch.no_grad():
                logits=torch.cat([net(b) for b in xt.split(512)])
            mae=(logits[:25]-torch.tensor(row["replay25"])).abs()
            out.append(dict(name=row["name"],cuda_correct=row["full"][0],cpu_correct=int((logits.argmax(1)==y).sum()),
                            max_absolute=float(mae.max()),mean_absolute=float(mae.mean())))
    return out

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("archive",type=Path);a.add_argument("result",type=Path)
    print(json.dumps(run(**vars(a.parse_args())),indent=2))
