"""Separate reference path from calendar bytes and numeric records to every decision."""
from collections import Counter,defaultdict
from datetime import datetime,timedelta
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from struct import iter_unpack,unpack_from
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
MAIN = "extra_relative"
METHODS = ("raw","rf_raw","relative","weekly_weight","extra_raw","extra_direct",
           "extra_relative","rf_extra","extra_weight","extra_no_memory")


def require(ok,why):
    if not ok:
        raise ValueError(why)


def read_json(k):
    return json.loads((HERE/k).read_bytes())


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def raw_table(folder,phase,start,n):
    path = folder/phase
    require(fingerprint(path)==read_json("weekly_calendar.json")["raw_hashes"][phase],"clock source")
    rows = path.read_text(encoding="ascii").splitlines()
    require(len(rows)==n,"schedule")
    by_col = {i:[] for i in range(1,371)}
    for j,line in enumerate(rows):
        stamp,*data = line.split(";")
        t = start+timedelta(hours=6*j)
        require(stamp=='"'+str(t)+'"' and len(data)==370,"clock parse")
        for i,x in enumerate(data,1):
            value = Fraction(x.replace(",","."))
            require(value>=0,"load")
            by_col[i].append(int(value*1000+Fraction(1,2)))
    return by_col


def prices(a):
    result = {}
    for col,seq in a.items():
        x = seq[:112]
        d = [abs(x[i]-seq[i+28]) for i in range(112)]
        p = max(1,sum(x)//1120)
        # Direct prefix cost, including empty, preferring the largest optimal cut.
        candidates = {-1,*x}
        cost,neg = min((sum(d[j] if x[j]<=h else p for j in range(112)),-h)
                       for h in candidates)
        result[col] = (p,-neg)
    return result


def construct(x,history,p):
    past = history if history is not None else x
    z = np.asarray(x,dtype=np.float64).reshape(7,4)/p
    b = np.asarray(past,dtype=np.float64).reshape(7,4)/p
    delta = np.abs(z-b)
    center = np.median(z,axis=0)
    deviation = np.std(z,axis=0)
    local = {w:z[[day for day in range(7) if (((day+3)%7)<5)==w]] for w in (True,False)}
    rows = []
    order = sorted(range(28),key=lambda j:(x[j],j))
    for i in range(28):
        day,slot = divmod(i,4)
        week = (3+day)%7
        value = z[day,slot]
        old = b[day,slot]
        day_mean = np.mean(z[day])
        c = center[slot]
        ref = local[week<5]
        med = np.median(ref,axis=0)[slot]
        rows.append([value,slot,week,week>=5,value==0,order.index(i),day_mean,c,
                     deviation[slot],abs(value-c),abs(value-day_mean),z.flat[(i-1)%28],
                     z.flat[(i+1)%28],z.mean(),z.std(),np.count_nonzero(z==0),old,
                     abs(old-value),delta.mean(),abs(old-c),history is not None,
                     med,np.std(ref,axis=0)[slot],abs(value-med),value-med,
                     (1+value)/(1+med),np.max(z[day])-np.min(z[day]),*z[day],
                     delta.mean(axis=0)[slot],delta[day].mean(),b.mean(),abs(old-med)])
    return np.asarray(rows,dtype="<f4")


def scores(name,data,folder,g,descriptor):
    # Decode through struct, then step the 48 trees together with absolute indices.
    image = folder/f"{g}-{name}.nodes"
    raw = image.read_bytes()
    require(len(raw)==descriptor["bytes"] and fingerprint(image)==descriptor["sha256"],"params")
    widths = unpack_from("<48I",raw)
    origins = np.cumsum((0,*widths[:-1]))
    cells = np.array(list(iter_unpack("<iiidd",raw[192:])))
    require(sum(widths)==len(cells),"nodes")
    ids = np.repeat(origins,widths)
    left = cells[:,0].astype(int)
    right = cells[:,1].astype(int)
    col = cells[:,2].astype(int)
    v = data if "extra" in name else data[:,:21]
    if name=="extra_no_memory":
        v = np.delete(v,[16,17,18,19,20,31,32,33,34],axis=1)
    require(v.shape[1]==descriptor["width"],"feature count")
    pointers = np.repeat(origins[:,None],len(v),axis=1)
    for _ in range(max(widths)):
        tree,row = np.nonzero(left[pointers]>=0)
        if not len(row):
            break
        at = pointers[tree,row]
        higher = v[row,col[at]].astype(float)>cells[at,3]
        pointers[tree,row] = ids[at]+np.where(higher,right[at],left[at])
    require(np.all(left[pointers]==-1),"unterminated tree")
    estimate = np.sum(cells[pointers,4],axis=0)/48
    if name in ("relative","extra_relative"):
        estimate *= (data[:,0]+np.float32(1))
    if name!="extra_direct":
        estimate /= (1+estimate)
    return [int(round(float(x)*1000000)) for x in estimate]


def base_bits(x,h):
    return [int(v>h) for v in x]


def choose(s,b):
    winners = sorted(range(28),key=lambda i:(-s[i],-b[i],i))[:sum(b)]
    return [int(i in winners) for i in range(28)]


def cost(x,y,p,b):
    d = [abs(a-t) for a,t in zip(x,y,strict=True)]
    h = sum(int(v>p)==k for v,k in zip(d,b,strict=True))
    saved = sum((v-p)*k for v,k in zip(d,b,strict=True))
    return 1000000*(sum(d)-saved)//(28*p+sum(d)),h


def verdict(total,group):
    anchor = total["parent"]
    best = min((total[k]["loss"],-total[k]["hits"],k) for k in METHODS if k!=MAIN)
    primary = total[MAIN]
    wins = sum(t[MAIN]["loss"]<t["parent"]["loss"] for t in group)
    require(all(x["reads"]==anchor["reads"] for x in total.values()),"total budget")
    passed = (primary["loss"]<anchor["loss"] and primary["hits"]>=anchor["hits"] and wins>=8)
    beats = primary["loss"]<best[0] and primary["hits"]>=-best[1]
    return dict(primary=MAIN,versus_parent=passed,lower_groups=wins,versus_all=passed and beats,
                strongest_tree=best[2],loss_gap=primary["loss"]-best[0],
                hit_difference=primary["hits"]+best[1])


def review(folder,root,work):
    a = raw_table(folder,"A",datetime(2014,9,18,2,15),140)
    c = raw_table(folder,"C",datetime(2014,11,20,2,15),168)
    terms = prices(a)
    training = read_json("weekly_train.json")
    require(fingerprint(HERE/"weekly_train.json")=="acdefb7077bc31a672c41377ce1aa1dc0084082099f10a8c6e6888d30d7febc0","training")
    require(all(fingerprint(HERE/f)==d for f,d in training["frozen"].items()),"source")
    arms = ("parent",*METHODS)
    by_group = [defaultdict(Counter) for _ in range(10)]
    by_week = [defaultdict(Counter) for _ in range(5)]
    totals = defaultdict(Counter)
    replies = {}
    forward = work/"forward"
    cold = work/"cold"
    for key in (*arms,"actions"):
        require((forward/key).read_bytes()==(cold/key).read_bytes(),"restart")
        if key!="actions":
            replies[key] = iter_unpack(">IQ",(forward/key).read_bytes())
    seen = (work/"inputs").read_bytes().splitlines()
    logs = (forward/"actions").read_bytes().splitlines()
    require(len(seen)==len(logs)==50,"length")
    for i,(obs,confirm) in enumerate(zip(seen,logs,strict=True)):
        w,g = divmod(i,10)
        q = json.loads(obs)
        actions = json.loads(confirm)
        subjects = list(range(g+1,371,10))
        window = 28*w
        caches = [[j,*c[j][window:window+28]] for j in subjects]
        require(q==dict(sequence=i,cache=caches) and actions["sequence"]==i,"observation")
        prices_and_cuts = [[j,*terms[j]] for j in subjects]
        entry = training["training"][g]
        require(entry["prices_and_cuts"]==prices_and_cuts,"threshold")
        design = np.concatenate([construct(r[1:],c[r[0]][window-28:window] if w else None,
                                           terms[r[0]][0]) for r in caches])
        require(set(actions["scores"])==set(METHODS) and set(actions["bits"])==set(arms),"arms")
        for name in METHODS:
            expected = scores(name,design,root,g,entry["files"][name])
            require(actions["scores"][name]==np.reshape(expected,(37,28)).tolist(),
                    "prediction "+name+" "+str(i))
        for k,col in enumerate(subjects):
            p,h = terms[col]
            x = caches[k][1:]
            y = c[col][window+28:window+56]
            b = base_bits(x,h)
            parent,_ = cost(x,y,p,b)
            err = [abs(v-t) for v,t in zip(x,y,strict=True)]
            # Earliest first on oracle ties, the score and hits are tie invariant.
            order = sorted(range(28),key=err.__getitem__,reverse=True)
            oracle = [int(j in order[:sum(b)]) for j in range(28)]
            best,_ = cost(x,y,p,oracle)
            for name in (*arms,"oracle"):
                if name=="oracle":
                    bits = oracle
                else:
                    bits = b if name=="parent" else choose(actions["scores"][name][k],b)
                    observed = actions["bits"][name][k]
                    require(all(type(v)==int for v in observed) and bits==observed,"selection")
                    for j,v in enumerate(bits):
                        if v:
                            require(next(replies[name],None)==((i*37+k)*28+j,y[j]),"read")
                require(sum(bits)==sum(b),"quota")
                amount,hits = cost(x,y,p,bits)
                require(best<=amount,"unreachable")
                stats = dict(reads=sum(bits),loss=amount,hits=hits)
                by_group[g][name].update(stats)
                by_week[w][name].update(stats)
                totals[name].update(stats)
                changes = sum(v>old for v,old in zip(bits,b,strict=True))
                totals[name].update(better=int(amount<parent),worse=int(amount>parent),
                                    swaps=changes,changed=int(changes>0))
    require(all(next(v,None) is None for v in replies.values()),"extra response")
    return dict(total=totals,groups=by_group,weeks=by_week,gate=verdict(totals,by_group),
                weekly_choices=1850*len(arms),scores=518000,source="UCI321",reloaded=True)


if __name__=="__main__":
    print(json.dumps(review(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
