"""Rebuild the frozen arms. No policy selection is done on the evaluation panel."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

import numpy as np

from flex_data import INF, VISITED
from mixture_bound import bound, merge
from native_graph import compile_head, generate, qualify, drive, TemporaryDirectory
from pool_dp import TICKS, law, record
from pool_fit import fit
from stop_trial import batch
from table_dp import execute, fold
from table_trial import panel_cases, summary
from teachers import HERE, require


def frozen(folder):
    bank, held, check = fit(folder)
    raw = (HERE/"pool_lock.json").read_bytes()
    require(check == json.loads(raw), "model freeze")
    return bank, held, sha256(raw).hexdigest()


def native(folder, checkout, compiler):
    bank, held, digest = frozen(folder)
    m = bank["dedup_risk"]
    entries, root, _ = fold(m)
    report = dict(freeze=digest)
    with TemporaryDirectory() as rootdir:
        kernel, build = compile_head(checkout,compiler,Path(rootdir),1,
                                     generator=lambda _: generate(entries))
        report.update(build=build, qualification=qualify(kernel,entries,root))
        for panel in ("old","shifted"):
            cases = panel_cases(held, panel == "shifted")
            result, path = drive(folder,cases,m,kernel,root)
            report[panel] = dict(result,path_sha256=sha256(bytes(x for t in path for x in t)).hexdigest())
    return report


def panel(folder, bank, held, tag):
    cases = panel_cases(held, tag == "shifted")
    _, table, audit = batch(folder, cases)
    out = {k: execute(m,table) for k,m in bank.items()}
    quotes = table[:,1::2].min(axis=1)
    known = quotes < INF
    correct = ~known | (quotes == table.min(axis=1))
    q = np.where(known,3,6)
    out["step"] = (10*correct-q,correct,q,np.where(known,42,63))
    out["all"] = (np.full(len(q),4), np.ones(len(q),bool), np.full(len(q),6), np.full(len(q),63))
    prior = json.loads((HERE/"table_score.json").read_bytes())[tag]["metrics"]
    for name, (net,ok,count,mask) in out.items():
        require(np.array_equal(count,VISITED[mask].sum(axis=1)) and
                np.array_equal(net,10*ok-count), "terminal records")
        if name in ["step","all"] or name.endswith("_mean"):
            key = name.removesuffix("_mean")
            require(summary(out[name]) == prior[key], "prior scores")
    return cases, out, audit


def summarize(data):
    net, ok, count, _ = data
    bins = record(net)
    row = law(bins)
    n = len(net)
    r = Q(int(net.sum()),10*n)
    require(row.n == n and row.calls == n+int(count.sum()), "accounting")
    return dict(summary(data), n=n, J=str(row.j()), histogram=bins, R=str(r),
                tail_loss=str(4*(r-Q(row.calls,100*n)-row.j())))


def replay(folder):
    bank, held, digest = frozen(folder)
    cases, values, panels = [], [], {}
    for tag in ["old","shifted"]:
        partial, rows, audit = panel(folder,bank,held,tag)
        panels[tag] = dict(audit=audit, scores={k:summarize(v) for k,v in rows.items()})
        cases.extend(partial)
        values.append(rows)
    out = {k:tuple(np.concatenate(parts) for parts in zip(values[0][k],values[1][k]))
           for k in sorted(values[0])}
    require(len(cases) == len(set(cases)) == 5280, "full requests")
    report = dict(freeze=digest, panels=panels, scores={k:summarize(v) for k,v in out.items()},
                  differences={})
    for k, rec in out.items():
        changes = []
        for row, reference in zip(rec, out["dedup_risk"]):
            changes.append(int((row != reference).sum()))
        report["differences"][k] = changes
    packet = dict(freeze=digest, ticks=list(TICKS), partitions={})
    for name, keys, groups in (
            ("route", [tuple(sorted(c[:2])) for c in cases], 88),
            ("service", [c[3:] for c in cases], 6), ("day", [c[2] for c in cases], 5)):
        buckets = {}
        for i,label in enumerate(keys):
            buckets.setdefault(label,[]).append(i)
        require(len(buckets) == groups and all(len(v)*groups == len(cases) for v in buckets.values()),
                "partition")
        packet["partitions"][name] = {k:[record(data[0][buckets[label]]) for label in sorted(buckets)]
                                       for k,data in out.items()}
    return packet, report


def contrasts(packet):
    result = {}
    for name, part in packet["partitions"].items():
        d = {k:list(map(law,rows)) for k,rows in part.items()}
        require(all(merge(v).n == 5280 for v in d.values()),"coverage")
        result[name] = {u+">"+v:bound(d[u],d[v]) for u,v in permutations(sorted(d),2)}
    return result


def write(path,data,pretty=True):
    with Path(path).open("x") as f:
        if pretty:
            json.dump(data,f,sort_keys=True,indent=2)
        else:
            json.dump(data,f,sort_keys=True,separators=(",",":"))
        f.write("\n")


if __name__ == "__main__":
    mode, *args = sys.argv[1:]
    if mode == "graphs":
        bank, held, digest = frozen(Path(args[0]))
        graphs = {}
        for name, model in bank.items():
            nodes, root, states = fold(model)
            graphs[name] = dict(nodes=nodes,root=root,cut=model.cut)
        write(args[1],dict(freeze=digest,graphs=graphs),False)
    elif mode == "native":
        write(args[-1],native(*map(Path,args[:-1])))
    elif mode == "score":
        source, packet_file, score_file, delta_file = map(Path,args)
        packet, report = replay(source)
        write(packet_file,packet,False)
        write(score_file,report)
        write(delta_file,contrasts(packet),False)
    else:
        raise ValueError(mode)
