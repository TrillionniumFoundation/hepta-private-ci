"""Local independent checks. No raw tables or network required."""
from experiment import *
from pathlib import Path
from fractions import Fraction
from scipy.stats import ttest_1samp
from collections import defaultdict
import cloud
import sys

NEXT = HOME/"next"
sys.path.insert(0,str(NEXT))
import judge
import assess


def manifests():
    for folder in (HOME,NEXT):
        for line in (folder/"DESIGN.sha256").read_text().splitlines():
            expected, name = line.split()
            assert hashlib.sha256((folder/name).read_bytes()).hexdigest() == expected
    rows = sum([read(f)for f in (HOME/"history-index.csv", HOME/"index.csv", NEXT/"index.csv")],[])
    assert len(rows) == len({r["project"]for r in rows}) == len({r["sha256"]for r in rows}) == 501
    windows = read(NEXT/"windows.csv")
    assert len(windows) == 41*4
    for r in windows:
        a,b,c,d,e,f = [float(r[k])for k in "f0 f1 g0 g1 a0 a1".split()]
        assert a<=b<c<=d<e<=f
    return len(rows)


def verify_solver():
    _,x,y,n = load()
    X = rule.features(x[:116],n[:116])
    Y = rule.center(y[:116])/.04
    age = np.arange(len(Y))//24
    W = rule.readout(X,Y,age)
    errs = []
    for code in range(256):
        l,d,t,h = rule.GENES[code]
        raw = Y-Y.mean(1,keepdims=True)
        target = [raw, np.clip(raw,-1,1), np.tanh(raw),
                  np.sign(raw[:,:,None]-raw[:,None]).mean(2)][t]
        z = (X-X.mean(1,keepdims=True)).reshape(-1,X.shape[-1])
        weight = np.repeat(rule.DECAY[d]**age,6)
        q = np.sqrt(weight/weight.sum())
        aug = np.sqrt(rule.LAMBDA[l])*np.eye(z.shape[1])
        a = np.vstack([q[:,None]*z,aug])
        b = np.r_[q*target.ravel(),rule.PRIOR[h]*aug[0]]
        beta = np.linalg.lstsq(a,b,rcond=None)[0]
        errs.append(abs(beta-W[code]).max())
    assert max(errs) < 5e-11
    return float(max(errs))


def alias():
    # Equal linear gram and cross statistic. Ranking flips the fitted slope.
    x = [-5,-3,-1,1,3,5]
    y1 = [Fraction(4*j,35) for j in x]
    y2 = [-3,-2,0,10,-1,-4]
    def dot(v):
        return sum(a*b for a,b in zip(x,v))
    def rank(y):
        return [Fraction(sum((a>b)-(a<b) for b in y),6) for a in y]
    assert dot(x) == 70 and dot(y1) == dot(y2) == 8
    assert dot(rank(y2)) < 0 < dot(rank(y1))
    return [str(dot(rank(y1))),str(dot(rank(y2)))]


def step_order():
    # Perturb the second half of one generation; the nominations must not change.
    rng = np.random.default_rng(151)
    stage = rng.normal(0,.01,(2,256))
    old = (np.full(N,rule.ROOT),np.full(N,rule.ROOT),[],[])
    for g in range(5):
        tickets = rng.random((2,N,256))
        a,r = step(old,"self",(*rule.preview(*old[:3],tickets,"code"),"code"),stage)
        _,s = step(old,"self",(*rule.preview(*old[:3],tickets,"code"),"code"),[stage[0],-stage[1]])
        for key in ("authors","offers","finalists"):
            assert np.array_equal(r[key],s[key])
        old = a
    R = assess.read_bank()
    state = (np.full(N,rule.ROOT),np.full(N,rule.ROOT),[],[])
    for g in range(G):
        tickets = rng.random((2,N,256))
        new, a = judge.process(R,"self",g,state,tickets)
        changed = R.copy()
        changed[2*g+1:] *= -1.
        _, b = judge.process(changed,"self",g,state,tickets)
        for key in ("writers","menu","offers"):
            assert np.array_equal(a[key],b[key])
        _, swapped = judge.process(R,"swap_judge",g,state,tickets)
        assert np.array_equal(swapped["writers"],a["writers"])
        assert np.array_equal(swapped["menu"],a["menu"])
        state = new


def statistics(folder):
    new = folder == NEXT
    idx = read(folder/"index.csv")
    tag = "panel" if new else "variant"
    records = {(r["project"],r["generation"],r["method"],None if new else r[tag]):float(r["accuracy"])
               for r in read(folder/"projects.csv.gz")}
    tests = read(folder/"tests.csv")
    assert len(tests) == (126 if new else 96)
    prev = 0.
    for j,r in enumerate(sorted(tests,key=lambda v:float(v["p"]))):
        groups = defaultdict(list)
        group = r[tag]
        for p in idx:
            if new and p["panel"] != group:
                continue
            a = (p["project"],r["generation"])
            level = None if new else group
            z = records[*a,"self",level]-records[*a,r["vs"],level]
            groups[p["panel"],p["cluster"]].append(z)
        delta = np.array([sum(k)/len(k)for k in groups.values()])
        val = ttest_1samp(delta,.001,alternative="greater")
        assert abs(delta.mean()-float(r["delta"]))<1e-12
        assert abs(val.pvalue-float(r["p"])) < 1e-10
        ref = val.confidence_interval(1-.05/len(tests)).low
        assert abs(ref-float(r["lower" if new else "simultaneous_lower"])) < 1e-10
        prev = max(prev, min(1.,val.pvalue*(len(tests)-j)))
        assert abs(prev-float(r["holm"]))<1e-9
    return len(tests)


def receipts():
    doc = cloud.run()
    assert doc == json.loads((HOME/"result.json").read_text())
    controls = {f'{x["variant"]}_{x["generation"]}':float(x["upper"])
                for x in read(HOME/"ceiling.csv") if x["vs"]=="swap_frozen" and int(x["generation"]) in LAST}
    assert all(abs(doc["metrics"][k]["oracle_gain_frozen"]-v)<1e-12 for k,v in controls.items())
    return doc["enumerated"]


def verify_v10():
    # Reconstruct the learned decisions and compare all saved payoff rows for each path-based control.
    R = assess.read_bank()
    logs = judge.simulate(R,True)
    idx,x,y,n = assess.read_panel()
    decisions = read(NEXT/"actions.csv.gz")
    assert len(decisions) == 3*256
    table = {(r["project"],r["method"],int(r["generation"])):float(r["accuracy"])
             for r in read(NEXT/"projects.csv.gz")}
    count = 0
    families = read(NEXT/"family.csv")
    assert len(families)==36
    for g in LAST:
        sub = [a for a in decisions if int(a["gen"])==g]
        assert [int(row["worker"])for row in sub] == list(range(256))
        ids = np.array([[int(row[str(i)])for i in range(len(x))] for row in sub])
        assert ids.min()>=0 and ids.max()<6
        for row in families:
            if int(row["gen"]) != g:
                continue
            j = ACTIONS.index(int(row["action"]))
            mask = np.array([r["panel"]==row["panel"] for r in idx])
            part = ids[:,np.repeat(mask,4)]
            assert int(row["always_missed"])==int((part!=j).all(0).sum())
            assert int(row["closest_mismatch"])==int((part!=j).sum(1).min())
            assert int(row["distinct"])==len(np.unique(part,axis=0))
            c = rollups([r for r in idx if r["panel"]==row["panel"]])
            val = effects(y,ids)[:,mask]@c.mean(0)
            assert abs(val.max()-float(row["best_rule_payoff"]))<1e-12
            fixed = (c@y[:,j].reshape(-1,4).mean(1)[mask]).mean()
            assert abs(fixed-float(row["fixed_payoff"])) < 1e-12
        acts = judge.assess(logs,R,g,ids)
        for key, codes in acts.items():
            observed = effects(y,codes).mean(0)
            ref = np.array([table[r["project"],key,g] for r in idx])
            assert np.allclose(observed,ref,atol=1e-12,rtol=0)
            count += len(observed)
    return count


if __name__ == "__main__":
    print("projects",manifests(),"maximum solver error",verify_solver(),"rank examples",alias())
    step_order()
    print("ordered triples",receipts(),"tests",statistics(HOME),statistics(NEXT),"replayed", verify_v10())
