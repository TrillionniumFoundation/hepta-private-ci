"""Run a published CPU HCSN checkpoint as an autoregressive character generator."""
import argparse
from pathlib import Path
import torch
from lm import Model,T


def restore(path):
    data=torch.load(path,map_location="cpu",weights_only=True)
    vocab=data["vocab"]
    model=Model(data["arm"],torch.zeros(64,4),len(vocab))
    model.load_state_dict(data["weights"])
    model.eval()
    return model,vocab,data["training"]


@torch.no_grad()
def generate(model,vocab,prompt,length,temperature,seed):
    if not prompt:raise ValueError("Supply at least one corpus character")
    if temperature<0:raise ValueError("temperature must be nonnegative")
    if length<0:raise ValueError("length must be nonnegative")
    index={c:i for i,c in enumerate(vocab)}
    try: tokens=[index[c] for c in prompt.encode("utf8")]
    except KeyError as exc:raise ValueError("Prompt contains a character outside the training alphabet") from exc
    gen=torch.Generator().manual_seed(seed)
    for _ in range(length):
        scores=model(torch.tensor(tokens[-T:])[None])[0,-1]
        token=int(scores.argmax()) if temperature==0 else int(torch.multinomial((scores/temperature).softmax(-1),1,generator=gen))
        tokens.append(token)
    return bytes(vocab[t] for t in tokens).decode("utf8")


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("checkpoint",type=Path);ap.add_argument("prompt")
    ap.add_argument("--length",type=int,default=100);ap.add_argument("--temperature",type=float,default=.8);ap.add_argument("--seed",type=int,default=97)
    a=ap.parse_args();torch.set_num_threads(1)
    model,vocab,_=restore(a.checkpoint)
    print(generate(model,vocab,a.prompt,a.length,a.temperature,a.seed))
