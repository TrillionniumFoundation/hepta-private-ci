"""Posterior finite-data information bounds. Not a policy. No learned prediction sees these counts."""
from collections import Counter,defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pizza_sem_judge import bind,sha,data,require,VALUES
def frontier(records):
    # Each option is a single admissible role shared by all members of an observation group.
    A=len(records)
    options=[]
    for truth,choices in records:
        c=max((truth[k]for k in choices),default=0)
        errors=sum(truth.values())-c
        if c>0:options.append((c,errors))
    bound=sum(h for h,b in options)
    dp=[None]*65
    dp[0]=0
    for h,b in options:
        for budget in range(64,b-1,-1):
            if dp[budget-b]is not None:
                v=dp[budget-b]+h
                if dp[budget]is None or dp[budget]<v:dp[budget]=v
    return dict(groups=A,unrestricted_max_correct=bound,max_correct_by_wrong_budget={
        str(b):max(v for v in dp[:b+1]if v is not None)for b in (0,1,4,8,16,32,64)})
def main(d):
    rows,pred,seal=bind(d)
    result={}
    for region in ('all','paraphrase','twin'):
        axes={}
        for key in ('focus','origin_focus','command','origin_command'):
            hist=defaultdict(Counter)
            proposals={}
            for i,(x,s,y,sector,kind,g)in enumerate(rows):
                if region!='all'and sector!=region:continue
                address=(s if key.startswith('origin')else '',x['focus'],x['text']if key.endswith('command')else '')
                hist[address][VALUES[y[0]]]+=1
                if key.endswith('command'):
                    candidate=(set(pred['bank'][i]),{pred['proposals']['edited'][i]}-{0})
                    if address in proposals:require(proposals[address]==candidate)
                    proposals[address]=candidate
            axes[key]=frontier([(t,set(VALUES.values()))for t in hist.values()])
            if key.endswith('command'):
                for j,name in enumerate(('bank','edited')):
                    axes[key+'_'+name]=frontier([(t,proposals[a][j])for a,t in hist.items()])
        result[region]=axes
    return dict(status='posterior information bound with arbitrary role labels, fixed legal candidates where indicated',
        logic=sha(Path(__file__).read_bytes()),aggregates=result)
if __name__=='__main__':
    d=Path(sys.argv[1]);obj=main(d)
    b=data(obj)
    with (d/'pizza_sem_limits.json').open('xb')as f:f.write(b)
    print(sha(b))
    for section,terms in obj['aggregates'].items():
        for k,v in terms.items():print(section,k,v['groups'],v['unrestricted_max_correct'],v['max_correct_by_wrong_budget']['0'])
