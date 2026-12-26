"""Batched on-policy execution. Only completed operations supply the next observation."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import numpy as np

from flex_data import INF, Environment, Judge, split, routes, query, observe
from loop_active import NATIVE, verify_path
from loop_compile import checked, HERE
from planes_fixture import fixture
from planes_read import parse, check
from planes_validate import compile_model
from planes_hia import dispatch, pack, unpack
from table_trial import panel_cases


def packed_actions(native,array):
    return unpack(dispatch(native,pack(array)),len(array)).tolist()


def session(folder,held,shifted,native,nodes,prior,evaluate=packed_actions):
    cases = panel_cases(held,shifted)
    env, judge = Environment(folder),Judge(folder)
    features = np.zeros((len(cases),6),dtype=np.uint8)
    trace = [[] for _ in cases]
    minima = [INF]*len(cases)
    active = list(range(len(cases)))
    rounds = []
    sizes = Counter()
    for _ in range(7):
        if not active:
            break
        next_rows = []
        rounds.append(len(active))
        for start in range(0,len(active),64):
            ix = active[start:start+64]
            sizes[len(ix)] += 1
            actions = evaluate(native,features[ix])
            for i,a in zip(ix,actions,strict=True):
                if a==6:
                    check(minima[i]<INF or len(trace[i])==6,"no offer")
                    continue
                check(a<6 and features[i,a]==0,"duplicate")
                value = observe(env,cases[i],a)
                minima[i] = min(minima[i],value)
                symbol = 1 if value==INF else 2+int(value>200)
                features[i,a] = symbol
                trace[i].append((a,symbol))
                next_rows.append(i)
        active = next_rows
    check(not active,"unresolved")
    env.unchanged()
    g = dict(nodes=nodes,root=len(nodes)-1)
    digest = sha256()
    ok = 0
    for x,case,best in zip(trace,cases,minima,strict=True):
        verify_path(g,x,digest)
        exact = min((v for j in (0,2,4) for v in judge.solve(query(case,j)) if v is not None),
                    default=INF)
        ok += best==exact
    result = dict(cases=len(cases),observed_calls=list(env.calls),calls=sum(env.calls),
                  correct=ok,path_sha256=digest.hexdigest())
    check(all(prior[k]==v for k,v in result.items()), "earlier HIA paths")
    check(sum(rounds)==len(cases)+sum(env.calls)==sum(k*v for k,v in sizes.items()),"totals")
    return dict(result,rounds=rounds,batches=sum(sizes.values()),sizes=dict(sizes),
                padding=64*sum(sizes.values())-sum(rounds))


def run(folder,hia,compiler):
    prior = json.loads(checked(HERE/"pool_native.json",NATIVE))
    _, exposed = routes(folder)
    _, held = split(Environment(folder).airports,exposed)
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        fixture(directory)
        nodes = parse(directory/"original.json",directory/"original.npz")
        native,meta = compile_model(directory,"original",hia,compiler)
        check(meta["artifact"]==json.loads((HERE/"planes_validate.json").read_bytes())
              ["original"]["artifact"],"binary")
        return {name:session(folder,held,name=="shifted",native,nodes,prior[name])
                for name in ("old","shifted")}


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
