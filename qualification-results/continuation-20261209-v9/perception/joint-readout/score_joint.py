"""Score an opened cohort after both ordinary and compiled joint predictions are externally frozen."""
import collections,hashlib,json,math,pathlib,statistics,sys
from fractions import Fraction
from pathlib import Path
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=Path(sys.argv[1]);old,train,val,held,features=map(Path,sys.argv[2:7]);bs,js=sys.argv[7:]
prpath=old/'CONFIRMATION-SEALED.json';jpath=p/'JOINT-CONFIRMATION.json'
assert sha(prpath)==bs and sha(jpath)==js
base=read(prpath);joint=read(jpath);owner=read(held);tr=read(train);valid=read(val);docs=read(features)
assert set(base)==set(joint)==set(owner)
for cut in (tr,valid):
 assert set((x['label'],x['group']) for x in cut.values()).isdisjoint({(x['label'],x['group']) for x in owner.values()})
pred={k:{**v,'joint':{'code':joint[k]['code'],'probs':joint[k]['probs']}} for k,v in base.items()}
def scores_for(arm):
    by=collections.defaultdict(list);brier=[];nll=[];bins=collections.defaultdict(list)
    for key,rec in owner.items():
        y=rec['label'];v=pred[key][arm];ok=int(v['code']==y);by[(y,rec['group'])].append(ok)
        probs=v['probs'];assert abs(sum(probs)-1)<1e-10
        brier.append(sum((x-int(i==y))**2 for i,x in enumerate(probs)));nll.append(-math.log(max(1e-300,probs[y])))
        amplitude=probs[v['code']];bins[min(9,int(10*amplitude))].append((ok,amplitude))
    rates={k:Fraction(sum(v),len(v)) for k,v in by.items()};cr={c:statistics.mean(r for (y,g),r in rates.items() if c==y) for c in range(4)}
    return dict(n=len(owner),correct=sum(map(sum,by.values())),class_micro={c:[sum(sum(v) for (y,g),v in by.items() if y==c),sum(len(v) for (y,g),v in by.items() if y==c)] for c in range(4)},class_group_macro={c:float(x) for c,x in cr.items()},
       macro=float(statistics.mean(cr.values())),brier=statistics.mean(brier),nll=statistics.mean(nll),ece=sum(abs(sum(o-v for o,v in vals)) for vals in bins.values())/len(owner)),rates
summary={};rates={}
for arm in next(iter(pred.values())):summary[arm],rates[arm]=scores_for(arm)
def paired(a,b):
    diff=[v-rates[b][g] for g,v in rates[a].items()];w=sum(v>0 for v in diff);l=sum(v<0 for v in diff);n=w+l
    prob=Fraction(sum(math.comb(n,j) for j in range(w,n+1)),2**n)
    decline=any(summary[a]['class_group_macro'][c]<summary[b]['class_group_macro'][c] for c in range(4))
    return dict(w=w,l=l,t=len(diff)-n,one_sided_p=str(prob),class_decline=decline,pass_gate=not decline and prob<=Fraction(1,20))
model=read(p/'JOINT-MODEL.json');same=sum(r['original_bayes']==r['code'] for r in joint.values())
checks={k:paired('joint',k) for k in rates if k!='joint'};matrix=collections.Counter((joint[k]['code'],joint[k]['original_bayes']) for k in owner if joint[k]['code']!=joint[k]['original_bayes'])
out=dict(seals=[bs,js],corpus_files=len(docs),train=len(tr),validation=len(valid),confirm=len(owner),groups=len(rates['joint']),summary=summary,paired_joint=checks,identical_to_ordinary_bits=same,floating_readout_disagreements={str(k):v for k,v in matrix.items()},source='owners verified separately',proof=model['proof'],packet=model['packet'],bytes=model['bytes'],stress=model['stress'],originals_checked=model['checked'])
(p/'VERIFIED-SCORES.json').open('x').write(json.dumps(out,sort_keys=True,indent=2)+'\n');print(json.dumps(out,sort_keys=True))

