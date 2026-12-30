"""Post hoc break-even analysis. Only frozen aggregate counts, no per-trial labels."""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction as F
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from signed_prefix import S,R,BETA,risk_test,rank_plan,screen,require,compare
PIN='12c6667652b7c57460ac40d487d42518247e892d01080df475665d1d451ac1f1'
ZERO=(0,)*8
def plan(x,fees=ZERO):return rank_plan(x[0],[x[1]],[1],fees)
def bounded(before,after):
    # Exact integer fee threshold when only the final fee changes.
    lo=-2*S
    hi=2*S
    while hi-lo>1:
        m=(lo+hi)//2
        if risk_test(before,after,F(m,S))>0:lo=m
        else:hi=m
    require(risk_test(before,after,F(lo,S))>0 and risk_test(before,after,F(hi,S))<=0,'not adjacent')
    return [lo,hi,risk_test(before,after,F(hi,S)),lo>=int(R*S)]
def count(d,arm,metric,g='all'):
    a=d['arms'][arm][g]
    return a['n'],a[metric]
def weighted(d,k,m,L):
    n,x=count(d,k,m,'old')
    u,y=count(d,k,m,'additional')
    require(n+u==384 and x+y==count(d,k,m)[1],'partition')
    return plan((L*n+u,L*x+y))
def crossover(d,m):
    arms=('guard4','open4')
    diffs=[count(d,arms[0],m,t)[1]-count(d,arms[1],m,t)[1]for t in ('old','additional')]
    ratio=F(-diffs[1],diffs[0])
    require(diffs[0]>0 and ratio.denominator==1,'tradeoff')
    b=int(ratio)
    trials=[]
    for L in (1,b-1,b,b+1,20):
        new,old=[weighted(d,k,m,L)for k in arms]
        x=compare(old,new)['sign']
        require(x==int(L>b)-int(L<b),'analytic threshold')
        trials.append([L,x,bounded(old,new)])
    return dict(gap=diffs,cross=b,examples=trials)
def prices(d,m):
    labels=['parent','guard1','guard2','guard3','guard4','open4','raw4','fullpath']
    plans=[plan(count(d,k,m))for k in labels]
    comp={}
    for i,j in [(0,4),(4,5),(6,4),(5,7),(0,1),(1,2),(2,3),(3,4)]:
        comp[labels[j]+'_vs_'+labels[i]]=bounded(plans[i],plans[j])
    prior=d['comparisons']['guard4_vs_parent']['all'][m]
    old,final,repaired,lost=prior
    require(old+repaired-lost==final and lost>0 and repaired>0,'signed')
    table=[]
    # Sensitivity only: each added generation pays one fee in slots 4..7.
    for tick in [0,S//200,S//100,S//50,int(R*S)]:
        p=[plan(count(d,k,m),tuple([0]*4+[tick]*j+[0]*(4-j)))for j,k in enumerate(labels[:5])]
        c=screen(p)
        table.append([tick,[labels[i]for i in c['survivors']]])
    return dict(old_vs_additional=crossover(d,m),paired=prior,thresholds=comp,fees=table)
def main(path):
    data=path.read_bytes()
    require(sha256(data).hexdigest()==PIN,'third scores')
    d=json.loads(data)
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),inputs=PIN,
                scale=S,maximum_fee=int(R*S),beta=[BETA.numerator,BETA.denominator],
                results={m:prices(d,m) for m in ('exact','joint')})
if __name__=='__main__':print(json.dumps(main(Path(sys.argv[1])),indent=1,sort_keys=True))
