"""Run the frozen paired fits on a separately identified local ROCm/CUDA device."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
from time import perf_counter
import numpy as np
import torch


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    opts=parser.parse_args()
    spec=importlib.util.spec_from_file_location("wald",opts.source)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert torch.cuda.is_available()
    torch.set_num_threads(1)
    device=torch.cuda.get_device_name(0)
    started=perf_counter()
    check=torch.arange(128,dtype=torch.float64,device="cuda").reshape(8,16)
    sentinel=(check @ check.T).sum().item()
    assert sentinel == 4150784
    init=module.clock()
    warm=module.data(np.random.default_rng(5125),48,64)
    for name in module.METHODS:
        module.fit(name,warm)
    warm_done=module.clock()
    rows=[]
    for seed in module.SEEDS:
        for count in (64,256):
            train_key,test_key,order=np.random.SeedSequence([seed,count]).spawn(3)
            train=module.data(np.random.default_rng(train_key),256,count)
            test=module.data(np.random.default_rng(test_key),512,96)
            for name in np.random.default_rng(order).permutation(module.METHODS):
                w,kind,details=module.fit(name,train)
                assessment=module.clock()
                score=module.nll(w,module.upload(test),kind).item()
                evaluated=module.clock()
                assert np.isfinite(score)
                rows.append(dict(seed=seed,repeats=count,method=str(name),heldout_nll=float(score),
                                 eval_s=evaluated-assessment,weights=w.cpu().tolist(),**details))
    result=dict(key=module.KEY,source_sha256=hashlib.sha256(opts.source.read_bytes()).hexdigest(),
                device=device,rocm=torch.version.hip,cuda=torch.version.cuda,torch=torch.__version__,
                python=platform.python_version(),gpu_check=sentinel,init_s=init-started,
                warmup_s=warm_done-init,wall_s=module.clock()-started,rows=rows)
    opts.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"hardware":device,"rows":len(rows),"seconds":result["wall_s"]}))


if __name__=="__main__":
    main()
