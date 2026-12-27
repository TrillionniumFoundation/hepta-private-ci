"""Score already committed masks and check the structural premise separately."""
import json
from math import factorial
from pathlib import Path
import sys
from .identify_fit import fit,inputs
from .identify import worlds,learn
from .wide_peer import need
from .wide_archive import samples,read,body


def check(a,fixture,lock):
    acts,report,order = fit(a,fixture)
    need(lock==report,"changed after freeze")
    xs,logs,queries = inputs(a,fixture)
    reordered,_ = learn(xs,logs,queries)
    yy = [v for _,v in samples(a["three_words.json"])]
    unshuffled,target = yy[:128],yy[128:]
    train = [unshuffled[i] for i in order]
    premises = [tuple(unshuffled[j:j+16]) in worlds(xs[j:j+16])[0] for j in range(0,128,16)]
    need(all(premises),"latent term missing")
    weight = [24//factorial(x.bit_count()) for x in target]
    need(sum(weight)==2880,"balance")
    masks = {}
    for name,(labels,online,held) in acts.items():
        raw,x,h = reordered[name]
        need((labels,online,held)==([raw[i] for i in order],bytes(x[i] for i in order),h),"order")
        need(all(not v or v==t for v,t in zip(labels,train,strict=True)),"false inference")
        hit = [p==t for p,t in zip(held,target,strict=True)]
        if name.startswith("raw"):
            previous = bytes(int(v,16) for v in a["three_outputs.json"][name[-1]]["ridge"])
            need(previous==held,"original control")
        compare = {}
        for other in ("raw7","pass"+name[-1],"both2","both6"):
            ctrl = acts[other][2]
            old = [p==t for p,t in zip(ctrl,target,strict=True)]
            compare[other] = [sum(u and not v for u,v in zip(hit,old)),
                              sum(v and not u for u,v in zip(hit,old)),sum(u!=v for u,v in zip(held,ctrl))]
        masks[name] = dict(labels=sum(map(bool,labels)),wrong=0,
                           online=sum(v==u for v,u in zip(train,online)),exact=sum(hit),
                           balanced=sum(w*b for w,b in zip(weight,hit)),calls=sum(v.bit_count() for v in held),
                           groups=[sum(hit[j:j+64]) for j in range(0,512,64)],compare=compare,
                           sizes=[sum(ok and v.bit_count()==k for ok,v in zip(hit,target)) for k in range(1,5)])
    removals = 0
    for m in range(8):
        for j in range(3):
            if (m>>j)&1:
                prior = acts["both"+str(m)][0]
                after = acts["both"+str(m^(1<<j))][0]
                need(all(not b or a==b for a,b in zip(prior,after)),"nonmonotone facts")
                removals += 1
    return dict(valid_batches=premises,results=masks,removals=removals,shuffle_equal=True)


if __name__=="__main__":
    a = read(*sys.argv[1:3])
    fixture = json.loads(Path(sys.argv[3]).read_bytes())
    lock = json.loads(Path(__file__).with_name("identify_lock.json").read_bytes())
    print(json.dumps(check(a,fixture,lock),indent=2,sort_keys=True))
