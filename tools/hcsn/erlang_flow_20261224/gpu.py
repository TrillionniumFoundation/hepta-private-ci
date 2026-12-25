"""Optional Colab panel with the same estimators at increased data scale."""
import json
import numpy as np
import torch
from torch.nn import functional as F
from data import split, tensors
from study import fit


def image_data():
    from torchvision.datasets import MNIST
    fit_data = MNIST("mnist",train=True,download=True)
    test_data = MNIST("mnist",train=False,download=True)
    raw = torch.cat([fit_data.data,test_data.data])
    y = torch.cat([fit_data.targets,test_data.targets]).numpy()
    pooled = F.adaptive_avg_pool2d(raw[:,None].float()/255,(8,28))[:,0].numpy()
    order = np.random.default_rng(8283).permutation(60000)
    return tensors(pooled,y,[order[:55000],order[55000:],np.arange(60000,70000)])


def execute():
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA device required")
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    meta = dict(device=torch.cuda.get_device_name(),torch=torch.__version__,
                cuda=torch.version.cuda,task="mnist",rows=[])
    try:
        parts = image_data()
    except (ImportError, OSError, RuntimeError) as err:
        meta.update(task="digits", fallback=type(err).__name__)
        parts = split("digits",2)
    parts = [(x.cuda(),y.cuda()) for x,y in parts]
    meta["sizes"] = [len(x) for x,_ in parts]
    arms = [("dual","write"),("dual","bp"),("dual","hybrid"),("dual","head"),
            ("tanh","write"),("tanh","bp"),("lif","bp"),("transformer","bp")]
    for mode,method in arms:
        fit([(x[:80],y[:80]) for x,y in parts],mode,method,119,1)
    for seed in (501,502,503):
        for i in np.random.default_rng(seed).permutation(len(arms)):
            mode,method = arms[i]
            torch.cuda.reset_peak_memory_stats()
            _, r = fit(parts,mode,method,seed,epochs=8,batch_size=1024 if meta["task"]=="mnist" else 128)
            r["peak_cuda_allocated"] = torch.cuda.max_memory_allocated()
            meta["rows"].append(r)
            print(seed,mode,method,r["accuracy"],r["seconds"],flush=True)
    with open("gpu.json","w") as out:
        json.dump(meta,out,separators=(",",":"),allow_nan=False)


if __name__ == "__main__":
    execute()
