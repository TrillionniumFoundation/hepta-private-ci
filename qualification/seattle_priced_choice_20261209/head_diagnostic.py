"""Diagnose the existing county router under its original information and price."""
from collections import Counter
from fractions import Fraction
from functools import reduce
from math import gcd
import json
from pathlib import Path
from platform import python_version
import sys
import numpy as np

corpus_dir, output = map(Path, sys.argv[1:])
sys.path.insert(0, str(corpus_dir.resolve()))
from county import CountyCorpus, profile, read

def table(corpus, fold, report):
    cases, observations = profile(corpus,fold)
    x = np.asarray([observations[c["id"]]["features"] for c in cases],dtype=np.float64)
    x = (x-np.asarray(report["mean"]))/np.asarray(report["scale"])
    x = np.column_stack((x,np.ones(len(x))))
    y = np.asarray([corpus.gold(c)!=observations[c["id"]]["stop"] for c in cases],dtype=np.int64)
    unresolved = np.asarray([observations[c["id"]]["unresolved"] for c in cases])
    return cases,x,y,unresolved

def evaluate(x,y,open_cases,coefficients):
    scores=x@coefficients
    reads=open_cases & (scores>0.2)
    correct=reads | (y==0)
    return {"raw_mse":float(np.mean((scores-y)**2)), "max_abs_mse_gradient":float(np.max(np.abs(2*x.T@(scores-y)/len(y)))),
            "reads":int(reads.sum()),"correct":int(correct.sum()),"utility":float(np.mean(correct-0.2*reads))},scores,reads

def curvature_witness(corpus):
    training=[corpus.amount[c[k]] for c in corpus.cases if c["fold"]=="train" for k in ("first","second")]
    unique=sorted(set(training)); grid=reduce(gcd,[b-a for a,b in zip(unique,unique[1:])])
    all_counts=Counter(training);best=Fraction(0);out={};n=nonzero=0
    for lower in sorted({value//400*400 for value in training}):
        upper=lower+399
        support={v:cnt for v,cnt in all_counts.items() if lower<=v<=upper}
        size=sum(support.values())
        if size<20:continue
        for x in sorted(support):
            ticks=[x-grid,x,x+grid]
            if not all(v in support and lower<v<upper for v in ticks):continue
            if not (2*ticks[-1]<lower+upper or 2*ticks[0]>lower+upper):continue
            for higher in (False,True):
                for first_on_tie in (False,True):
                    stop_first=(2*x>lower+upper)==higher
                    def known_wins(v,hidden):
                        return first_on_tie if v==hidden else (v>hidden)==higher
                    masses=[sum(cnt for h,cnt in support.items() if known_wins(v,h)!=stop_first) for v in ticks]
                    values=[Fraction(k,size) for k in masses]
                    second=values[0]-2*values[1]+values[2]
                    n+=1;nonzero+=second!=0
                    if abs(second)>best:
                        best=abs(second)
                        out={"ticks":ticks,"training_bin":[lower,upper],"bin_sample_size":size,"direction":"higher" if higher else "lower",
                             "known_object_first_on_tie":first_on_tie,"stopping_object":"first" if stop_first else "second",
                             "wrong_mass_at_ticks":masses,"d2":str(second),"sup_error_lower_bound":str(best/4),
                             "sup_error_lower_bound_decimal":float(best/4)}
    return {"lattice_spacing":grid,"n_triple_direction_tie_tests":n,"nonzero_d2_count":nonzero,"maximum_witness":out}

def main():
    corpus=CountyCorpus();head=read(corpus_dir/"training-router.json");original=read(corpus_dir/"observed-decisions.json")
    train,x,y,unknown=table(corpus,"train",head);test,z,w,miss=table(corpus,"test",head)
    original_coef=np.r_[np.asarray(head["weights"])[:,0],head["bias"]]
    opt,residual,rank,singular=np.linalg.lstsq(x,y,rcond=None)
    assert len(train)==147 and len(test)==143 and rank==x.shape[1] and residual.size==1
    results={};predictions={}
    for name,coef in (("frozen_120",original_coef),("exact_training_ols",opt)):
        results[name]={};predictions[name]={}
        for part,features,targets,ambig in (("train",x,y,unknown),("test",z,w,miss)):
            panel,scores,reads=evaluate(features,targets,ambig,coef)
            results[name][part]=panel;predictions[name][part]=(scores,reads)
    for c,r in zip(test,predictions["frozen_120"]["test"][1]):
        assert bool(r)==original["learned"][c["id"]]["read"]
    diffs={}
    for part in ("train","test"):
        orig,refined=predictions["frozen_120"][part],predictions["exact_training_ols"][part]
        diffs[part]={"read_decisions_changed":int(np.sum(orig[1]!=refined[1])),
                     "score_rmse":float(np.sqrt(np.mean((orig[0]-refined[0])**2))),
                     "max_abs_score_difference":float(np.max(np.abs(orig[0]-refined[0])))}
    out={"kind":"retrospective, county archive only, independent linear algebra diagnostic","python":python_version(),"numpy":np.__version__,
         "same_objective":True,"same_features":True,"design_rank":int(rank),"design_singular_values":singular.tolist(),
         "ols_coefficients_with_intercept_last":opt.tolist(),"actual_frozen_coefficients":original_coef.tolist(),"panels":results,
         "differences":diffs,"curvature":curvature_witness(corpus)}
    output.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
