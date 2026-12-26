"""Lock training material first. Score only the next decision after an observed user."""
import json
from pathlib import Path
import sys

import numpy as np

from prefix import Q,root
from ..score import decide
from ..recursive.study import scores
from .events import data,batches,COUNTS
from .fit import baseline,learn,HERE,require,blind

PAIRS = [("exact","parent"),("joint_127","structure"),("joint_127","words")]


def logits(b,heads,named,anon):
    x = b.features[:,:65].astype(np.int64)
    ordinary = named.apply(x)
    masked = anon.apply(blind(x))
    return {**{k:v[0] for k,v in ordinary.items() if k!="all"},
            "blind":masked["exact"][0],"blind_all":masked["all"][0],
            "reply":np.tile([Q,0],(len(x),1)),**{k:b.features@w for k,w in heads.items()}}


def metrics(b,extra,pred,automatic,n):
    y = b.answers[:,1]
    observed = decide(pred)
    first = b.features[:,13]==0
    hits = observed==y
    r = scores(pred,y)
    u = scores(automatic,extra.answers[:,1])
    count = np.bincount(b.group,minlength=n)
    supplement = np.bincount(extra.group,minlength=n)
    def total(group,record):
        return np.column_stack([np.bincount(group,weights=t,minlength=n) for t in record.T])
    sa = total(b.group,r)
    sb = total(extra.group,u)
    valid = count>0
    original = sa[valid]/count[valid,None]
    biased = ((sa+sb)[valid]/(count+supplement)[valid,None])
    # Exclude a tied score from both correct counts, also list it separately.
    raw = np.array([len(y),sum(y),sum(hits),sum(hits&(y==1)),sum(hits&(y==0)),
        sum((observed==1)&(y==0)),sum((observed==0)&(y==1)),sum(observed<0),
        first.sum(),r[first,0].sum(),r[~first,0].sum(),len(u),u[:,1].sum()],dtype=float)
    return original,biased,raw


def record(a,b,c):
    n,pos,hits,tp,tn,fp,fn,ties,first,cold,warm,extra,extra_hits = c
    return dict(brier=float(a[:,0].mean()),hit=float(a[:,1].mean()),
        balanced=float(.5*(tp/pos+tn/(n-pos))),step_hit=float(hits/n),
        ties=int(ties),fp=int(fp),fn=int(fn),tp=int(tp),tn=int(tn),
        earlier_call=float(warm/(n-first)),no_earlier_call=float(cold/first),
        biased_brier=float(b[:,0].mean()),biased_hit=float(b[:,1].mean()),
        auto_steps=int(extra),auto_hit=float(extra_hits/extra))


def compare(m,source):
    diff = np.stack([m[k]-m[v] for k,v in PAIRS],axis=1)
    rng = np.random.default_rng(24122682)
    n = len(diff)
    # All three comparisons reuse exactly the same paired dialogue draws.
    boot = np.empty((10000,3))
    for start in range(0,len(boot),50):
        draws = rng.integers(0,n,size=(50,n))
        boot[start:start+50] = diff[:,:,0][draws].mean(axis=1)
    ci = np.quantile(boot,[.025/3,.025,.975,1-.025/3],axis=0)
    deletions = np.stack([diff[source!=j].mean(axis=0) for j in np.unique(source)])
    summary = {}
    for i,(left,right) in enumerate(PAIRS):
        b,h,_ = diff[:,i].mean(axis=0)
        upper = ci[-1,i]
        threshold = -.005 if i else 0
        changes = deletions[:,i]
        summary[left+"__"+right] = dict(brier=float(b),hit=float(h),ci=ci[1:3,i].tolist(),
            adjusted=ci[[0,-1],i].tolist(),passed=bool(upper<0 and h>=threshold),
            delete_file_ranges=np.array([changes.min(axis=0),changes.max(axis=0)])[:,:2].tolist(),
            delete_file_point_fail=int(((changes[:,0]>=0)|(changes[:,1]<threshold)).sum()))
    return summary


def score(repo,heads,named,anon,histories,train_ids):
    source,files,out = [],{},{}
    ids,words = set(),set()
    counts = dict(skipped=0,parallel=0,empty=0,seen_histories=0,seen_text_ids=0)
    for j,(name,digest,records) in enumerate(data(repo,"test")):
        files[name] = digest
        b,extra,keys,contents,info = batches(records)
        require(len(keys)==len(set(keys)) and ids.isdisjoint(keys),"duplicate test dialogue")
        ids.update(keys)
        words.update(contents)
        for key,value in info.items():
            counts[key] += value
        counts["seen_histories"] += sum(k in histories for k in contents)
        counts["seen_text_ids"] += sum(k in train_ids for k in keys)
        source.extend([j]*(len(keys)-info["empty"]))
        ordinary,automatic = [logits(v,heads,named,anon) for v in [b,extra]]
        for k,v in ordinary.items():
            out.setdefault(k,[]).append(metrics(b,extra,v,automatic[k],len(keys)))
    require(len(files)==COUNTS["test"],"test coverage")
    flat,summary = {},{}
    for k,values in out.items():
        a,b,c = zip(*values)
        flat[k] = np.vstack(a)
        total = np.sum(c,axis=0)
        summary[k] = record(flat[k],np.vstack(b),total)
    counts.update(dialogues=len(ids),unique_histories=len(words),scored=len(source),
                  steps=int(total[0]),positive=int(total[1]),no_earlier=int(total[8]))
    return dict(counts=counts,files=files,test_roster=root(sorted(ids)),summary=summary,
                contrasts=compare(flat,np.array(source)))


def run(repo,archive,folder):
    lock = json.loads((HERE/"frozen.json").read_bytes())
    named,anon,old = baseline(archive,folder)
    heads,histories,ids,report = learn(repo,named,anon,old)
    require(report==lock,"model or input drift")
    return dict(training=root(report),**score(repo,heads,named,anon,histories,ids))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
