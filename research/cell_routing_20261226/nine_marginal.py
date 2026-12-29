"""Read only the archived PMFs. All arithmetic up to printed intervals is rational."""
from collections import Counter,defaultdict
from fractions import Fraction as Q
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
import tarfile

ARCHIVE = "0e7ec9ecdf9e0b04d0af0ba4f645ee611efa6fd27caa8852f88e2350233413af"
DIR = "nine_readout_work/v1/fresh_holdout_v1/"
MANIFEST = "d036c2cca203ea649ba1d53d9b250e52672de185c74ff3fe6410f8e57568092c"
FREEZE = "d6d7fe80f9915e1a92585fb97b32cca038ddd4f5b99feea06719596d74747547"
PINS = {
    "EMPIRICAL_POOLED_ENCLOSURES.json": {
        "bytes": 323692,
        "sha256": "8914ab1333fbbe7570e378e54b48e8980ad8b608a8916189ffc8ec06bac84364"
    },
    "MOMENTS.private.json": {
        "bytes": 5826346,
        "sha256": "cfcde3b140ef11c62ef62055d46e7a5757bd5e9de1158c879b82d4d6580fbf2f"
    },
    "PAIRED_STATISTICS.json": {
        "bytes": 128742,
        "sha256": "3db41c81437f315226a2c7692ca66ce13d50fbff3f0852d24debc95fefcc800e"
    },
    "RESULT.private.json": {
        "bytes": 9286,
        "sha256": "740cf27f1e4f8f47134e7238fa2a65cfb7eaf8c4900b7323f488ebd1d3f9eed6"
    },
    "STATISTICAL_BINDING.json": {
        "bytes": 10688,
        "sha256": "baa6f15f21df71fefc22ca28edd82b50adb28196251e009acf757a211a3bd606"
    }
}
ARMS = ("e6","ball_adam","ball_direct","full_mlp_adam","q46","naive_q46_b17",
        "analytic_terminal","b17","joint_b17_q")
PAIRS = tuple((a,b) for i,a in enumerate(ARMS) for b in ARMS[:i])
SPLITS = ("iid","ood")
LAWS = ("learned","independent")
K = 1 << 96
FIELDS = ("mean","tail","calls","J")


def check(ok,what):
    if not ok:
        raise ValueError(what)


def pin(b):
    return dict(bytes=len(b),sha256=sha256(b).hexdigest())


def read(path):
    check(pin(path.read_bytes())["sha256"]==ARCHIVE,"archive pin")
    held = {}
    inventory = {}
    with tarfile.open(path,"r|xz") as tar:
        for item in tar:
            if not item.name.startswith(DIR) or item.isdir():
                continue
            name = item.name[len(DIR):]
            check(item.isfile() and name not in inventory,"file kind or collision")
            raw = tar.extractfile(item).read()
            inventory[name] = pin(raw)
            if name.startswith("worlds/") or name in (
                    "OUTPUT_MANIFEST.private.json","FROZEN_BINDING.private.json"):
                held[name] = raw
    name = "OUTPUT_MANIFEST.private.json"
    check(inventory.pop(name)["sha256"]==MANIFEST,"manifest pin")
    m = json.loads(held.pop(name))
    check(inventory==m["files"] and len(inventory)==4114,"archive membership")
    check(all(inventory[n]==h for n,h in PINS.items()),"repository bindings")
    name = "FROZEN_BINDING.private.json"
    check(inventory[name]["sha256"]==FREEZE,"freeze pin")
    f = json.loads(held.pop(name))
    check(len(held)==1024,"world count")
    for key in SPLITS:
        for j in range(512):
            w = json.loads(gzip.decompress(held[f"worlds/{key}/{j:04}.jsonl.gz"]))
            check(w["schema"]=="hepta.wsp.nine-readout-world-pmfs.v1"
                  and w["split"]==key and w["index"]==j==w["pair_id"],"pair")
            check(w["models"]==f["model_pins"] and w["policies"]==f["policy_pins"],"policy")
            check(set(w["laws"])==set(LAWS),"environments")
            for law,arms in w["laws"].items():
                check(set(arms)==set(ARMS),"arms")
                for arm in ARMS:
                    yield key,j,law,arm,verify(arms[arm])


def verify(r):
    # Reconstruct both moments and the return marginal from the joint law.
    marginal = defaultdict(Q)
    nr = Q(0)
    pairs = set()
    for gain,n,p in r["joint"]:
        a,t = Q(gain),Q(p)
        check(type(n) is int and 1<=n<=7 and 0<t<=1 and (a,n) not in pairs,"joint support")
        pairs.add((a,n))
        marginal[a] += t
        nr += t*n
    mean = sum(k*x for k,x in marginal.items())
    check(sum(marginal.values())==1,"normalization")
    check(mean==Q(r["mean"]) and nr==Q(r["calls"]),"moments")
    check(sorted(marginal.items())==sorted((Q(k),Q(v)) for k,v in r["payoff"]),"payoff")
    return mean,nr,tuple(sorted(marginal.items()))


def floor(x):
    return x.numerator//x.denominator


def bounds(numbers):
    lo = hi = 0
    for x in numbers:
        lo += floor(x*K)
        hi -= floor(-x*K)
    return Q(lo,K*len(numbers)),Q(hi,K*len(numbers))


def tail(rows):
    # Each floor leaves nonnegative unassigned probability. The unknown
    # residual belongs to this support and can only shift the tail between
    # the two extremal completions. Use 20x mass units so the cutoff is exact.
    atoms = Counter()
    for _,_,r in rows:
        for u,p in r:
            atoms[-u] += floor(p*K)
    ordered = sorted(atoms,reverse=True)
    total = len(rows)*K
    residual = total-sum(atoms.values())
    check(0<=residual<=sum(len(r) for _,_,r in rows),"mass enclosure")

    def extreme(destination):
        left = total
        area = Q(0)
        for loss in ordered:
            mass = atoms[loss]+(residual if loss==destination else 0)
            take = min(20*mass,left)
            area += take*loss
            left -= take
            if not left:
                return area/total
        raise ValueError("tail support")
    return extreme(ordered[-1]),extreme(ordered[0])


def subtract(a,b):
    return a[0]-b[1],a[1]-b[0]


def describe(rows):
    return bounds([r[0] for r in rows]),tail(rows),bounds([r[1] for r in rows])


def gains(a,b,x,y):
    change = [subtract(a[0],b[0]),subtract(b[1],a[1]),subtract(b[2],a[2])]
    if all(u[2]==v[2] for u,v in zip(x,y,strict=True)):
        change[1] = Q(0),Q(0)
    counts = []
    for k,idx in ((0,0),(1,2)):
        delta = [u[k]-v[k] if k==0 else v[k]-u[k] for u,v in zip(x,y,strict=True)]
        counts.append([sum(d<0 for d in delta),delta.count(0),sum(d>0 for d in delta)])
        if counts[-1][1]==len(delta):
            change[idx] = Q(0),Q(0)
    change.append(tuple(change[0][i]+change[1][i]/4+change[2][i]/100 for i in (0,1)))
    return change,counts


def present(pair):
    a,b = pair
    check(a<=b,"interval order")
    return [floor(a*10**18),-floor(-b*10**18)]


def flags(values):
    good = []
    unknown = []
    for k,strict in enumerate((False,True,True)):
        subset = (values[:3],values[-1:],values[:3])[k]
        good.append(all((a>0 if strict else a>=0) for a,b in subset))
        unknown.append(not good[-1] and not any((b<=0 if strict else b<0) for a,b in subset))
    return good,unknown


def evaluate(path):
    bank = defaultdict(list)
    for s,j,law,arm,item in read(path):
        records = bank[s,law,arm]
        check(j==len(records),"duplicate or missing record")
        records.append(item)
    check(len(bank)==36 and all(len(t)==512 for t in bank.values()),"evaluation size")
    counts = []
    by_pair = defaultdict(list)
    whole = []
    for key in (*SPLITS,"pooled"):
        for law in LAWS:
            series = {x:bank[key,law,x] if key!="pooled" else
                      bank["iid",law,x]+bank["ood",law,x] for x in ARMS}
            stats = {x:describe(v) for x,v in series.items()}
            trials = []
            for a,b in PAIRS:
                gain,directions = gains(stats[a],stats[b],series[a],series[b])
                good,unknown = flags(gain)
                passed = good+[good[0] and good[1]]
                unknown.append(not passed[3] and (unknown[0] or good[0]) and (unknown[1] or good[1]))
                rec = dict(pair=[a,b],gains=list(map(present,gain)),worlds=directions,
                           positive=list(map(int,passed)),unresolved=list(map(int,unknown)))
                trials.append(rec)
                by_pair[a,b].append(rec)
            whole.extend(trials)
            counts.append(dict(cohort=key,law=law,
                positive=[sum(r["positive"][i] for r in trials) for i in range(4)],
                unresolved=[sum(r["unresolved"][i] for r in trials) for i in range(4)],
                estimates={arm:list(map(present,vals)) for arm,vals in stats.items()},trials=trials))
            print(key,law,counts[-1]["positive"],counts[-1]["unresolved"],flush=True)
    check(len(whole)==216 and all(len(v)==6 for v in by_pair.values()),"family")
    joint = []
    for (a,b),rows in by_pair.items():
        common = [sum(r["positive"][i] for r in rows) for i in range(4)]
        extrema = [[min(r["gains"][i][0] for r in rows),max(r["gains"][i][1] for r in rows)]
                   for i in range(4)]
        joint.append(dict(pair=[a,b],counts=common,range_over_six=extrema))
    total = [sum(r["positive"][i] for r in whole) for i in range(4)]
    all_six = [sum(row["counts"][i]==6 for row in joint) for i in range(4)]
    print(total,all_six,flush=True)
    return dict(schema="hepta.nine.pmfs.offline.v1",archive=ARCHIVE,manifest=MANIFEST,
        numerator_scale=10**18,rounded_mass_bits=96,pairs=512,conditional_distributions=18432,
        new_worlds=0,active=False,qualification=False,metrics=FIELDS,
        directions_order=["negative","zero","positive"],directions_for=["mean","calls"],
        groups=["nondegenerate","strict_J","three_strict","nondegenerate_strict_J"],
        panels=counts,joint=joint,total=total,all_six=all_six)


if __name__=="__main__":
    with Path(sys.argv[2]).open("x") as f:
        json.dump(evaluate(Path(sys.argv[1])),f,sort_keys=True,separators=(",",":"))
        f.write("\n")
