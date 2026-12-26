"""Independent household parsing, feature construction, forest walk and receipt matching."""
from collections import Counter,defaultdict
from fractions import Fraction
import json
from pathlib import Path
from struct import iter_unpack
import sys


from retention_check import columns,scores
from weekly_verify import (HERE,base_bits,choose,cost,fingerprint,prices,
                           read_json,require)

FIXED = ("old","mixed","wrong_day","slow","median","flat")
POLICIES = ("G","S","A0","P","H","D","strict","inherited")
METHODS = (*FIXED,*POLICIES)



def raw_table(folder,wave,phase,n):
    key = f"{wave}-{phase}"
    path = folder/key
    require(fingerprint(path)==read_json("coverage_index.json")["pieces"][key],"part")
    rows = path.read_text(encoding="ascii").splitlines()
    require(len(rows)==370,"households")
    def convert(raw):
        q = Fraction(raw)
        require(q>=0,"negative load")
        return int(q*1000+Fraction(1,2))
    result = {j:[convert(x) for x in row.split(",")] for j,row in enumerate(rows,1)}
    require(all(len(v)==n for v in result.values()),"observations")
    return result


def deployed(entry,u):
    s = entry["search"]
    v = s["choices"]
    return dict(G=s["G"]["winner"],S=s["S"]["winner"],P=s["P"],A0=s["A0"],
                D=v["old"][2],H=v["slow"][2],strict=v["slow"][4],inherited=v["slow"][u])


def review(folder,root,work,wave,freeze):
    a = raw_table(folder,wave,"A",140)
    c = raw_table(folder,wave,"C",168)
    terms = prices(a)
    file = f"coverage_fit{wave}.json"
    training = read_json(file)
    require(fingerprint(HERE/file)==freeze and training["wave"]==wave,"freeze")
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
        design = [columns(r[1:],c[r[0]][:window],terms[r[0]][0]) for r in caches]
        require(set(actions["scores"])==set(FIXED) and set(actions["bits"])==set(arms),"arms")
        expected = scores(design,root,g,entry)
        routed = deployed(entry,training["k"])
        require(actions["scores"]==expected,"predictions")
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
                    bits = b if name=="parent" else choose(expected[routed.get(name,name)][k],b)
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
    return dict(total=totals,groups=by_group,weeks=by_week,wave=wave,training=freeze,
                weekly_choices=1850*len(arms),scores=51800*len(FIXED),reloaded=True,
                traces={k:fingerprint(forward/k) for k in ("actions",*arms)})


if __name__=="__main__":
    result = review(*map(Path,sys.argv[1:4]),int(sys.argv[4]),sys.argv[5])
    print(json.dumps(result,indent=2,sort_keys=True))
