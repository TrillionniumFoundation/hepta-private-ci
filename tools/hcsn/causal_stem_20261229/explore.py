import json
import sys
import numpy as np
from program import compile_heads, episodes, measure, prompts
from stem import Stem

def sweep(name):
    sim = episodes(2912, 12, 7)
    for gain in (.25, .5, 1.):
        model = Stem(name,gain)
        h, _ = model.run(np.vstack((prompts(),sim)))
        for lags in [(0,), (0,1), (0,1,3), (0,1,3,6)]:
            stats = compile_heads(model,h[:65],lags=lags)
            print(json.dumps(dict(name=name,gain=gain,lags=lags,
                norms=[s['stored_norm'] for s in stats], **measure(sim,model.predict(h[65:])))),flush=True)

if __name__=='__main__':
    sweep(sys.argv[1])
