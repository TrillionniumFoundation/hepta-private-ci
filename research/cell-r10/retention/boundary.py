"""What could aggregate statistics support without new information?"""
import math,json
from pathlib import Path
from collections import Counter
from verify import batches,replay

def cp(n,e,alpha):
    # One-sided upper Clopper-Pearson, finite sums, only for hypothetical fixed iid tests.
    if e==n:
        return 1.
    def cdf(p):
        return math.fsum(math.exp(math.lgamma(n+1)-math.lgamma(k+1)-math.lgamma(n-k+1)+
                                  k*math.log(p)+(n-k)*math.log1p(-p))for k in range(e+1))
    lo,hi=0.,1.
    for _ in range(54):
        p=(lo+hi)/2
        if p==1.:break
        if cdf(p)>alpha:lo=p
        else:hi=p
    return hi

def compute(path):
    data=replay(path,False)
    main=next(x for x in data['policies']if x['policy']=='llm')
    cs,labels,ranks,obs,auto,paid=batches(path)
    denied=[i for i in paid if not obs[i][1]&8]
    violations=main['violating_counts']
    assert len(violations)==1
    hurt=labels.index(next(iter(violations)))
    a=sum(obs[i][0]==hurt for i in auto)
    d=sum(obs[i][0]==hurt for i in denied)
    assert a+d==4
    free=248-main['missed']
    # Conditional on stratum counts, reopen k non-semantic and free-k semantic rejections.
    def avoid(n,t,k):
        return math.comb(n-t,k)/math.comb(n,k)
    probabilities=[1-avoid(len(auto),a,k)*avoid(len(denied),d,free-k)for k in range(free+1)]
    cap=Counter(obs[i][0]for i in range(len(obs)))
    miss=Counter(obs[i][0]for i in list(auto)+denied)
    floor=sum(max(0,miss[j]-cap[j]//10)for j in range(150))
    assert floor==1
    return {
        'minimum_oracle_restores':floor,'adversarially_safe_unknown_slack':free,
        'auto_denials':len(auto),'paid_denials':len(denied),
        'hurt_class_auto':a,'hurt_class_paid':d,
        'best_blind_reopen_probability':max(probabilities),
        'best_blind_auto_count':probabilities.index(max(probabilities)),
        'iid_only_upper_unknown_95':cp(1000,main['missed'],.05),
        'iid_only_upper_30_zero_bonferroni':cp(30,0,.05/150),
        'iid_only_upper_30_three_bonferroni':cp(30,3,.05/150),
        'iid_only_n_zero_bonferroni':math.ceil(math.log(.05/150)/math.log(.9))}
if __name__=='__main__':
    print(json.dumps(compute(Path(__file__).resolve().parent),indent=2))
