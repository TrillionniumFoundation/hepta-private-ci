"""Offline audit of paired_panels.py. From the experiment root run -m sequence.panel_check.

old/new are disjoint module sets scored from one checkpoint per model and seed.
joint pools the 34 modules. Lower bpb is better. ref_minus = reference - model.
Strict comparisons and ranks use exact archived decimals before rounding to CSV.
A checkpoint checksum is a log identifier. Its value cannot be recomputed without
the parameter bytes. Only --write replaces panel.csv. No CUDA runner is executed.
"""
import argparse
import ast
import base64
import csv
from fractions import Fraction as Q
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import tempfile
import zlib

from sequence.fresh_check import D, FILES, MANIFEST, MODULES, NEW, PRIOR, TASKS

START = {"transfer": 1301, "quote": 1501, "root": 1701}
PANELS = {"old": slice(0,17), "new": slice(17,34), "joint": slice(0,34)}
METRICS = ("file", "byte")


def windows(folder):
    """Independently replay the file order, cross-file deduplication and fresh-window ban."""
    def read(name):
        file = folder/(name+".py")
        if not file.is_file():
            file = folder/name/"__init__.py"
        return file.read_bytes().replace(b"\r\n", b"\n")
    earlier = b"".join(map(read, PRIOR))
    seen, records = set(), []
    for i, group in enumerate(FILES[:2]+MODULES+NEW):
        rows = []
        for name in group.split():
            raw = read(name)
            for k in range(0, len(raw)-128, 128):
                row = raw[k:k+129]
                if i >= 19:
                    assert row not in earlier, (name, k)
                if row not in seen:
                    seen.add(row)
                    rows.append(row)
        records.append([len(rows), sha256(b"".join(rows)).hexdigest()])
    return records


def manifest(stdlib):
    corpus = json.loads((D/"corpus.json").read_text())
    assert list(corpus["modules"]) == MODULES
    assert len(set(MODULES+NEW)) == 34 and not set(NEW).intersection(PRIOR)
    assert all(not e["old_test_repeated"] and e["scored"] == e["digest"][0]//24*24
               for e in corpus["modules"].values())
    old = corpus["128"][:2]+[e["digest"] for e in corpus["modules"].values()]
    new = json.loads((D/"fresh_transfer.jsonl").read_text().splitlines()[0])["data"]
    assert sha256(json.dumps([NEW,new], separators=(",",":")).encode()).hexdigest() == MANIFEST
    assert new[:2] == old[:2]
    data = old+new[2:]
    assert len(data) == len({h for _,h in data}) == 36
    assert all(type(n) is int and n >= 24 and re.fullmatch("[0-9a-f]{64}", h) for n,h in data)
    assert not {h for _,h in data[2:]}.intersection(h for _,h in corpus["128"])
    assert [sum(n//24*24 for n,_ in data[2:][p]) for p in PANELS.values()] == [5832,3672,9504]
    if stdlib is not None:
        assert windows(stdlib) == data
    return corpus["python"], data


def payload(task, args, data):
    """Regenerate only the launcher text and inspect the embedded table/source."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"runner.py"
        subprocess.run([sys.executable,"-B","-m","sequence.paired_panels",path,task],
                       cwd=D.parent, check=True)
        tree = ast.parse(path.read_text())
    call = tree.body[-1].value
    assert call.func.id == "run" and len(call.args) == 4
    assert ast.literal_eval(call.args[2]) == FILES[:2]+MODULES+NEW
    assert ast.literal_eval(call.args[3]) == args
    prior = [n for n in ast.walk(tree) if isinstance(n,ast.Assign)
             and getattr(n.targets[0],"id",None) == "old_files"]
    assert len(prior) == 1 and ast.literal_eval(prior[0].value) == PRIOR
    assert any(isinstance(n,ast.If) and ast.unparse(n.test) == "part >= 19"
               and any(isinstance(a,ast.Assert) and ast.unparse(a.test) == "row not in old_bytes"
                       for a in n.body) for n in ast.walk(tree))
    assert any(isinstance(n,ast.Assert) and ast.unparse(n.test) == f"records == {data!r}"
               for n in ast.walk(tree))
    blobs = [zlib.decompress(base64.b64decode(ast.literal_eval(a.args[0].args[0])))
             for a in call.args[:2]]
    code = blobs[1].decode()
    assert f"seed={START[task]}+rep*14" in code and "vector<U> data[36];" in code
    assert code.count("net.init(best);") == 1
    before, after = code.split("net.init(best);")
    assert "double dev=metric(net,data[1])" in before and "low=dev;beststep=step;" in before
    assert "metric(net,data[i])" not in before and "net.compute(true)" not in after
    assert "net.init(" not in after and r'\"best_fnv\":\"%016llx\"' in after
    assert after.index("best_fnv") < after.index("metric(net,data[i])")
    assert "for(int i=2;i<int(sizeof(data)/sizeof(data[0]));i++)" in after
    if task == "root":
        assert "i<36;i++)avg+=metric(net,data[i])/34" in after
        assert after.index("cudaMemcpyToSymbol(edit,&zero") < after.index(r'\"files\"')
    return tuple(sha256(b).hexdigest() for b in blobs)


def check(rows, job, task, data, modes, seeds, steps, sizes):
    assert job["device"] and job["steps"] == steps and job["width"] == 128
    assert job["parameters"] == 327936 and job["train_rows"] == data[0][0] == 12852
    assert job["dev_rows"] == data[1][0]//24*24 == 1200
    assert job["first_test_file_rows"] == data[2][0]//24*24 == 600
    grads = [r for r in rows if "checks" in r]
    assert sorted(g["mode"] for g in grads) == sorted(set(modes)-{"lif"})
    for g in grads:
        assert g["test"] == "gradient" and len(g["checks"]) == 11 and "seed" not in g
        for i, (a,b) in enumerate(g["checks"]):
            assert abs(a-b) <= Q(".000003")+Q(".015")*abs(a)
            assert (a == b == 0) == (g["mode"] == "attention" and i == 10)
    fits = [r for r in rows if "seed" in r]
    expected = {(m,s) for m in modes for s in seeds}
    runs = {(r["mode"],r["seed"]):r for r in fits}
    assert len(rows) == len(grads)+len(fits) and len(fits) == len(expected)
    assert runs.keys() == expected
    for r in fits:
        assert type(r["seed"]) is int and type(r["at"]) is int
        assert re.fullmatch("[0-9a-f]{16}", r["best_fnv"])
        curve, files = r["dev_bpb"], r["files"]
        assert len(curve) == 8 and len(files) == 34 and min(curve+files) > 0
        assert r["at"] in range(steps//8,steps+1,steps//8)
        assert curve[r["at"]//(steps//8)-1] == min(curve)
        assert abs(sum(files)/34-r["test_bpb"]) <= Q(".00000011")
        assert 0 < r["ms"] < 1000000 and r["bytes"] == sizes[r["mode"]] > 0
        assert r["first_ms"] == -1 or 0 < r["first_ms"] <= r["ms"]
        if min(curve) != Q("2.12"):
            assert (min(curve) < Q("2.12")) == (r["first_ms"] > 0)
        if task == "root":
            swaps = r["switches"]
            assert len(swaps) == 2 and all(len(s) == 2 and min(s)>0 for s in swaps)
            assert abs(swaps[0][0]-min(curve)) <= Q(".0000001")
            assert abs(swaps[0][1]-r["test_bpb"]) <= Q(".0000001")
    return {m:[runs[m,s] for s in seeds] for m in modes}


def load(task, modes, count, steps, version, data):
    table, source = payload(task, [steps,count,7,7+len(modes)], data)
    old, _, *records = [json.loads(s) for s in (D/(task+".jsonl")).read_text().splitlines()]
    new = json.loads((D/("fresh_"+task+".jsonl")).read_text().splitlines()[0])
    assert old["data"] == data[:19] and new["data"] == data[:2]+data[19:]
    assert old["table"] == new["table"] == table and old["python"] == new["python"] == version
    sizes = {r["mode"]:r["bytes"] for r in records if "seed" in r}
    meta, job, *rows = [json.loads(s,parse_float=Q)
                        for s in (D/("panel_"+task+".jsonl")).read_text().splitlines()]
    assert meta["table"] == table and meta["source"] == source and meta["python"] == version
    assert meta["test"] == MODULES+NEW and meta["data"] == data and meta["older_files"] == len(PRIOR)
    seeds = [START[task]+14*i for i in range(count)]
    return check(rows,job,task,data,modes,seeds,steps,sizes)


def mean(xs):
    xs = list(xs)
    return sum(xs,Q(0))/len(xs)


def fmt(x):
    return f"{float(x):.9f}"


def summarize(task, ref, runs, data):
    """Rank within a task only. Strict reversals exclude ties on either panel."""
    table = {m:dict(run=task,reference=ref,model=m,seeds=len(run),
                    median_ms=f'{float(median(r["ms"] for r in run)):.4f}')
             for m,run in runs.items()}
    values = {}
    for panel, span in PANELS.items():
        counts = [n//24*24 for n,_ in data[2:][span]]
        scores = {m:[r["files"][span] for r in group] for m,group in runs.items()}
        modules = {m:list(map(mean,zip(*s,strict=True))) for m,s in scores.items()}
        for m,row in table.items():
            row[panel+"_windows"] = sum(counts)
            row[panel+"_ref_file_wins"] = (sum(x<y for x,y in zip(modules[ref],modules[m],strict=True))
                                          if m!=ref else "")
        for metric in METRICS:
            w = counts if metric=="byte" else [1]*len(counts)
            def weighted(xs):
                return sum((a*b for a,b in zip(xs,w,strict=True)),Q(0))/sum(w)
            paired = {m:list(map(weighted,s)) for m,s in scores.items()}
            avg = {m:mean(s) for m,s in paired.items()}
            values[panel,metric] = avg
            for m,row in table.items():
                assert avg[m] == weighted(modules[m])
                row[f"{panel}_{metric}_bpb"] = fmt(avg[m])
                row[f"{panel}_ref_minus_{metric}"] = fmt(avg[ref]-avg[m])
                wins = sum(x<y for x,y in zip(paired[ref],paired[m],strict=True))
                row[f"{panel}_ref_{metric}_seed_wins"] = wins if ref!=m else ""
                row[f"{panel}_{metric}_rank"] = 1+sum(x<avg[m] for x in avg.values())
    for metric in METRICS:
        old,new,joint = (values[p,metric] for p in PANELS)
        for m,row in table.items():
            a,b = (5832,3672) if metric=="byte" else (1,1)
            assert joint[m] == (a*old[m]+b*new[m])/(a+b)
            row["new_minus_old_"+metric] = fmt(new[m]-old[m])
            row["new_minus_old_ref_gap_"+metric] = fmt((new[ref]-new[m])-(old[ref]-old[m]))
            flips = [k for k in runs if (old[k]-old[m])*(new[k]-new[m])<0]
            row[metric+"_ref_flip"] = int(ref in flips) if ref!=m else ""
            row[metric+"_flip_count"] = len(flips)
            row[metric+"_flip_models"] = "|".join(flips)
    return list(table.values())


def report(stdlib=None):
    version,data = manifest(stdlib)
    rows, ids = [], []
    for task,ref,modes,seeds,steps in TASKS:
        runs = load(task,modes,len(seeds),steps,version,data)
        ids.extend(r["best_fnv"] for group in runs.values() for r in group)
        rows.extend(summarize(task,ref,runs,data))
    assert len(rows)==16 and len(set(ids))==len(ids)==92
    out = io.StringIO()
    writer = csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Checks require enabled assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="write panel.csv after verification")
    parser.add_argument("--stdlib",type=Path,help="matching CPython Lib folder for raw-byte verification")
    args = parser.parse_args()
    text = report(args.stdlib)
    path = D/"panel.csv"
    if args.write:
        path.write_text(text)
    assert path.read_text()==text
    print("Verified 92 jointly evaluated checkpoints, 3,128 module scores and 165 directions (one inactive).")
    print("Rebuilt source windows." if args.stdlib else
          "Verified window manifests. Use --stdlib for a raw-byte audit.")
    rows = list(csv.DictReader(io.StringIO(text)))
    for task in START:
        group = [r for r in rows if r["run"]==task]
        for metric in METRICS:
            flips = sum(int(r[metric+"_flip_count"]) for r in group)
            ref_flips = sum(int(r[metric+"_ref_flip"] or 0) for r in group)
            assert flips%2 == 0
            print(task,metric,"strict order reversals",flips//2,"involving reference",ref_flips)
