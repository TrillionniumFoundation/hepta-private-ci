"""Second, exploratory pass with an affine current and a C1 reset."""
import json
import sys
import numpy as np
import benchmark as b

def run(folder=None):
    f=b.build()
    current,spikes=b.data(folder)
    first=json.loads((b.HERE/"results.json").read_text())
    out={}
    for model in ("A","B"):
        for tag in ("lif","hx","no_call","no_put","two","leak"):
            if model=="B" and tag in ("lif","leak"):continue
            if tag=="lif":
                ev,params=b.simulate(f,current,model,tag)
                assert first["A_lif"]==b.test(spikes,ev,params)
                continue
            for strength in ((.25,1.) if tag!="leak" else (0.,)):
                for eps in (.0001,.001):
                    ev,params=b.simulate(f,current,model,tag,(strength,eps))
                    out[f"{model}_{tag}_{strength}_{eps}"]=b.test(spikes,ev,params)
    return out

if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),separators=(",",":"),allow_nan=False))
