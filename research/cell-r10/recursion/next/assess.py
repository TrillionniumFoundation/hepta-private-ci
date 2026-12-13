"""Chronological and simulated forward checks. The historical bank can be rebuilt separately."""
from judge import *
import csv
from collections import defaultdict
import time


def read_panel():
    idx = read(HERE/"index.csv")
    rows = read(HERE/"held.csv.gz")
    assert len(rows) == len(idx)*4
    for j, r in enumerate(rows):
        assert r["project"] == idx[j//4]["project"] and int(r["rep"]) == j % 4
    x,y = [np.array([[int(z[t+str(j)])/int(z["n_"+den]) for j in ACTIONS] for z in rows])
           for t,den in [("g","gate"),("a","audit")]]
    n = np.array([int(z["n_gate"]) for z in rows])
    return idx, x, y, n


def record_bank():
    R = bank(False,True)
    save(HERE/"bank.csv.gz",["half","local"]+list(range(rule.P)),
         [[g,i,*R[g,:,i]] for g in range(20) for i in range(16)])


def read_bank():
    data = read(HERE/"bank.csv.gz")
    return np.array([[float(r[str(j)]) for j in range(rule.P)]for r in data]).reshape(20,16,-1).transpose(0,2,1)


def support(R,logs):
    """
    Exact support for the 32 offered challengers, then for arbitrary 255 challengers.
    In both cases keep the incumbent judge first. Third row loosens admission.
    """
    state = (np.full(N,rule.ROOT),np.full(N,rule.ROOT),[],[])
    draws = np.random.default_rng(RSEED).random((G,2,N,256))
    out = {}
    for g in range(G):
        old, author, past, _ = state
        state, log = process(R,"self",g,state,draws[g])
        assert np.array_equal(log["worker"],logs["self"][g]["worker"])
        if g+1 not in LAST:
            continue
        hist_x = state[2][-1][0]
        labels = R[2*g+1].mean(1).round(12)
        winners = []
        for start in range(0,rule.P,8):
            codes = np.tile(np.arange(start,start+8),(N,1))
            picks = predict_choices(hist_x,past,codes)
            winners.append(np.take_along_axis(log["menu"],picks,axis=1))
        nominees = np.column_stack(winners)
        assert np.array_equal(np.take_along_axis(nominees,log["writers"],axis=1),log["offers"])
        slate = rule.shortlist(author,draws[g,0])
        result = {"authors32":[],"authors255":[],"admit13":[]}
        for i, nominated in enumerate(nominees):
            pool = np.r_[author[i],np.delete(np.arange(rule.P),author[i])]
            for method, ids in [("authors32",slate[i]),("authors255",pool)]:
                select = nominated[ids]
                s = labels[select]
                can = (s > s[0])
                can[0] = True
                # Three challengers, two of which can tie the chosen first challenger.
                can &= (s[None,1:] <= s[:,None]).sum(axis=1) >= 3
                eligible = np.unique(np.where(s[can] > labels[old[i]],select[can],old[i]))
                assert log["worker"][i] in eligible
                assert logs["swap_top"][g]["worker"][i] in eligible
                result[method].append(eligible)
            result["admit13"].append(log["menu"][i])
            assert set(result["authors32"][i]) <= set(result["authors255"][i]) <= set(result["admit13"][i])
        out[g+1] = result
    return out


def tests(sample):
    m = len(sample)
    out = []
    for key,delta,rate in sample:
        n = len(delta)
        mean,se = delta.mean(),delta.std(ddof=1)/np.sqrt(n)
        p = t.sf((mean-DELTA)/se,n-1) if se > 1e-15 else float(mean<=DELTA)
        lo = mean-t.ppf(1-.05/m,n-1)*se
        out.append([*key,n,mean,se,lo,p,None,rate])
    assert len(out) == 126
    adjusted = 0.
    for i,row in enumerate(sorted(out,key=lambda x:x[7])):
        adjusted = min(1.,max(adjusted,row[7]*(m-i)))
        row[8] = adjusted
    return out


def run():
    R = read_bank()
    logs = simulate(R,include_direct=True)
    envelope = support(R,logs)
    meta,x,y,n = read_panel()
    train = history(False)[:3]
    bases = decisions(train,(x,n))
    initial = None
    rows, summary, limits, comparisons, routes = [],[],[],[],[]
    for g,ids in final_models(x,n,[0,5,8,9,10],False):
        if g == 0:
            initial = ids[[rule.ROOT]]
            continue
        actions = assess(logs,R,g,ids)
        if g == 5:
            mid = actions["self"]
            continue
        actions.update({k:v[None]for k,v in bases.items()})
        actions.update({"initial":initial,"mid":mid})
        payoff = {k:effects(y,j).mean(0) for k,j in actions.items()}
        worker_results = effects(y,ids)
        for sample in ("time","sim"):
            mask = np.array([z["panel"]==sample for z in meta])
            c = rollups([z for z in meta if z["panel"]==sample])
            q = c.mean(0)
            for m, z in payoff.items():
                val = c@z[mask]
                summary.append([sample,g,m,len(q),len(c),val.mean(),z[mask].mean()])
                if m != "self":
                    d = c@(payoff["self"]-z)[mask]
                    changed = (actions["self"]!=actions[m]).reshape(N,-1,4).mean((0,2))
                    comparisons.append([[sample,g,m], d, q@changed[mask]])
            a = worker_results[:,mask]
            values = a@q
            for k,avail in envelope[g].items():
                control = logs["swap_top"][g-1]["worker"]
                gains = []
                for set_,baseline in zip(avail,control,strict=True):
                    gains.append([len(set_), int(len(set_)==1), max(values[set_])-values[baseline],
                                  min(values[set_])-values[baseline], (a[set_].max(0) - a[baseline])@q])
                limits.append([sample,g,k,*np.mean(gains,axis=0)])
        for key, z in payoff.items():
            for row, number in zip(meta,z,strict=True):
                rows.append([row["project"],g,key,number])
        routes.extend([[g,i,*row] for i,row in enumerate(ids)])
    save(HERE/"actions.csv.gz", ["gen","worker"]+list(range(len(x))),routes)
    save(HERE/"summary.csv", "panel generation method projects clusters macro unweighted".split(),summary)
    save(HERE/"projects.csv.gz","project generation method accuracy".split(),rows)
    save(HERE/"tests.csv","panel generation vs clusters delta se lower p holm disagreement".split(),tests(comparisons))
    save(HERE/"bounds.csv","panel generation layer support fixed upper lower per_project_upper".split(),limits)
    events = []
    for method, generations in logs.items():
        for g,z in enumerate(generations):
            for j in range(N):
                events.append([method,g+1,j,z["w"][j],z["a"][j],*z["writers"][j],*z["menu"][j],
                               *z["offers"][j],z["worker"][j],z["author"][j]])
    header = "method gen path parent author".split()
    for tag, count in [("writer",4),("menu",13),("nominee",4)]:
        header.extend([tag+str(i) for i in range(count)])
    save(HERE/"paths.csv.gz",header+["worker","writer"],events)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--bank",action="store_true")
    if a.parse_args().bank:
        record_bank()
    else:
        run()
