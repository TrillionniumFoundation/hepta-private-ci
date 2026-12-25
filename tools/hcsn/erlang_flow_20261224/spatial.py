"""Compare raw, spatially local and static writes on the very same MNIST images."""
import json
import torch
from torch.nn import functional as F
import numpy as np
from study import fit
from gpu import image_data
from data import tensors


def local_channels(x):
    # No label-dependent processing. Use four finite differences and both signs.
    x = x.float().unsqueeze(1)/255
    padded = F.pad(x,(1,1,1,1))
    dirs = torch.cat([padded[:,:,i:i+28,j:j+28]-x for i,j in ((0,1),(1,0),(0,0),(0,2))],1)
    maps = torch.cat([x,dirs.clamp_min(0),(-dirs).clamp_min(0)],1)
    tiles = F.avg_pool2d(F.pad(maps,(2,2,2,2)),4)
    return tiles.permute(0,2,3,1).reshape(len(x),8,-1)


def run_spatial():
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    raw, y, order = image_data(raw_data=True)
    result = dict(device=torch.cuda.get_device_name(), torch=torch.__version__, rows=[])
    for name in ["lossless","direction"]:
        if name == "lossless":
            x = F.pad(raw[:,None].float()/255,(0,0,2,2)).reshape(len(raw),8,-1)
        else:
            x = torch.cat([local_channels(batch) for batch in raw.split(2000)])
        parts = tensors(x.numpy(),y,[order[:55000],order[55000:],np.arange(60000,70000)])
        parts = [(x.cuda(),k.cuda()) for x,k in parts]
        arms = [(mode,"write") for mode in ("dual","tanh","no_call","no_put","no_reset","lif")]
        arms += [("dual","head"),("dual","bp"),("dual","hybrid"),("tanh","bp"),("transformer","bp")]
        for mode,method in arms:
            fit([(x[:64],k[:64]) for x,k in parts],mode,method,131,epochs=1)
        for seed in (601,602,603):
            for idx in np.random.default_rng(seed).permutation(len(arms)):
                mode,method = arms[idx]
                # Writes with supervised columns are deterministic on this split.
                _, row = fit(parts,mode,method,seed,epochs=8,batch_size=1024)
                row.update(feature=name)
                result["rows"].append(row)
                print(name,seed,mode,method,row["accuracy"],round(row["seconds"],4),flush=True)
    with open("gpu.json","w") as f:
        json.dump(result,f,separators=(",",":"),allow_nan=False)


if __name__ == "__main__":
    run_spatial()
