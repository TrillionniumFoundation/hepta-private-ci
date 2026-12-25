"""Optional Colab panel with the same estimators at increased data scale."""
import json
import numpy as np
import torch
from torch.nn import functional as F
from data import tensors
from study import fit


def image_data(raw_data=False):
    import hashlib
    import io
    from urllib.request import urlopen
    with urlopen("https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz",timeout=60) as f:
        blob = f.read(12000000)
    if hashlib.sha256(blob).hexdigest() != "731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1":
        raise ValueError("unexpected MNIST archive")
    with np.load(io.BytesIO(blob), allow_pickle=False) as data:
        raw = torch.from_numpy(np.concatenate((data["x_train"],data["x_test"])))
        y = np.concatenate((data["y_train"],data["y_test"])).astype(np.int64)
    pooled = F.adaptive_avg_pool2d(raw[:,None].float()/255,(8,28))[:,0].numpy()
    order = np.random.default_rng(8283).permutation(60000)
    if raw_data:
        return raw, y, order
    return tensors(pooled,y,[order[:55000],order[55000:],np.arange(60000,70000)])


def execute():
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA device required")
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    meta = dict(device=torch.cuda.get_device_name(),torch=torch.__version__,
                cuda=torch.version.cuda,task="mnist",rows=[])
    parts = image_data()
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
            _, r = fit(parts,mode,method,seed,epochs=8,batch_size=1024)
            r["peak_cuda_allocated"] = torch.cuda.max_memory_allocated()
            meta["rows"].append(r)
            print(seed,mode,method,r["accuracy"],r["seconds"],flush=True)
    with open("gpu.json","w") as out:
        json.dump(meta,out,separators=(",",":"),allow_nan=False)


if __name__ == "__main__":
    execute()
