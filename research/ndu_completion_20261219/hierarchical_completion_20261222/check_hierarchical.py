"""Finite exact mixture/fee/Rao-Blackwell qualification; no model or RNG calls."""
import argparse
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path
import stat
import sys
import traceback

PLAN = {"configurations": 32, "marginal_masks": 360, "joint_atoms": 806,
        "score_coordinates": 3060, "matrix_elements": 1448,
        "negative_examples": 4, "checks": 6494}
NAMES = ("THEORY_ZH.md", "check_hierarchical.py", "PROTOCOL.md")


class Dual:
    def __init__(self, value, gradient):
        self.v, self.g = F(value), tuple(map(F, gradient))
    def lift(self, other):
        return other if isinstance(other, Dual) else Dual(other, [0]*len(self.g))
    def __add__(self, other):
        b = self.lift(other)
        return Dual(self.v+b.v, [x+y for x,y in zip(self.g,b.g)])
    __radd__ = __add__
    def __neg__(self):
        return Dual(-self.v, [-x for x in self.g])
    def __sub__(self, other):
        return self + -self.lift(other)
    def __rsub__(self, other):
        return self.lift(other) + -self
    def __mul__(self, other):
        b = self.lift(other)
        return Dual(self.v*b.v, [x*b.v+self.v*y for x,y in zip(self.g,b.g)])
    __rmul__ = __mul__
    def __truediv__(self, other):
        b = self.lift(other)
        return Dual(self.v/b.v, [(x*b.v-self.v*y)/(b.v*b.v) for x,y in zip(self.g,b.g)])


def configs():
    for n in range(1,6):
        ps = [(F(1,4),)*n, (F(1,2),)*n, tuple(F((1,2,3)[i%3],4) for i in range(n))]
        for pi,p in enumerate(ps):
            for mode in range(2):
                mu = tuple(F(1,n) if not mode else F(2*(k+1),n*(n+1)) for k in range(n))
                yield f"n{n}_p{pi}_mu{mode}", p, (tuple(range(n)),), tuple((k,) for k in range(1,n+1)), mu
    for mode in range(2):
        mu = tuple(F(1,4) if not mode else F(k+1,10) for k in range(4))
        yield f"grouped_mu{mode}", (F(1,4),F(1,2),F(1,2),F(3,4)), ((0,1),(2,3)), ((1,1),(1,2),(2,1),(2,2)), mu


def legal(a, groups, quota):
    return all(sum(a[i] for i in group) >= k for group,k in zip(groups,quota))


def reference(p, groups, quotas, mu):
    n, d = len(p), len(p)+len(mu)
    pd = [Dual(x, [x*(1-x) if j==i else 0 for j in range(d)]) for i,x in enumerate(p)]
    md = [Dual(x, [0]*n+[x*(int(k==j)-mu[j]) for j in range(len(mu))]) for k,x in enumerate(mu)]
    base = {}
    for a in product((0,1), repeat=n):
        v = Dual(1, [0]*d)
        for i in range(n):
            v = v*(pd[i] if a[i] else 1-pd[i])
        base[a] = v
    joint = {}
    for k,quota in enumerate(quotas):
        admitted = [a for a in base if legal(a,groups,quota)]
        z = sum(base[a] for a in admitted)
        for a in admitted:
            joint[k,a] = md[k]*base[a]/z
    return joint


def distribution(probabilities):
    out = [F(1)]
    for p in probabilities:
        nxt = [F(0)]*(len(out)+1)
        for k,v in enumerate(out):
            nxt[k] += v*(1-p); nxt[k+1] += v*p
        out = nxt
    return out


def candidate(p, groups, quotas, mu):
    n = len(p)
    joint = {}
    for k,quota in enumerate(quotas):
        zgroups = [sum(distribution([p[i] for i in group])[t:]) for group,t in zip(groups,quota)]
        z = F(1)
        for zg in zgroups:
            z *= zg
        correction = [F(0)]*n
        for group,t,zg in zip(groups,quota,zgroups):
            for i in group:
                boundary = distribution([p[j] for j in group if j != i])[t-1]
                correction[i] = p[i]*(1-p[i])*boundary/zg
        for a in product((0,1), repeat=n):
            if not legal(a,groups,quota):
                continue
            b = F(1)
            for bit,x in zip(a,p):
                b *= x if bit else 1-x
            score = tuple(F(a[i])-p[i]-correction[i] for i in range(n))
            score += tuple(F(int(k==j))-mu[j] for j in range(len(mu)))
            joint[k,a] = (mu[k]*b/z, score)
    return joint


def utility(a):
    n = len(a)
    return F(7,11)+sum(F((i+1)*bit,n+1) for i,bit in enumerate(a))-F(sum(a)**2,2*n+1)


def pack(obj):
    if isinstance(obj,F):
        return str(obj)
    if isinstance(obj,dict):
        return {str(k):pack(v) for k,v in obj.items()}
    if isinstance(obj,(tuple,list)):
        return [pack(v) for v in obj]
    return obj


class Checks:
    def __init__(self):
        self.count = 0
        self.groups = {}
    def equal(self, group, observed, expected):
        self.count += 1
        self.groups[group] = self.groups.get(group,0)+1
        if observed != expected:
            raise AssertionError(pack({"group":group,"observed":observed,"expected":expected}))


def inspect_config(config, checks):
    name,p,groups,quotas,mu = config
    n,d = len(p), len(p)+len(mu)
    ref, cand = reference(p,groups,quotas,mu), candidate(p,groups,quotas,mu)
    if set(ref) != set(cand):
        raise AssertionError("Joint support mismatch")
    checks.equal("normalization", (sum(v.v for v in ref.values()),
                 tuple(sum(v.g[j] for v in ref.values()) for j in range(d))), (F(1),(F(0),)*d))
    ejoint = [[F(0)]*d for _ in range(d)]
    erb = [[F(0)]*d for _ in range(d)]
    pair = [[F(0)]*d for _ in range(d)]
    total = Dual(0,[0]*d)
    gradients = {}
    atom_rows, mask_rows = [], []
    for (k,a),(mass,score) in cand.items():
        v = ref[k,a]
        checks.equal("joint_mass_and_score", (mass,score), (v.v,tuple(x/v.v for x in v.g)))
        f = utility(a)-F(k,len(mu)+1)
        g = tuple(f*x for x in score)
        gradients[k,a] = g
        total += v*f
        for i in range(d):
            for j in range(d):
                ejoint[i][j] += f*f*v.g[i]*v.g[j]/v.v
        atom_rows.append({"quota_index":k,"mask":a,"mass":mass,"return":f,"score":score,"gradient":g})
    mean = [F(0)]*d
    for a in sorted({a for k,a in cand}):
        ks = [k for k in range(len(mu)) if (k,a) in cand]
        pr = sum(ref[k,a] for k in ks)
        mass = sum(cand[k,a][0] for k in ks)
        checks.equal("marginal_mass",mass,pr.v)
        w = {k:cand[k,a][0]/mass for k in ks}
        s = tuple(sum(w[k]*cand[k,a][1][j] for k in ks) for j in range(d))
        for j in range(d):
            checks.equal("marginal_score_coordinate",s[j],pr.g[j]/pr.v)
        returns = {k:utility(a)-F(k,len(mu)+1) for k in ks}
        fbar = sum(w[k]*returns[k] for k in ks)
        direct = tuple(sum(w[k]*(returns[k]-fbar)*cand[k,a][1][j] for k in ks) for j in range(d))
        numerator = sum(ref[k,a]*returns[k] for k in ks)
        rbref = numerator/pr
        checks.equal("conditional_return_and_direct",(fbar,direct),(rbref.v,rbref.g))
        gbar = tuple(direct[j]+fbar*s[j] for j in range(d))
        checks.equal("conditional_full_gradient",gbar,tuple(x/pr.v for x in numerator.g))
        for i in range(d):
            mean[i] += mass*gbar[i]
            for j in range(d):
                erb[i][j] += mass*gbar[i]*gbar[j]
                pair[i][j] += mass*sum(w[k]*w[l]*(gradients[k,a][i]-gradients[l,a][i])*
                    (gradients[k,a][j]-gradients[l,a][j]) for k in ks for l in ks)/2
        mask_rows.append({"mask":a,"mass":mass,"score":s,"posterior":[(k,w[k]) for k in ks],
                          "mean_return":fbar,"direct":direct,"full_gradient":gbar})
    checks.equal("global_complete_gradient",tuple(mean),total.g)
    gap = [[ejoint[i][j]-erb[i][j] for j in range(d)] for i in range(d)]
    for i in range(d):
        for j in range(d):
            checks.equal("second_moment_element",gap[i][j],pair[i][j])
    checks.equal("nonnegative_trace",sum(gap[i][i] for i in range(d))>=0,True)
    return {"name":name,"p":p,"groups":groups,"quotas":quotas,"mu":mu,"objective":total.v,
            "gradient":total.g,"atoms":atom_rows,"masks":mask_rows,"dimension":d,
            "joint_second_moment":ejoint,"rb_second_moment":erb,"gap":gap,"pair_outer_sum":pair}


def negative_examples(checks):
    p,groups,quotas,mu = (F(1,2),)*2, ((0,1),), ((1,),(2,)), (F(1,2),)*2
    cand,ref = candidate(p,groups,quotas,mu), reference(p,groups,quotas,mu)
    true = sum(v*(-k) for (k,a),v in ref.items()).g
    wrong = [F(0)]*4
    for a in sorted({a for k,a in cand}):
        ks = [k for k in range(2) if (k,a) in cand]
        mass = sum(cand[k,a][0] for k in ks)
        fbar = sum(-k*cand[k,a][0] for k in ks)/mass
        for j in range(4):
            wrong[j] += fbar*sum(cand[k,a][0]*cand[k,a][1][j] for k in ks)
    gate = {"true":true[3],"detached_fee_score_only":wrong[3],"missing_direct":true[3]-wrong[3]}
    bit = {"true":true[0],"detached_fee_score_only":wrong[0],"missing_direct":true[0]-wrong[0]}
    checks.equal("counter_gate_cost",gate,{"true":F(-1,4),"detached_fee_score_only":F(-1,8),"missing_direct":F(-1,8)})
    checks.equal("counter_single_bit",bit,{"true":F(0),"detached_fee_score_only":F(-1,24),"missing_direct":F(1,24)})
    incomplete = sum(v[0] for (k,a),v in cand.items() if sum(a)<2)
    forced = candidate(p,groups,((2,),),(F(1),))
    last = {"mixed_failure":incomplete,"force_all_failure":sum(v[0] for (k,a),v in forced.items() if sum(a)<2)}
    checks.equal("counter_last_step",last,{"mixed_failure":F(1,3),"force_all_failure":F(0)})
    z = sum(F(1,4) for a in product((0,1),repeat=2) if sum(a)>=1)
    coupled = {"joint_event":z,"wrong_group_product":F(1,2)*F(1,2)}
    checks.equal("counter_group_event",coupled,{"joint_event":F(3,4),"wrong_group_product":F(1,4)})
    return [gate,bit,last,coupled]


def identity(path):
    if not stat.S_ISREG(path.lstat().st_mode) or path.is_symlink():
        raise ValueError("Expected an ordinary source file")
    data = path.read_bytes()
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}


def verify(freeze_sha):
    here = Path(__file__).resolve().parent
    fp = here/"SOURCE_FREEZE.json"
    if identity(fp)["sha256"] != freeze_sha:
        raise ValueError("Freeze hash differs")
    freeze = json.loads(fp.read_text())
    if freeze["schema"] != "hepta.hierarchical-completion.freeze.v1" or set(freeze["files"]) != set(NAMES) or freeze["plan"] != PLAN:
        raise ValueError("Freeze inventory/plan differs")
    if {p.name for p in here.iterdir()} != set(NAMES)|{"SOURCE_FREEZE.json"}:
        raise ValueError("Source directory is not closed")
    observed = {n:identity(here/n) for n in NAMES}
    if observed != freeze["files"]:
        raise ValueError("Scientific bytes differ")
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and sys.flags.optimize == 0):
        raise ValueError("Require -I -S -B without optimization")
    if sys.version != freeze["python"]["version"] or identity(Path(sys.executable).resolve()) != freeze["python"]["binary"]:
        raise ValueError("Interpreter differs")
    return {"sources":observed,"freeze":identity(fp),"python":freeze["python"]}


def write(path, value):
    with path.open("x") as stream:
        json.dump(pack(value),stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--publication",required=True)
    parser.add_argument("--freeze-sha256",required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    here = Path(__file__).resolve().parent
    if out == here or here in out.parents or len(args.publication)!=40 or any(c not in "0123456789abcdef" for c in args.publication):
        raise ValueError("Invalid output/publication identity")
    out.mkdir(parents=True,exist_ok=False)
    checks, counts = Checks(), dict.fromkeys(PLAN,0)
    result = {"publication":args.publication,"plan":PLAN,"passed":False,"automatic_retry":False}
    try:
        result["identity_before"] = verify(args.freeze_sha256)
        with (out/"cases.jsonl").open("x") as stream:
            for config in configs():
                row = inspect_config(config,checks)
                stream.write(json.dumps(pack(row),sort_keys=True)+"\n"); stream.flush()
                counts["configurations"] += 1
                counts["marginal_masks"] += len(row["masks"])
                counts["joint_atoms"] += len(row["atoms"])
                counts["score_coordinates"] += len(row["masks"])*row["dimension"]
                counts["matrix_elements"] += row["dimension"]**2
        negatives = negative_examples(checks)
        write(out/"NEGATIVE_EXAMPLES.json",negatives)
        counts.update(negative_examples=len(negatives),checks=checks.count)
        if counts != PLAN:
            raise AssertionError({"counts":counts,"plan":PLAN})
        result["identity_after"] = verify(args.freeze_sha256)
        if result["identity_before"] != result["identity_after"]:
            raise ValueError("Source changed")
        result["passed"] = True
    except BaseException:
        result["failure"] = traceback.format_exc()
        write(out/"FAILED.json",result)
    result.update(counts=counts,checks=checks.count,check_groups=checks.groups)
    write(out/"RESULT.json",result)
    write(out/"MANIFEST.json",{p.name:identity(p) for p in sorted(out.iterdir())})
    print(json.dumps({"passed":result["passed"],"counts":counts}),flush=True)
    return int(not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
