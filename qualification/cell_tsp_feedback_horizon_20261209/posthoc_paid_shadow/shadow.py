"""Keep the original paid e4 schedule and stream keys, force retention of incumbent q."""
import gzip
import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys
import time
import traceback

from metric import SparseGraph, describe
from task import advance, apply, draw, length, snapshot


def checked_route(encoded, table):
    route = list(bytes.fromhex(encoded))
    assert sorted(route) == list(range(len(table)))
    return length(table, route)


def restore(graph, record):
    state = graph.state()
    for index, value in enumerate(bytes.fromhex(record["cur"])):
        state[index] = value
    for index, value in enumerate(bytes.fromhex(record["best"])):
        state[96 + index] = value
    state[192], state[193], state[194] = record["current"], record["value"], record["stale"]
    assert describe(state, graph.n) == record
    assert checked_route(record["cur"], graph.tab) == state[192]
    assert checked_route(record["best"], graph.tab) == state[193]
    return state


def paid_shadow(row, salt, arm, first_changed, width):
    graph = SparseGraph(salt, row["i"])
    assert graph.edges == row["edges"] and graph.digest == row["graph_sha"] and graph.l0 == row["L0"]
    key = ["metric-protected", row["i"], "dispatch"]
    level = (256, 1024).index(width)
    d = row["diagnosis"]
    q = 13
    state = restore(graph, d["probes"][0][level][2])
    original = row["live"][arm]["events"]
    cand = d["probes"][1][level][2]
    assert original[0] == [1, q, apply(4, q, draw(*key, "offer", 1)), int(cand["value"] < state[193]), state[193], cand["value"]]
    events = [[1, state[193], cand["value"], "reused", 0]]
    count = [0]*6
    calls = 0
    for epoch in (1, 2, 3):
        if epoch > 1:
            proposed = apply(4, q, draw(*key, "offer", epoch))
            base, challenger = snapshot(state), snapshot(state)
            advance(graph, base, q, [*key, "paired", epoch], width, count)
            advance(graph, challenger, proposed, [*key, "paired", epoch], width, count)
            calls += 2
            get = challenger[193] < base[193]
            if epoch <= first_changed:
                assert original[epoch-1] == [epoch, q, proposed, int(get), base[193], challenger[193]]
            events.append([epoch,base[193],challenger[193],"paid",0])
            state = base
        advance(graph, state, q, [*key, "epoch", epoch], 4096 - 2*width, count)
        calls += 1
    out = describe(state,graph.n)
    assert checked_route(out["cur"],graph.tab)==out["current"]
    assert checked_route(out["best"],graph.tab)==out["value"] <= graph.l0
    assert calls == 7
    return dict(i=row["i"],width=width,calls=calls,counts=count,events=events,endpoint=out)


def main():
    d = Path(__file__).resolve().parent
    packet=(d/"metric-science.json.gz").read_bytes()
    assert hashlib.sha256(packet).hexdigest()=="93aacfa7c1ce2d17ed30d8695d098f21644fe9dd51143d38fb45e629725c5482"
    source=json.loads(gzip.decompress(packet))
    assert source["ok"] and len(source["rows"])==48
    start=time.monotonic();cpu=time.process_time()
    data=dict(ok=False,cases=[],measured=[],inherited=0,calls=0,counts=[0]*6)
    try:
        totals=[Fraction() for _ in range(4)]
        for row in source["rows"]:
            if row["family"]!="chorded":continue
            endpoints=[]
            for arm,width in ((3,256),(4,1024)):
                original=row["live"][arm]
                changed=[e[0] for e in original["events"] if e[3]]
                assert len(original["events"])==3 and original["cost"][0]==16384
                if changed:
                    assert (row["i"],width,changed) in ((2,256,[2]),(35,1024,[1]))
                    entry=paid_shadow(row,source["salt"],arm,changed[0],width)
                    expected=11776 if width==256 else 10240
                    assert entry["counts"][0]==expected
                    data["measured"].append(entry);data["calls"]+=entry["calls"]
                    data["counts"]=[x+y for x,y in zip(data["counts"],entry["counts"])]
                    shadow=entry["endpoint"]["value"]
                else:
                    assert all(e[1]==13 and e[3]==0 for e in original["events"])
                    shadow=original["L"];data["inherited"]+=1
                endpoints.append([original["L"],shadow])
            (n,n0),(w,w0)=endpoints
            values=[w-n,w-w0,w0-n0,n0-n]
            assert values[0]==sum(values[1:])
            totals=[t+Fraction(v,row["L0"]) for t,v in zip(totals,values)]
            data["cases"].append([row["i"],row["L0"],n,n0,w,w0,*values])
        assert len(data["cases"])==24 and data["inherited"]==46 and data["calls"]==14 and data["counts"][0]==22016
        assert totals[0]==sum(totals[1:])
        data["means"]=[dict(numerator=(v/24).numerator,denominator=(v/24).denominator,value=float(v/24)) for v in totals]
        data["ok"]=True
    except BaseException:
        data["failure"]=traceback.format_exc()
    data["cpu_s"]=time.process_time()-cpu;data["wall_s"]=time.monotonic()-start
    (d/"shadow-result.json").write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in data.items() if k not in ('measured','cases')},sort_keys=True),flush=True)
    return 0 if data["ok"] else 1


if __name__=="__main__":sys.exit(main())
