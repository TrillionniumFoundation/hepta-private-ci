"""After-the-fact analysis only. The 720 development utterances have been scored before."""
from pathlib import Path
import json
import sys
import hashlib
import struct
import subprocess
import tempfile
from collections import Counter

HERE = Path(__file__).resolve().parent
DOC = HERE.parents[2]/"research/hcsn_spoken_graph_20261229"
PREVIOUS = "d2e54c3742670860831099e32033155a9ecdc7f9e05e43972671555bc4c3c4c2"
CACHED = "eb73bbc4581351a36cf7dde73b6c4482443c02773c992ae75a281e5a04aaaad1"
LABELS = ["original","0.1B","0.5B","1B"]
PIECES = ["raw","delta","ema","ema_pair","ema_edge","ema_cube","ema_rate",
          "carrier","slow_residual"] + LABELS + [k+"_pair" for k in LABELS]
FULL = ["raw","ema","ema_pair"]+LABELS[1:]


def need(test, detail):
    if not test:
        raise ValueError(detail)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(obj):
    return (json.dumps(obj, separators=(",",":"), sort_keys=True, allow_nan=False)+"\n").encode()


def save(path, obj):
    body = canonical(obj)
    with path.open("xb") as f:
        f.write(body)
    need(path.read_bytes()==body,"receipt")
    print(path.name,sha(body),len(body),flush=True)


def signals(folder):
    prior = (DOC/"fresh/AGGREGATE.json").read_bytes()
    need(sha(prior)==CACHED,"development data receipt")
    pins = json.loads(prior)["bindings"]
    body = []
    for label in ["front"]+LABELS:
        p = folder/"front.npy" if label=="front" else folder/label/"codes.npy"
        b = p.read_bytes()
        x = b[10+int.from_bytes(b[8:10],"little"):]
        need(b[:8]==b"\x93NUMPY\x01\x00" and sha(x)==pins[label],"issued cache "+label)
        body.append(x)
    return b"".join(body)


def hia(tmp):
    folder = HERE.parent/"spoken_drive_hia_20261229"
    file = folder/"drive.py"
    src = file.read_bytes()
    need(sha(src)=="27f1dd4587c056de0407f3e0548506bac04bbb541fcab01712a848aa2aa022f5",
         "drive wrapper")
    scope = {"__name__":"drive","__file__":str(file)}
    exec(compile(src,"drive.py","exec"),scope)
    return scope["Reader"](tmp)


def run(data):
    payload = signals(data)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        native = hia(tmp)
        cpp = HERE/"support.cpp"
        exe = tmp/"support"
        subprocess.run(["g++","-std=c++17","-O3","-ffp-contract=off","-Wall","-Wextra",
                        "-Werror",str(cpp),"-ldl","-o",str(exe)],check=True)
        result = subprocess.check_output([str(exe),str(tmp/"spoken_drive.so")],
                                         input=payload,cwd=tmp)
        files = {}
        for tag in PIECES:
            for k in range(3):
                field = tmp/(tag+"."+str(k)+".weights")
                b = field.read_bytes()
                need(len(b)==493440,"field extent")
                files[field.name] = sha(b)
        return dict(source=sha(cpp.read_bytes()),native=native.info,reader=sha(exe.read_bytes()),
                    weights=files,cache=CACHED,sha256=sha(result),records=result.decode().splitlines())


def diagnose(report):
    from collections import Counter
    names=["nearest","dtw","raw.joint","smooth.joint","smooth.inverse","smooth.fast",
           "0.1B.joint","0.5B.joint","1B.joint","0.1B.dual","0.1B.fast","0.1B.flat"]
    y=[i//6%10 for i in range(360)]
    z={name:[int(report["folds"][i//120]["predictions"][name][i]) for i in range(360)] for name in names}
    hit={k:[a==b for a,b in zip(v,y)] for k,v in z.items()}
    matrices={}
    for k,v in z.items():
        matrix=[[0]*10 for _ in range(10)]
        for a,b in zip(y,v):
            matrix[a][b]+=1
        error=Counter((a,b) for a,b in zip(y,v) if a!=b)
        matrices[k]=dict(correct=sum(hit[k]), matrix=matrix,
                         top=[[a,b,n] for (a,b),n in sorted(error.items(), key=lambda t:(-t[1],t[0]))[:6]])
    def compare(a,b):
        pairs=list(zip(hit[a],hit[b]))
        gains=[i for i,(x,u) in enumerate(pairs) if x and not u]
        losses=[i for i,(x,u) in enumerate(pairs) if u and not x]
        def bycell(ids):
            return [sum(i//60==s for i in ids) for s in range(6)]
        def byclass(ids):
            return [sum(y[i]==d for i in ids) for d in range(10)]
        return dict(disagree=sum(x!=u for x,u in zip(z[a],z[b])),
                    only_a=len(gains), only_b=len(losses),
                    any=sum(x or u for x,u in pairs), both=sum(x and u for x,u in pairs),
                    gain_by_speaker=bycell(gains), loss_by_speaker=bycell(losses),
                    gain_by_digit=byclass(gains), loss_by_digit=byclass(losses))
    pairs={}
    for a,b in [("0.1B.joint",name) for name in names if name!="0.1B.joint"]+[("dtw","raw.joint"),("dtw","smooth.joint")]:
        pairs[a+"/"+b]=compare(a,b)
    def oracle(keys):
        return sum(any(hit[k][i] for k in keys) for i in range(360))
    controls=["dtw","raw.joint","smooth.joint"]
    return dict(confusion=matrices,paired=pairs,control_oracle=oracle(controls),
                with_three_sizes=oracle(controls+["0.1B.joint","0.5B.joint","1B.joint"]),
                with_fast=oracle(controls+["0.1B.fast"]))



def diagnostics(prior, rec):
    need(rec["cache"]==CACHED and rec["source"]==sha((HERE/"support.cpp").read_bytes()),
         "kernel identity")
    need(sha(("\n".join(rec["records"])+"\n").encode())==rec["sha256"],"decision identity")
    pred, cuts, ties = {}, {}, {}
    y = [i//6%10 for i in range(360)]
    for line in rec["records"]:
        kind,fold,key,*args = line.split()
        k = int(fold)
        need(k in range(3),"split")
        if kind=="A":
            p,n = args
            need(len(p)==360 and p.isdigit(),"output shape")
            pred.setdefault(key,{})[k] = list(map(int,p))
            ties.setdefault(key,[]).append(int(n))
        else:
            need(kind=="I" and len(args)==722,"support test")
            a,b,*ids = args
            cuts.setdefault(key,{})[k]=(list(map(int,a)),list(map(int,b)),list(map(int,ids)))
    need(len(pred)==109 and len(cuts)==6 and len(rec["records"])==345,"complete panel")
    for k,info in enumerate(prior["folds"]):
        for tag in ("dtw","nearest","raw.joint","smooth.joint","0.1B.joint","0.5B.joint","1B.joint"):
            pred.setdefault("old."+tag,{})[k]=list(map(int,info["predictions"][tag]))

    def scores(p):
        cross = [p[i//120][i] for i in range(360)]
        good = [i==j for i,j in zip(cross,y)]
        by = [sum(good[s*60:(s+1)*60]) for s in range(6)]
        same = [sum(p[k][i]==y[i] for i in range(360) if i//120!=k) for k in range(3)]
        return dict(cross=sum(by), speakers=by, same=sum(same), within=same,
                    decisions=sha(bytes(cross)))

    def difference(key,base):
        one = pred[key]
        two = pred[base]
        wins,losses,diff = [],[],[]
        for i,t in enumerate(y):
            a,b = one[i//120][i],two[i//120][i]
            if a!=b:
                diff.append(i)
                if a==t:
                    wins.append(i)
                if b==t:
                    losses.append(i)
        counts = lambda ids:[sum(y[i]==c for i in ids) for c in range(10)]
        delta = [x-z for x,z in zip(scores(one)["speakers"],scores(two)["speakers"])]
        within = [x-z for x,z in zip(scores(one)["within"],scores(two)["within"])]
        gate = [min(delta[2*k:2*k+2])>=0 and sum(delta[2*k:2*k+2])>=3 and
                within[k]>=-2 and min(scores(one)["speakers"][2*k:2*k+2])>=30
                for k in range(3)]
        return dict(wins=len(wins), losses=len(losses), disagreement=len(diff),
                    gains=counts(wins), losses_by_digit=counts(losses), net=delta,
                    within=within, historical_threshold=gate)

    def influence(key,rows):
        # The two selected speaker slots are disjoint. Other single deletions
        # cannot lower any class energy while the calibration values are frozen.
        result = {}
        for style in ("cross","same"):
            tally = Counter()
            edits = {}
            total = 0
            for k,(first,second,ids) in rows.items():
                for i,t in enumerate(y):
                    if (i//120==k)!=(style=="cross"):
                        continue
                    a = pred[key][k][i]
                    for p,j in enumerate((first[i],second[i])):
                        slot = ids[2*i+p]
                        need(slot//120!=k and slot//6%10==a,"active support")
                        counter = edits.setdefault(slot, Counter())
                        counter["included"]+=1
                        if j!=a:
                            counter["flips"]+=1
                            counter["caused_errors"]+=a==t
                            counter["fixed_errors"]+=j==t
                        total+=1
            for counter in edits.values():
                tally.update(counter)
            result[style]=dict(tally,unaffected_noncandidates=119*total,sites=len(edits),
                               peak_flips=max(v["flips"] for v in edits.values()),
                               peak_caused_errors=max(v["caused_errors"] for v in edits.values()),
                               affected_sites=sum(v["flips"]>0 for v in edits.values()))
        return result

    compare = {}
    confusion = {}
    for name in LABELS[1:]:
        key = name+".main"
        bases = ["old.dtw","old."+name+".joint","raw.main","delta.main","ema.main",
                 "ema_pair.main","ema_rate.main","ema_edge.broad",
                 name+".shift",name+".plain",name+".diagonal",name+"_pair.main"]
        compare[key] = {b:difference(key,b) for b in bases}
        matrix = [[0]*10 for _ in range(10)]
        for i,t in enumerate(y):
            matrix[t][pred[key][i//120][i]]+=1
        confusion[key]=matrix
    def upper(keys):
        return sum(any(pred[key][i//120][i]==t for key in keys) for i,t in enumerate(y))
    baselines=["old.dtw","raw.main","delta.main","ema.main","ema_edge.broad","ema_pair.main"]
    return dict(cache=CACHED,driver=rec["native"],kernel=rec["source"],binary=rec["reader"],
                table_hashes=rec["weights"],seal=rec["sha256"],decisions=len(pred)*1080,
                hia_calls=len(ties)*1080, amended_by_drive=sum(sum(v) for v in ties.values()),
                ablations={name:scores(p) for name,p in pred.items()},
                active_rows={key:influence(key,rows) for key,rows in cuts.items()},
                paired=compare,confusion=confusion,
                control_union=upper(baselines), union_with_three_sizes=upper(
                    baselines+[s+".main" for s in LABELS[1:]]))


def main():
    if len(sys.argv)==4 and sys.argv[1]=="infer":
        save(Path(sys.argv[3]),run(Path(sys.argv[2])))
        return
    if len(sys.argv)==5 and sys.argv[1]=="score":
        original = Path(sys.argv[2]).read_bytes()
        need(sha(original)==PREVIOUS,"development predictions")
        prior = json.loads(original)
        receipt = json.loads(Path(sys.argv[3]).read_bytes())
        aggregate = diagnostics(prior,receipt)
        aggregate["prior"] = diagnose(prior)
        save(Path(sys.argv[4]),aggregate)
        return
    raise SystemExit("run.py infer digit720 private_decisions.json OR score graph_decisions.json private_decisions.json aggregate.json")


if __name__=="__main__":
    main()
