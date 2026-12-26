"""Live read-only simulator. The reference automaton is consulted after each terminal."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from flex_data import Environment, Judge, INF, observe, query, routes, split
from loop_compile import (HERE, KINDS, encode, executor, graphs, design, save, tokens, checked,
                          require)
from table_trial import panel_cases

NATIVE = "6320e6a18c550bc2e9353d0e600d6aa33977e3ccca5c3b8b1b9e543323e64342"
PACK = "d0961c4f32823ed15dec7c8f37f488ee8c3faa504ba37e2387460be16072738b"


def request(decide, env, case, cut):
    visible = [0]*6
    best, trace = INF, []
    for _ in range(7):
        action = decide(tuple(visible))
        require(type(action) is int and 0<=action<=6,"output")
        if action == 6:
            require(best<INF or all(visible),"invalid stop")
            return best, trace
        require(not visible[action],"repeated")
        value = observe(env,case,action)
        best = min(best,value)
        symbol = 1 if value==INF else 2+int(value>cut)
        visible[action] = symbol
        trace.append((action,symbol))
    raise ValueError("did not stop")


def verify_path(g, trace, digest):
    node = g["root"]
    for action,symbol in trace:
        row = g["nodes"][node]
        require(row[0]==action and 1<=symbol<=3,"path action")
        digest.update(bytes([node,0,node,symbol]))
        node = row[symbol]
    require(node==0,"terminal node")
    digest.update(bytes([node,0]))


def active(folder, stock, directory, kind, lock, held, prior, packet):
    g = graphs()["dedup"]
    require(save(directory,kind,*design(g,kind)) ==
            {k:v for k,v in lock[kind].items() if k != "order_tests"}, "locked network")
    net = stock.load(kind)
    def decide(visible):
        action, = stock.generate(net,tokens(visible,4,kind))
        return action
    counts = {k:defaultdict(Counter) for k in ("route","day","service")}
    out = {}
    for tag in ("old","shifted"):
        env,judge = Environment(folder),Judge(folder)
        seq = sha256()
        trials = panel_cases(held,tag=="shifted")
        right = total = 0
        for case in trials:
            best, trace = request(decide,env,case,200)
            verify_path(g,trace,seq)
            low = min((v for j in (0,2,4) for v in judge.solve(query(case,j)) if v is not None),
                      default=INF)
            ok = best==low
            right += ok
            total += len(trace)
            for name,key in [("route",tuple(sorted(case[:2]))),("day",case[2]),("service",case[3:])]:
                counts[name][key][len(trace)-10*ok] += 1
        env.unchanged()
        row = dict(cases=len(trials),correct=right,calls=total,observed_calls=list(env.calls),
                   path_sha256=seq.hexdigest())
        require(all(prior[tag][k]==v for k,v in row.items()) and sum(env.calls)==total,
                "reference trace")
        out[tag] = dict(row, network_calls=total+len(trials))
    hist = {k:[[d[key][x] for x in packet["ticks"]] for key in sorted(d)] for k,d in counts.items()}
    require(all(hist[k]==v["dedup_risk"] for k,v in packet["partitions"].items()), "terminal laws")
    return dict(traces=out, grouped_law=sha256(encode(hist)).hexdigest())


def run(path, folder):
    freeze = json.loads((HERE/"loop_exhaust.json").read_bytes())["dedup"]
    _, exposed = routes(folder)
    _, held = split(Environment(folder).airports,exposed)
    prior, packet = json.loads(checked(HERE/"pool_native.json",NATIVE)),json.loads(
        checked(HERE/"pool_packet.json",PACK))
    with TemporaryDirectory() as work:
        directory = Path(work)
        stock = executor(path,directory)
        return {kind:active(folder,stock,directory,kind,freeze,held,prior,packet) for kind in KINDS}


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
