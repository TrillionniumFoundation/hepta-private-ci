"""Retrospective analysis only. Exact accounting identities, no extra inferential claims."""
from assess import *


def decompose():
    meta,x,y,n = read_panel()
    R = read_bank()
    logs = simulate(R,True)
    decisions = read(HERE/"actions.csv.gz")
    records, interactions, provenance, witness = [],[],[],[]
    for gen in LAST:
        sub = [z for z in decisions if int(z["gen"]) == gen]
        ids = np.array([[int(z[str(k)])for k in range(len(x))]for z in sub])
        v = effects(y,ids)
        for sample in ("time","sim"):
            mask = np.array([m["panel"]==sample for m in meta])
            c = rollups([m for m in meta if m["panel"]==sample])
            mu = v[:,mask]@c.mean(0)
            observed = ids[:,np.repeat(mask,4)]
            for j, action in enumerate(ACTIONS):
                fixed = (c@y[:,j].reshape(-1,4).mean(1)[mask]).mean()
                near = (observed!=j).sum(1).min()
                miss = (observed!=j).all(0).sum()
                witness.append([sample,gen,action,observed.shape[1],len(np.unique(observed,axis=0)),
                                near,miss,fixed,mu.max(),mu.argmax()])
            actual = logs["self"][gen-1]
            menu = actual["menu"]
            valid = np.column_stack([actual["w"],actual["offers"]])
            chosen = mu[actual["worker"]]
            total = mu.max()-chosen
            menu_best = mu[menu].max(1)
            nominee_best = mu[valid].max(1)
            losses = np.array([mu.max()-menu_best,menu_best-nominee_best,nominee_best-chosen])
            assert losses.min() >= 0. and np.allclose(total,losses.sum(0))
            records.append([sample,gen,mu.max(),menu_best.mean(),nominee_best.mean(),chosen.mean(),
                            total.mean(),*losses.mean(1)])
            # E00 = both components frozen, E10 = own proposer, E01 = own judge.
            e00,e10,e01,e11 = [mu[logs[m][gen-1]["worker"]] for m in
                               ("swap_both","swap_judge","swap_top","self")]
            prop, judge = e10-e00, e01-e00
            synergy = e11-e10-e01+e00
            assert np.allclose(e11-e00,prop+judge+synergy,atol=1e-14)
            interactions.append([sample,gen,*(q.mean() for q in
                (e11-e00,prop,judge,synergy,prop+.5*synergy,judge+.5*synergy))])
            for name, code in [("selected",actual["worker"]),("winner_pool",menu[np.arange(N),mu[menu].argmax(1)]),
                               ("raw",None)]:
                picks = x.argmax(1)[None] if code is None else ids[code]
                shares = [(c@(picks==j).reshape(len(picks),-1,4).mean((0,2))[mask]).mean() for j in range(6)]
                assert abs(sum(shares)-1)<1e-12
                provenance.append([sample,gen,name,*shares])
            val = [float((c@y[:,j].reshape(-1,4).mean(1)[mask]).mean()) for j in range(6)]
            provenance.append([sample,gen,"fixed_payoff",*val])
    save(HERE/"family.csv","panel gen action inputs distinct closest_mismatch always_missed fixed_payoff best_rule_payoff best_id".split(),witness)
    save(HERE/"loss.csv","panel gen oracle_full oracle_menu oracle_nominee actual gap menu_gap proposal_gap admission_gap".split(),records)
    save(HERE/"interaction.csv","panel gen total proposer judge synergy proposer_half judge_half".split(),interactions)
    save(HERE/"exposure.csv",["panel","gen","measure",*ACTIONS],provenance)


if __name__ == "__main__":
    decompose()
