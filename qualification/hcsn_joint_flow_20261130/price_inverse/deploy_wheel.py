"""Run the two compiled contracts in the installed wheel with identical trainable initialization."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import torch

HERE=Path(__file__).resolve().parent


def check(wheel):
    record=json.loads((HERE/"deployment.json").read_text())
    with tempfile.TemporaryDirectory() as path:
        subprocess.run([sys.executable,"-I","-m","pip","install","--target",path,"--disable-pip-version-check",
                        "--no-index","--no-deps",str(wheel.resolve())],check=True,capture_output=True)
        sys.path.insert(0,path)
        import hepta_continuous_spiking as pkg
        assert Path(pkg.__file__).resolve().is_relative_to(Path(path))
        torch.set_num_threads(1)
        outcomes=[]
        last=[]
        for family in record["families"]:
            law=pkg.Contract(**family["calibrated_contract"])
            torch.manual_seed(13910)
            net=pkg.HeptaContinuousSpikingNetwork(2,2,2,atoms=6,layers=2,law=law)
            frames=torch.linspace(-.8,.8,24,dtype=torch.float64).reshape(6,2,2).requires_grad_()
            y,state=net(frames)
            grad=torch.autograd.grad(y[-1].square().sum(),frames)[0]
            left,carry=net(frames[:3]);right,end=net(frames[3:],carry)
            err=(torch.cat((left,right))-y).abs().max().item()
            assert err==0 and grad.isfinite().all() and grad.abs().max().item()>0
            outcomes.append({"arm":net.risk_channel,"stream_error":err,"input_grad_max":grad.abs().max().item(),
                             "end_logits":y[-1].detach().tolist()})
            last.append(y.detach())
        delta=(last[1]-last[0]).abs().max().item()
        assert delta>0
    out={"wheel_sha256":hashlib.sha256(wheel.read_bytes()).hexdigest(),"torch_version":torch.__version__,
         "fixed_seed":13910,"single_fixture_max_logit_difference":delta,"cases":outcomes}
    (HERE/"wheel_execution.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("wheel",type=Path)
    check(p.parse_args().wheel)
