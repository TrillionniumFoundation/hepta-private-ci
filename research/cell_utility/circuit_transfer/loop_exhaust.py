"""Compare every partial observation vector and all message orders with pinned stock forward."""
from hashlib import sha256
from itertools import product, permutations
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import json
import numpy as np

from loop_compile import KINDS, executor, graphs, shape, tokens, pack, design, save, plain, require


def run(path):
    output = {}
    with TemporaryDirectory() as work:
        folder = Path(work)
        stock = executor(path,folder)
        for name,g in graphs().items():
            radix = shape(g)+1
            states = list(product(range(radix),repeat=6))
            expected = [plain(g,s) for s in states]
            truth = np.eye(7)[expected]
            report = dict(states=len(states),counts=np.bincount(expected,minlength=7).tolist(),
                          actions=sha256(bytes(expected)).hexdigest())
            for kind in KINDS:
                tag = name+"_"+kind
                meta = save(folder,tag,*design(g,kind))
                network = stock.load(tag)
                loops = stock.loops(network["cfg"]["loops"],1,1)
                require(loops==6,"recurrence")
                logits = np.concatenate([stock.forward(network,tokens(s,radix,kind),0,loops) for s in states])
                require(np.array_equal(logits,truth),"not one-hot")
                if kind == "message":
                    test = [i%radix for i in range(6)]
                    original = plain(g,test)
                    for order in permutations(range(6)):
                        packet = pack([(i,test[i]) for i in order],radix)
                        require(stock.generate(network,packet)==[original],"message order")
                    meta["order_tests"] = 720
                report[kind] = meta
            output[name] = report
    return output


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
