"""Reconstruct all 258 routing steps, and test that future rewards cannot change earlier probabilities."""
from router import *
from scipy.stats import ttest_1samp
import hashlib
from collections import defaultdict


def check_routes():
    for line in (ROUTE/"DESIGN.sha256").read_text().splitlines():
        expect,name = line.split()
        assert hashlib.sha256((ROUTE/name).read_bytes()).hexdigest()==expect
    idx = read(ROUTE/"index.csv")
    records = read(ROUTE/"episodes.csv.gz")
    blocks = read(ROUTE/"blocks.csv")
    expert = read(ROUTE/"expert.csv.gz")
    past = read(ROUTE/"past.csv.gz")
    assert len(idx)==43 and len(expert)==len(blocks)==len(records)==258
    assert len(past)==320
    old = (np.array([[float(v[f"ctx{i}"])for i in range(5)]for v in past]),
           np.array([[float(v[k])for k in EXPERTS]for v in past]))
    arms = np.array([[int(v[k])for k in EXPERTS]for v in expert])
    assert np.all(arms[:,:6]==np.arange(6)[None])
    paths = np.array([[int(v[f"path{i}"])for i in range(64)]for v in expert])
    ycheck = read(ROUTE/"policy.csv.gz")
    p0 = {(r["project"],int(r["window"])-1,r["method"]):r for r in ycheck}
    assert len(ycheck)==len(p0)==258*22
    x,y,n = observed(records)
    initial = read(ROUTE/"regret.csv")
    z = {}
    checks = 0
    prefix = 0
    for i,m in enumerate(idx):
        sl = slice(i*WINDOWS,(i+1)*WINDOWS)
        prev = -1
        for j,(r,b) in enumerate(zip(records[sl],blocks[sl])):
            assert r["project"]==b["project"]==m["project"] and j == int(b["episode"]) == int(r["rep"])
            cuts = [int(b[k])for k in "train0 train1 gate0 gate1 audit0 audit1".split()]
            assert 12 <= cuts[0] < cuts[1] < cuts[2] < cuts[3] < cuts[4] < cuts[5] < int(m["rows"])
            assert prev < cuts[2]
            prev = cuts[-1]
            assert [cuts[k+1]-cuts[k]+1 for k in (0,2,4)] == [int(r[key])for key in ("n_fit","n_gate","n_audit")]
        votes, bound = evaluate(x[sl],n[sl],arms[sl],paths[sl],y[sl],old)
        assert abs(float(initial[i]["bound"])-bound[-1])<1e-10
        assert abs(float(initial[i]["regret"])-bound[-2])<1e-10
        for j,vote in enumerate(votes):
            for label, p in vote.items():
                known = p0[m["project"],j,label]
                assert np.allclose([float(known[str(k)])for k in ACTIONS],p,atol=1e-12,rtol=0.)
                reward = float(p@y[i*WINDOWS+j])
                assert abs(float(known["accuracy"])-reward)<1e-12
                if label not in z:
                    z[label] = np.empty((len(idx),WINDOWS))
                z[label][i,j] = reward
                checks += 1
            # Corrupt the entire future, and current audit. Today's gate and decision must stay intact.
            gate,nc,codes,policy,audit = [a[sl].copy()for a in (x,n,arms,paths,y)]
            audit[j:] = 1.-audit[j:]
            gate[j+1:] = 1.-gate[j+1:]
            nc[j+1:] += 20
            codes[j+1:] = (codes[j+1:]+1)%6
            policy[j+1:] = (policy[j+1:]+1)%6
            changed,_ = evaluate(gate,nc,codes,policy,audit,old)
            assert all(np.array_equal(changed[k][label],votes[k][label])for k in range(j+1)for label in vote)
            prefix += 1
    # Independent method to form one-sided t intervals and Holm correction.
    c = rollups(idx)
    tests = sorted(read(ROUTE/"tests.csv"),key=lambda s:float(s["p"]))
    assert len(tests)==84 and len(c)==14
    last = 0.
    for i,r in enumerate(tests):
        d = z["learned"]-z[r["vs"]]
        sample = c@(d.mean(1)if r["sample"]=="all" else d[:,int(r["sample"][-1])-1])
        t0 = ttest_1samp(sample,DELTA,alternative="greater")
        last = min(1.,max(last,t0.pvalue*(len(tests)-i)))
        assert abs(last-float(r["holm"]))<1e-9
        assert abs(t0.pvalue-float(r["p"]))<1e-9
        assert abs(t0.confidence_interval(1-.05/len(tests)).low-float(r["lower"]))<1e-10
    values = np.random.default_rng(701).normal(size=401)
    a,b = features(values)
    for j in range(len(values)-12):
        u = values.copy()
        u[12+j:] += 100.
        X,Y = features(u)
        assert np.array_equal(a[:j+1],X[:j+1]) and np.array_equal(b[:j],Y[:j])
    return {"prefix":prefix,"policies":checks,"tests":len(tests),"feature_cuts":len(a)}


if __name__ == "__main__":
    print(check_routes())
