"""Strengthen an initial weak permutation fixture with all actions and an erased link."""
from hashlib import sha256
from itertools import permutations, product
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

from loop_compile import design, save, shape, graphs, executor, pack, tokens, plain, require


def run(source):
    results = {}
    with TemporaryDirectory() as work:
        folder = Path(work)
        stock = executor(source,folder)
        for name,g in graphs().items():
            r = shape(g)+1
            cfg, weights = design(g,"message")
            save(folder,name,cfg,weights)
            net = stock.load(name)
            rows = list(product(range(r),repeat=6))
            correct = [plain(g,s) for s in rows]
            probes = []
            for action in range(7):
                # Fewest unknown symbols except for the queried symbol itself.
                s = min((s for s,y in zip(rows,correct) if y==action),key=lambda v:(v.count(0),v))
                words = sha256()
                unique = set()
                for order in permutations(range(6)):
                    packet = pack([(i,s[i]) for i in order],r)
                    pred, = stock.generate(net,packet)
                    require(pred == action,"label under permutation")
                    words.update(bytes([pred]))
                    unique.add(tuple(v[0] for v in packet))
                require(len(unique)==720,"orders")
                probes.append(dict(action=action,state=s,orders=len(unique),digest=words.hexdigest()))
            weights["L0.Wv"].fill(0.)
            save(folder,name+"_off",cfg,weights)
            lost = stock.load(name+"_off")
            disconnected = [stock.generate(lost,tokens(s,r,"message"))[0] for s in rows]
            require(set(disconnected)=={g["nodes"][g["root"]][0]},"erasure")
            results[name] = dict(probes=probes,initial_output=disconnected[0],states=len(rows),
                                 changed=sum(x!=y for x,y in zip(correct,disconnected)))
    return results


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
