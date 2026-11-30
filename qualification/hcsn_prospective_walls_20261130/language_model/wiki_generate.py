"""Generate bytes from a recovered larger-trunk checkpoint with its trained tables."""
import argparse
from pathlib import Path
import torch
from wiki_model import Big,T


@torch.no_grad()
def generate(checkpoint,prompt,count,temperature,seed):
    if not prompt or count<0 or temperature<0:
        raise ValueError("A nonempty prompt, nonnegative length and nonnegative temperature are required")
    ck=torch.load(checkpoint,map_location="cpu",weights_only=True)
    model=Big(ck["arm"],torch.zeros(64,4))
    model.load_state_dict(ck["state"]);model.eval()
    result=bytearray(prompt)
    rng=torch.Generator().manual_seed(seed)
    for _ in range(count):
        context=torch.tensor(result[-T:],dtype=torch.long)[None]
        z=model(context)[0,-1]
        token=int(z.argmax()) if temperature==0 else int(torch.multinomial((z/temperature).softmax(0),1,generator=rng))
        result.append(token)
    return bytes(result)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("checkpoint",type=Path);p.add_argument("prompt")
    p.add_argument("--length",type=int,default=128);p.add_argument("--temperature",type=float,default=.8)
    p.add_argument("--seed",type=int,default=97);p.add_argument("--out-bytes",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    out=generate(a.checkpoint,a.prompt.encode("utf-8"),a.length,a.temperature,a.seed)
    if a.out_bytes:a.out_bytes.write_bytes(out)
    else:print(out.decode("utf-8",errors="replace"))
