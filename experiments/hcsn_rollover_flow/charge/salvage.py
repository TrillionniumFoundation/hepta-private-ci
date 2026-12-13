"""Physically replay every uncertified row/edit pair from tied.py."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from charge.tied import TASKS, ROOT, iter_tied, bound, rounded, OVERHEAD, PREFIX
from charge.replay import packed
from implicit.cell import TABLE
from overwrite.replay import norm

FILE = ROOT/"salvage.json"
MODES = dict(original=(19, 1e-5, 1., 13), fine=(26, 1e-6, 15/16, 13),
             fast=(26, 1e-6, 15/16, 2), more_bits=(26, 1e-5, 1., 13),
             narrow=(19, 1e-6, 1., 13), both=(26, 1e-6, 1., 13))


def build(tmp, bits, seam):
    """Keep stream.cpp's actual cell, restart, packet and RNG. Update w per query."""
    source = (ROOT/"stream.cpp").read_text()
    load = "check(fread(w.data(),sizeof(Input),c,stdin)==size_t(c));"
    # m[19] is the alternate code field and is NOT a packet width.
    for old, new, n in [
        (load, "", 1),
        ("Input x;", "Input x;\n        check(fread(&alpha,8,1,stdin)==1 && alpha>0.);\n        "+load, 1),
        ("19*c", f"{bits}*c", 1),
        (",.025,19)", f",.025,{bits})", 3),
        ("k<19", f"k<{bits}", 2),
        ("19*j", f"{bits}*j", 2),
        ("/1.e-5,", f"/{seam!r},", 1)]:
        assert source.count(old)==n, old
        source=source.replace(old, new)
    cpp = Path(tmp)/f"stream{bits}_{int(seam*1e6)}.cpp"
    cpp.write_text(source)
    exe = cpp.with_suffix("")
    subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off","-I",ROOT,cpp,"-o",exe],check=True)
    return exe


def samples(data):
    groups={}
    for task in TASKS:
        for a in iter_tied(data, task):
            g = a["grid"]
            _, peak, _ = bound(g, a["xgrid"][1])
            assert (peak-float(OVERHEAD))*15/16+float(OVERHEAD)<float(PREFIX)-1e-9
            for i in a["unresolved"]:
                key = (task, a["seed"])
                rows = groups.setdefault(key, [])
                x, w, g = a["x"], a["w"], a["grid"]
                cut = bound(g, a["xgrid"][1])[0]
                assert a["gaps"][i]<=cut
                # A real preceding query at the very same edit, with its own full cycle.
                for j in ((i-1)%len(x), i):
                    score = x[j]@w
                    grid = a["xgrid"][0][j]@rounded(w.T)[0].T
                    gap = int(np.diff(np.sort(grid)[-2:])[0])
                    assert gap == a["gaps"][j]
                    meta = dict(task=task,seed=a["seed"],step=a["step"],row=int(j),
                                cut=cut,units=gap,ref=int(score.argmax()),
                                grid_ref=int(grid.argmax()),margin=float(np.diff(np.sort(score)[-2:])[0]))
                    rows.append((x[j],w,g["scale"],score,meta))
    return groups


def replay(exe, rows, mode):
    bits, seam, gain, ticks = MODES[mode]
    n, c = len(rows), rows[0][1].shape[1]
    scales = np.array([r[2]*gain for r in rows])
    buf = [TABLE.astype("<f8").tobytes(), np.array([n,c,ticks,32],"<i4").tobytes(),
           np.array([1.],"<f8").tobytes()]
    for (x,w,*_), a in zip(rows, scales, strict=True):
        buf.extend(arr.astype("<f8").tobytes() for arr in (a,w.T,x))
    z = subprocess.run([exe], input=b"".join(buf), check=True, stdout=subprocess.PIPE)
    raw = np.frombuffer(z.stdout,"<f8").reshape(n,c,21)
    assert np.isfinite(raw).all() and (raw[:,:,20]==ticks).all()
    base = np.stack([r[3] for r in rows])
    score = packed(raw[:,:,8],bits)[0]/(.45*scales[:,None])
    physical = raw[:,:,7]/(.45*scales[:,None])
    diff = score[:,:,None]-score[:,None,:]
    t = np.clip(.5+.5*diff/seam, 0., 1.)
    t[:,np.arange(c),np.arange(c)] = 1.
    pulse = -.5*(t*t*(3.-2.*t)).prod(2)
    np.testing.assert_array_equal(pulse,raw[:,:,9])
    q = np.max(abs(raw[:,:,13:15]),axis=2)
    active = q > .0145
    secure = abs(q-.0145)>.007
    t = np.arange(n)
    age = 103+(47*t)%152+34+t%5
    assert (raw[:,:,18]==age[:,None]).all()
    peak = lambda k:float(abs(raw[:,:,k]).max())
    stats = dict(rows=n,lanes=c,updates=int(c*(n*(32+1+1024+1+ticks+1+67)+age.sum())),
                 bytes=int(n*((c*bits+7)//8)),entrance=peak(0),offset_error=peak(1),
                 prefix_error=peak(3),raw_score_error=float(abs(base-physical).max()),
                 score_error=float(abs(base-score).max()),main_drive=peak(6),return_drive=peak(10),
                 erase_drive=peak(15),return_end=float(norm(raw[:,:,11],raw[:,:,12]).max()),
                 erase_end=float(norm(raw[:,:,16],raw[:,:,17]).max()),
                 min_read_distance=float(abs(q-.0145).min()),
                 context_transition=int(((pulse[::2]!=0)&(pulse[::2]!=-.5)).any(1).sum()),
                 context_changes=int((score[::2].argmax(1)!=base[::2].argmax(1)).sum()))
    out=[]
    for i in range(1,n,2):
        ref=int(base[i].argmax())
        gap=float(np.diff(np.sort(score[i])[-2:])[0])
        transition=bool(((pulse[i]!=0)&(pulse[i]!=-.5)).any())
        assert transition==(gap<seam)
        observed=np.flatnonzero(active[i]).tolist()
        out.append(dict(gap=gap,winners=np.flatnonzero(score[i]==score[i].max()).tolist(),
                        changed=int(score[i].argmax())!=ref,transition=transition,
                        pulse_min=float(pulse[i].min()),observed=observed,
                        read_failure=observed!=[ref],secure=bool(secure[i].all())))
    return out,stats


def run(data):
    results=[]
    banks=[]
    with tempfile.TemporaryDirectory() as tmp:
        exes = {key:build(tmp,*key) for key in sorted({v[:2] for v in MODES.values()})}
        for (task, seed), group in samples(data).items():
            print(task, seed, len(group)//2, flush=True)
            cases = [r[4] for r in group[1::2]]
            for mode, (bits,seam,*_) in MODES.items():
                outs, stats = replay(exes[bits,seam],group,mode)
                banks.append(dict(task=task,seed=seed,mode=mode,**stats))
                for case,out in zip(cases,outs,strict=True):
                    case[mode]=out
            results.extend(cases)
    return dict(cases=results,banks=banks,totals=summary(results))


def summary(rows):
    out={}
    for mode in MODES:
        z=[r[mode] for r in rows]
        out[mode]=dict(changed=sum(t["changed"] for t in z),
                       ties=sum(len(t["winners"])>1 for t in z),
                       transitions=sum(t["transition"] for t in z),
                       read_failures=sum(t["read_failure"] for t in z),
                       ambiguous=sum(len(t["observed"])!=1 for t in z),
                       insecure=sum(not t["secure"] for t in z),
                       min_gap=min(t["gap"] for t in z))
    return out


def check(data):
    rows, banks, totals = data["cases"], data["banks"], data["totals"]
    assert len(rows)==len({(r["task"],r["seed"],r["step"],r["row"]) for r in rows})==51
    assert len({(r["task"],r["row"]) for r in rows})==20
    assert [sum(r["task"]==task for r in rows) for task in TASKS]==[15,29,7]
    assert totals==summary(rows)
    for case in rows:
        ref = case["ref"]
        assert 0<case["units"]<=case["cut"] and ref==case["grid_ref"]
        assert case["fine"]==case["fast"] and case["narrow"]==case["original"]
        for mode, (_,seam,*_) in MODES.items():
            z = case[mode]
            assert z["changed"]==(z["winners"][0]!=ref)
            assert z["transition"]==(z["gap"]<seam)
            assert z["read_failure"]==(z["observed"]!=[ref])
            assert ref in z["winners"]
            if mode in ("original","narrow"):
                assert z["observed"]==z["winners"] and z["secure"]
                assert z["pulse_min"]==(-.25 if z["transition"] else -.5)
            else:
                assert not z["changed"] and not z["read_failure"]
                if mode!="more_bits":
                    assert z["secure"] and z["gap"]>6.7e-6 and z["pulse_min"]==-.5
    expected = {"changed":7,"ties":13,"transitions":13,"read_failures":13,
                "ambiguous":13,"insecure":0,"min_gap":0.}
    assert totals["original"]==expected
    assert totals["more_bits"]["transitions"]==3 and totals["more_bits"]["insecure"]==1
    assert len(banks)==len({(r["mode"],r["task"],r["seed"]) for r in banks})==30
    for rec in banks:
        n,c = rec["rows"],rec["lanes"]
        bits,_,_,ticks = MODES[rec["mode"]]
        assert n==2*sum((r["task"],r["seed"])==(rec["task"],rec["seed"]) for r in rows)
        assert rec["bytes"]==n*((c*bits+7)//8)
        assert rec["updates"]==c*sum(32+1+1024+1+ticks+68+103+47*i%152+34+i%5 for i in range(n))
        assert 0<rec["entrance"]<.00072 and rec["offset_error"]<2e-12
        assert rec["prefix_error"]<1.1e-8 and rec["raw_score_error"]<1.1e-9
        assert rec["score_error"]<(3.4e-5 if bits==19 else 3.e-7)
        assert max(rec[k] for k in ("main_drive","return_drive","erase_drive"))<.53
        assert max(rec["return_end"],rec["erase_end"])<.0003
        assert rec["context_transition"]==rec["context_changes"]==0
        if rec["mode"]!="more_bits":
            assert rec["min_read_distance"]>.014
    assert sum(r["updates"] for r in banks)==4915148


def compare(a,b):
    if isinstance(a, dict):
        assert a.keys()==b.keys()
        for k in a:
            compare(a[k],b[k])
    elif isinstance(a,list):
        for x,y in zip(a,b,strict=True):
            compare(x,y)
    elif isinstance(a,float):
        assert abs(a-b)<1.e-10
    else:
        assert a==b


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",nargs="?")
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    if args.write and not args.data:
        parser.error("--write requires the data root")
    if args.data:
        result=run(args.data)
        check(result)
        if args.write:
            FILE.write_text(json.dumps(result,indent=2)+"\n")
    saved=json.loads(FILE.read_text())
    check(saved)
    if args.data:
        compare(result,saved)
    print(json.dumps(saved["totals"],indent=2))
