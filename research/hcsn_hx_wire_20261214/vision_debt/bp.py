"""Same objective, optimizer, batches and parameter counts as the two CPU runs."""
from collections import defaultdict
import sys
from common import (np,pen,retrieve,SEEDS,BRANCHES,TASKS,branch_context,
                    get_data,aggregate,save,true_pairs)


def run(task):
    args, info = get_data(task)
    rows = []
    buckets = defaultdict(list)
    hard = defaultdict(list)
    photos = {}
    controls = ("old", "leak", "attention", "lif")
    for seed in SEEDS:
        order = np.random.default_rng(952+seed).permutation([*controls, *BRANCHES]).tolist()
        for branch in order:
            with branch_context(branch) as kind:
                if task == "photo":
                    x,ids,lookup,grams = args
                    row, scores = retrieve.bp(kind,seed,x,ids,lookup)
                    result = true_pairs(task,scores)
                    # Average utility over seeds, then apply one coordinated
                    # group permutation to both retrieval directions.
                    photos.setdefault(branch,[]).append(retrieve.utility(scores).mean(2))
                    row["recall"] = pen.pct(result)
                else:
                    row, result = pen.train(kind,seed,*args)
                    hard[branch].append(result[:,6:])
                    result = result[:,:6]
            buckets[branch].append(result)
            rows.append(dict(branch=branch,seed=seed,**row))
            print(task,branch,seed,round(result.mean()*100,4),flush=True)
    out = dict(task=task,data=info,rows=rows,**aggregate(buckets))
    if hard:
        out["same_width"] = aggregate(hard)
    if photos:
        rng = np.random.default_rng(94811)
        permutations = rng.random((5000,retrieve.M)).argsort(1)
        for key,observations in photos.items():
            utility = np.mean(observations,axis=0)
            null = utility[np.arange(retrieve.M)[None,:],permutations].mean(1)
            p = ((null >= utility.diagonal().mean()-1e-12).sum()+1)/(len(null)+1)
            out["summary"][key].update(p_perm=round(float(p),7),
                                      bonf=round(min(1.,float(p)*len(photos)),7))
    save(out, task+"_bp.json")


if __name__ == "__main__":
    with pen.threadpool_limits(limits=1):
        for task in sys.argv[1:] or TASKS:
            run(task)
