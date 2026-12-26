"""Exact partition of nonnegative merit weights on all generated parent/child trajectories."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

from gepa_index import Indexed
from gepa_native import Machine,verify_gepa
from gepa_search import STEPS,SEEDS,call,decode,utility
from sense_prepare import HERE,check,digest,dump,pin


def point(x):
    return None if x is None else [x.numerator,x.denominator]


class Sweep:
    def __init__(self,rows,seed):
        self.rows = rows
        self.seed = seed
        self.n = len(rows)
        self.v = len(rows[0][0])
        self.origin = bytes([8])*self.v
        self.scores = {}
        self.menu = {}

    def score(self,key):
        if key not in self.scores:
            values = [utility(call(v,key),goal) for v,goal,_ in self.rows]
            self.scores[key] = sum(values),b"".join(s.to_bytes(2,"little") for s in values)
        return self.scores[key]

    def best(self,parent,seen):
        if parent not in self.menu:
            edits = []
            for j,base in enumerate(parent):
                # Count the repairs on each interval by prefix sums of the class counts.
                yes,no = [0]*18,[0]*18
                for votes,truth,_ in self.rows:
                    target = yes if (truth>>j)&1 else no
                    target[votes[j]+1] += 1
                for k in range(1,18):
                    yes[k] += yes[k-1]
                    no[k] += no[k-1]
                for k in range(18):
                    if k==base:
                        continue
                    if k<base:
                        good,cost = yes[base]-yes[k],no[base]-no[k]
                    else:
                        good,cost = no[k]-no[base],yes[k]-yes[base]
                    child = parent[:j]+bytes([k])+parent[j+1:]
                    edits.append((cost-good,-good,sha256(bytes([self.seed])+child).digest(),child))
            self.menu[parent] = sorted(edits)
        neg,_,_,child = next(row for row in self.menu[parent] if row[3] not in seen)
        return child,-neg

    def path(self,lower,after):
        bank = [self.origin]
        seen = set(bank)
        stream = sha256()
        stream.update(self.origin+self.score(self.origin)[1])
        upper = None
        route = []
        for t in range(STEPS):
            ranks = []
            for idx,parent in enumerate(bank):
                score,_ = self.score(parent)
                child,g = self.best(parent,seen)
                merit = self.v*score*lower.denominator+10000*g*lower.numerator
                ranks.append((merit,g if after else 0,score,-idx,g,child))
            _,_,s,index,slope,key = max(ranks)
            route.append(-index)
            if after:
                for _,_,other,_,rate,_ in ranks:
                    if rate>slope:
                        cross = Fraction(self.v*(s-other),10000*(rate-slope))
                        check(cross>lower,"strict advance")
                        if upper is None or cross<upper:
                            upper = cross
            check(key not in seen,"fresh")
            seen.add(key)
            value,encoded = self.score(key)
            stream.update(key+encoded)
            if value>s:
                bank.append(key)
        chosen = max(bank,key=lambda p:self.score(p)[0])
        return dict(stream=stream.hexdigest(),train=self.score(chosen)[0],
                    rule=chosen.hex(),retained=len(bank),route=bytes(route).hex()),upper

    def solve(self):
        lower = Fraction(0)
        origin,_ = self.path(lower,False)
        parts = []
        while True:
            result,upper = self.path(lower,True)
            if upper is not None:
                check(self.path(upper,False)[0]==result,"closed right endpoint")
            parts.append(dict(lower=point(lower),upper=point(upper),result=result))
            if upper is None:
                break
            lower = upper
        return dict(zero=origin,parts=parts,parents=len(self.menu),scored=len(self.scores))


def match(record,out):
    return (record["stream"]==out["stream"] and record["train"]==out["train"] and
            record["rule"]==out["rule"] and record["retained"]==out["cost"]["retained"])


def solve(packet,file):
    check(digest(packet)==json.loads((HERE/"gepa_input_A.json").read_bytes())["packet"],"A")
    data = json.loads(packet.read_bytes())["groups"]
    previous = json.loads((HERE/"gepa_A.json").read_bytes())["results"]
    all_paths = {}
    for name,rows in data.items():
        results = []
        for seed in SEEDS:
            x = Sweep(rows,seed).solve()
            check(match(x["zero"],previous[name]["current_best"][seed]),"baseline")
            right = next(v["result"] for v in x["parts"] if v["upper"] is None or Fraction(*v["upper"])>=1)
            check(match(right,previous[name]["hia"][seed]),"primary")
            results.append(x)
        all_paths[name] = results
    raw = dump(all_paths)
    with file.open("xb") as stream:
        stream.write(raw)
    return all_paths


class ChosenWeight(Indexed):
    def select_candidate_idx(self,state):
        ranks = []
        for j,candidate in enumerate(state.program_candidates):
            rule = decode(candidate)
            s = sum(self.seen[rule][1])
            _,g = self.edit(rule)
            ranks.append((self.v*s+10000*self.weight*g,s,-j))
        result = -max(ranks)[-1]
        self.route.append(result)
        return result


def validate(root,kernel,packet,file):
    framework,_ = verify_gepa(root)
    machine = Machine(kernel)
    try:
        tasks = json.loads(packet.read_bytes())["groups"]
        check(digest(packet)==json.loads((HERE/"gepa_input_A.json").read_bytes())["packet"],"A")
        raw = json.loads(file.read_bytes())
        done = {}
        for name,runs in raw.items():
            labels = []
            different = set()
            for seed,run in enumerate(runs):
                for part in run["parts"]:
                    # Test every finite right endpoint and one member of the final unbounded ray.
                    x = Fraction(*part["upper"]) if part["upper"] else Fraction(*part["lower"])+1
                    test = ChosenWeight(tasks[name],seed,machine,framework)
                    test.weight = x
                    test.route = []
                    record = test.fit("hia")
                    ref = part["result"]
                    check(match(ref,record) and bytes(test.route).hex()==ref["route"],"official optimizer")
                    labels.append(point(x))
                    different.add(ref["rule"])
            done[name] = dict(verified=len(labels),distinct=len(different),points=pin(dump(labels)))
        return dict(done=done,paths=digest(file),source=digest(Path(__file__)),training=digest(HERE/"gepa_A.json"))
    finally:
        machine.close()


if __name__=="__main__":
    if sys.argv[1]=="solve":
        paths = solve(Path(sys.argv[2]),Path(sys.argv[3]))
        for domain,items in paths.items():
            print(domain,[len(v["parts"]) for v in items])
    elif sys.argv[1]=="check":
        print(json.dumps(validate(*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
    else:
        raise SystemExit(2)
