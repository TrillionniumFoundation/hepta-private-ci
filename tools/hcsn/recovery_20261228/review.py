"""Independently account for warnings and sharp intervention bounds from archived digits."""
from argparse import ArgumentParser
import base64
import zlib
from collections import defaultdict
from datetime import datetime,timedelta
from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb,log,sqrt
from pathlib import Path
from statistics import mean
import numpy as np

ROOT = Path(__file__).resolve().parents[3]/"research/hcsn_recovery_20261228"
PIN = "9c1b08b4a428b461d8a0f7c2440c5dd274b3f3715e084074b525eecb8535ff75"
PANELS = dict(first="hcsn_online_cell_20261228",second="hcsn_frequency_transfer_20261228",
              reserve="hcsn_brier_guard_20261228/reserve")


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def read(path,digest=None):
    raw = path.read_bytes()
    if digest is not None:
        need(sha256(raw).hexdigest()==digest,str(path))
    return json.loads(raw)


def due(obj,lag):
    stamp = [datetime.fromisoformat(t) for t in obj["t"]]
    live = [-1]*(len(stamp)-8)
    cursor = 7
    for i in range(8,len(stamp)):
        while cursor<i and stamp[cursor]+timedelta(seconds=lag)<stamp[i]:
            cursor += 1
        live[i-8] = cursor-8
    return live


def select(a,b,y):
    # F32 outcomes and squares admit exact rational comparison.
    observed = set()
    advantage = F(0)
    flags = []
    for x,z,t in zip(a,b,y,strict=True):
        flags.append(advantage>0 and len(observed)==2)
        observed.add(int(t))
        advantage += (F(float(z))-int(t))**2-(F(float(x))-int(t))**2
    return np.asarray(flags)


def rebuild(obj,archive,sl):
    from ..online_cell_20261228.controller import basic
    from ..brier_guard_20261228.fair import bounds
    y = np.array(obj["y"])
    p = archive["experts"][sl]
    features = archive["features"][sl]
    weights = archive["weights"][sl]
    proposal = np.sum(weights*features,axis=1,dtype="<f4").clip(0,1)
    alt = basic(y[:-1])
    cube = np.column_stack([alt[k] for k in ("constant","markov","ema","rare","frequent","repeat")])[7:]
    _,lo,hi = bounds(cube,y[8:])
    g6 = p[:,3].clip(lo,hi).astype("<f4")
    compact = p[:,2].astype("<f4")
    first = select(proposal,compact,y[8:])
    second = select(g6,compact,y[8:])
    rows = np.zeros_like(weights)
    rows[:,2] = compact
    rows[first] = weights[first]
    need(np.array_equal(proposal,archive["events"][sl,0]),"stored forecasts")
    values = dict(projected=proposal,inside=p[:,1],frozen=p[:,0],external=p[:,3],
                  compact=compact,g6=g6,cheap_gate=np.where(second,g6,compact),
                  gated=np.where(first,proposal,compact),ema=p[:,4],repeat=cube[:,-1])
    return first,rows,{k:v.astype(float) for k,v in values.items()}


def close(a,b,msg):
    need(abs(float(a)-float(b))<1.e-11,msg)


def paired(values,report):
    n = len(values)
    avg = mean(values)
    close(avg,report["delta"],"mean")
    close((sum(values)-min(values))/(n-1),report["worst_omit"],"worst omission")
    need([sum(v<0 for v in values),values.count(0),sum(v>0 for v in values)]==
         [report[k] for k in ("wins","ties","losses")],"signs")
    ordered = sorted(values)
    total = 0
    for i in range(n//2):
        total += comb(n,i)
        if 40*total>2**n:
            break
    close(report["median95"][0],ordered[i-1],"lower median")
    close(report["median95"][1],ordered[-i],"upper median")
    width = sqrt(2*log(120)/n)
    close(report["mean95_radius"],width,"simultaneous radius")
    close(report["family_mean95"][0],max(-1.,float(avg)-width),"lower mean")
    close(report["family_mean95"][1],min(1.,float(avg)+width),"upper mean")
    rng = np.random.default_rng(61228511)
    sample = np.asarray(values,float)
    scores = []
    for _ in range(20):
        mat = rng.integers(0,n,size=(1000,n))
        scores.extend(sample[mat].mean(axis=1))
    scores.sort()
    for q,result in zip((.025,.975),report["bootstrap95"],strict=True):
        index = (len(scores)-1)*q
        low = int(index)
        close(result,scores[low]+(index-low)*(scores[low+1]-scores[low]),"bootstrap")
    expected = max(report["family_mean95"][1],report["worst_omit"],report["bootstrap95"][1])<0
    need(report["supported"]==expected,"inference label")


def detailed(data,streams,summary):
    # Primary units are fifths. The pause outcome is shared by paired methods.
    loss = defaultdict(lambda:defaultdict(list))
    aggregate = defaultdict(lambda:[0,0,0,0])
    pair = defaultdict(lambda:defaultdict(list))
    gap_count = defaultdict(int)
    live = [0,0,0]
    for trace,(_,obj,_,_) in zip(data,streams,strict=True):
        repo = obj["repo"]
        fail = [1-s for s in obj["y"][8:]]
        n = len(fail)
        expected = due(obj,600)
        need(expected==trace["source"] and trace["repo"]==repo and trace["workflow"]==obj["workflow"],
             "time or identity")
        live[0] += expected.count(-1)
        live[1] += sum(j==i for i,j in enumerate(expected))
        live[2] += trace["branch"].count("1")
        actions = trace["warnings"]
        for m,digits in actions.items():
            need(len(digits)==n and set(digits)<={"0","1"},"warning digits")
            a = list(map(int,digits))
            tp = sum(x*y for x,y in zip(a,fail,strict=True))
            fn = sum(fail)-tp
            count = [tp,sum(a),sum(a)-tp,fn]
            for j,c in enumerate(count):
                aggregate[m][j] += c
            loss[repo][m].append(F(sum(a)+5*fn,5*n))
            if m in summary["relative_pause"]:
                lower = upper = disagreement = 0
                for x,b,f in zip(actions["gated"],a,fail,strict=True):
                    z = int(x)-b
                    # Enumerate both possible pause outcomes even for tied actions.
                    options = [z*(5*f-5*u-1) for u in (0,1)]
                    lower += min(options)
                    upper += max(options)
                    disagreement += abs(z)
                pair[repo][m].append((F(lower,5*n),F(upper,5*n),F(disagreement,n)))
                gap_count[m] += disagreement
    names = sorted(loss)
    for m,counts in aggregate.items():
        need(counts==summary["methods"][m]["counts"],"class counts")
        close(mean(mean(loss[name][m]) for name in names),summary["methods"][m]["cost"],"macro loss")
        for name in names:
            close(mean(loss[name][m]),summary["repo_loss"][name][m],"repository loss")
    for m,bounds in summary["relative_pause"].items():
        for i,k in enumerate(("lower","upper","disagreement")):
            observed = mean(mean(record[i] for record in pair[name][m]) for name in names)
            close(observed,bounds[k],"counterfactual interval")
    for m,report in summary["contrasts"].items():
        paired([mean(loss[name]["gated"])-mean(loss[name][m]) for name in names],report)
    need([summary[k] for k in ("cold","fresh","routed")]==live,"time summaries")
    need(summary["stale"]==summary["events"]-live[0]-live[1],"stale summary")
    return dict(decisions=sum(len(s["source"]) for s in data)*len(aggregate),
                paired_disagreements=dict(gap_count),time_origins=sum(len(s["source"]) for s in data))


def replay_grid(parts,summary,subset=None):
    cost = F(str(summary["cost"]))
    lag = summary["lag"]
    totals = defaultdict(lambda:defaultdict(list))
    counts = 0
    for key,obj,first,probs in parts:
        if subset is not None and key!=subset:
            continue
        source = due(obj,lag)
        truth = obj["y"][8:]
        for k in summary["methods"]:
            if k in ("always","never"):
                alerts = [int(k=="always")]*len(source)
            else:
                alerts = [int(j>=0 and 1.-probs[k][j]>float(cost)) for j in source]
            missed = sum(not a and not b for a,b in zip(alerts,truth,strict=True))
            totals[k][obj["repo"]].append((cost*sum(alerts)+missed)/len(alerts))
            counts += len(alerts)
    for name,d in totals.items():
        close(mean(mean(row) for row in d.values()),summary["methods"][name]["cost"],"sensitivity "+name)
    return counts


def verify(source,data,bound,raw):
    cfg = read(ROOT/"freeze.json",PIN)
    summary = read(data/"summary.json")
    need(summary["protocol"]==PIN,"protocol")
    blob = read(data/"rows.json")
    packet = zlib.decompress(base64.b64decode(blob["zlib_base64"],validate=True))
    need(blob["dtype"]=="<f4" and blob["shape"]==[7955,3] and len(packet)==7955*3*4 and
         sha256(packet).hexdigest()==summary["weights"],"archived rows")
    trace = read(data/"decisions.json",summary["decisions"])
    sensitivity = read(data/"sensitivity.json",summary["sensitivity"])
    parts,blocks = [],[]
    for key,subdir in PANELS.items():
        archive = cfg["archives"][key]
        panel = read(source/subdir/"panel.json",archive["panel"])
        sheet = read(source/"hcsn_brier_guard_20261228"/key/"0.1B.json",archive["receipt"])
        start = 0
        if bound:
            path = bound/key/"0.1B.npz"
            need(sha256(path.read_bytes()).hexdigest()==archive["archive"]==sheet["artifact_sha256"],"npz pin")
            with np.load(path,allow_pickle=False) as fp:
                arrays = {name:fp[name] for name in ("experts","features","weights","events")}
        for obj in panel:
            stop = start+len(obj["y"])-8
            flags,scores = None,None
            if bound:
                flags,weights,scores = rebuild(obj,arrays,slice(start,stop))
                blocks.append(weights.tobytes())
                digits = trace[len(parts)]
                origin = due(obj,600)
                need(digits["branch"]=="".join("1" if j>=0 and flags[j] else "0" for j in origin),
                     "branch order")
                for name,p in scores.items():
                    expect = "".join("1" if j>=0 and 1.-p[j]>.2 else "0" for j in origin)
                    need(expect==digits["warnings"][name],"realized alerts "+name)
            parts.append((key,obj,flags,scores))
            start = stop
        need(start==sheet["score_count"],"coverage")
    checks = detailed(trace,parts,summary["primary"])
    checks["row_bytes"] = len(packet)
    checks["row_sha256"] = sha256(packet).hexdigest()
    if bound:
        data = b"".join(blocks)
        need(data==packet,"all rows")
        if raw is not None:
            need(data==raw.read_bytes(),"physical data")
        checks["recovered_coefficients"] = len(data)//4
        checks["sensitivity_decisions"] = sum(replay_grid(parts,v) for v in sensitivity["grid"])
        checks["by_panel_decisions"] = sum(replay_grid(parts,v,k) for k,v in sensitivity["panels"].items())
        checks["primary_replayed"] = replay_grid(parts,summary["primary"])
    return checks


if __name__=="__main__":
    parser = ArgumentParser()
    parser.add_argument("--source",type=Path,default=ROOT.parent)
    parser.add_argument("--data",type=Path,default=ROOT)
    parser.add_argument("--bound",type=Path)
    parser.add_argument("--raw",type=Path)
    opts = parser.parse_args()
    print(json.dumps(verify(**vars(opts)),sort_keys=True,indent=1))
