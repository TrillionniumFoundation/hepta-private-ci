"""Owner-side exact paired audit of one frozen four-arm or progressive run.
No predictions, question text, answers, per-example IDs or seeds are exported.
Inputs are never imported as Python. Before accessing any labels, hash all
candidate files. Verify the same bytes again while consuming every stream.
"""
from collections import Counter,defaultdict
from contextlib import ExitStack
from functools import lru_cache
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import sys,json,math,re,os
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import meta_project as source

FIRST=('pulse','exact','bag','reset')
LATER=('pulse','g1','g2','g3','g4','fine')
HOPS=(1,2,3)
PULSE='9c921faab7f8a80435cc0859592e732b4cd630d7e0ad1ce0f35cecf80694ebfc'
BLIND='d7d7e1909bd55eeba90bf37e925afafe292e859760ab63476844e5f7eaa67875'
PAIRS='1eaa757b1606030b1d9fb5e5f6ae642292c3e75fff83a5a397373b0c292bfee1'
VAN='41643e0114149558471051a779642554143ad2d6e2280b48e18e415c33b95642'
SOURCE_PIN='6b9a344e5a0d2ce5881b57db2afdf3ebc7fbe9dfbaa2cd549280a7d5e994596a'
OWNER_PIN='c262e887440408e48b1667b90e089631afa2346d4d411b3d988a17f9fc6c9f93'
FIRST_PIN='381418ec4b05d2290e83dce918706c6eb22190b2b4dd2786e94f50f95a833191'
ROLE_BLOB='35a04f9ecd4a8b1e00805ec40eaea01d03dffb1e'

def need(x):
    if not x:raise ValueError('paired scoring mismatch')
def identity(data):return sha256(data).hexdigest()
def verified(path,pin):
    need(path.is_file() and not path.is_symlink())
    raw=path.read_bytes()
    need(identity(raw)==pin)
    return raw
def labels(base,owner,proj):
    receipt=json.loads(verified(owner/'receipt.json',OWNER_PIN))
    pins=json.loads(verified(owner/'projection_inputs.json',SOURCE_PIN))
    seed=(owner/'ordering.bin').read_bytes()
    need(source.commit(seed)==receipt['order_commitment'])
    need(identity(Path(source.__file__).read_bytes())==receipt['protocol'])
    inputs=verified(proj/'blind_questions.jsonl',BLIND).split(b'\n')
    need(inputs.pop()==b'' and len(inputs)==source.TOTAL)
    banks={}
    for h,n in enumerate(source.TEST,1):
        for s in ('vanilla','ntm'):
            name=f'{h}-hop/{s}/qa_test.txt'
            length,pin=pins[name]
            raw=verified(base/name,pin)
            need(len(raw)==length)
            data=raw.split(b'\n')
            if data[-1]==b'':data.pop()
            need(len(data)==n)
            banks[h,s]=data
    # Fresh decode of the approved input and target records independently
    # from meta_score. Share only the projection permutation and constants.
    for row,(h,s,j) in zip(inputs,source.order(seed),strict=True):
        item=banks[h,s][j].removesuffix(b'\r')
        need(item.count(b'\t')==1)
        text,answer=item.split(b'\t')
        q=json.loads(row)
        need(text==q.encode('utf8'))
        gold=frozenset(answer.decode('utf8').split('|'))
        need(len(gold)>0 and '' not in gold)
        yield h,s,q,gold

@lru_cache(maxsize=32768)
def fine(t):
    # film_roles.tokenize in ROLE_BLOB
    return tuple(re.findall(r'\[\]|[a-z0-9]+',t.lower()))
def lexicons(proj,pairs):
    old=set(verified(proj/'vanilla_train_templates.txt',VAN).decode('utf8').splitlines())
    seen=set()
    raw=verified(pairs,PAIRS)
    need(raw.count(b'\n')==329282)
    for b in raw.splitlines():
        v,n=json.loads(b)
        need(v in old and n.count('[]')==1)
        seen.add(fine(n))
    need(len(old)==521)
    return old,seen

def groups(h,s,q,lex):
    out=['all',s,f'{h}-hop',f'{h}-hop/{s}']
    if lex is not None:
        old,seen=lex
        need(q.count('[')==q.count(']')==1 and q.index('[')<q.index(']'))
        t=q.partition('[')[0]+'[]'+q.partition(']')[2]
        for part in ('old' if t in old else 'outside_old','seen' if fine(t) in seen else 'unseen'):
            out.extend((f'{s}/{part}',f'{h}-hop/{s}/{part}'))
    return out

class Count:
    def __init__(self):
        self.n=self.empty=self.exact=self.top1=self.hit=self.p=self.g=0
        self.terms=Counter()
    def add(self,val):
        tp,ps,gs,hit1,win=val
        self.n+=1
        self.empty+=ps==0
        self.exact+=win
        self.top1+=hit1
        self.p+=ps
        self.g+=gs
        self.hit+=tp
        self.terms[ps+gs]+=2*tp
    @property
    def macro(self):
        return sum((Fraction(k,d) for d,k in self.terms.items()),Fraction())/self.n if self.n else None
    def final(self):
        return dict(n=self.n,empty=self.empty,nonempty_wrong=self.n-self.empty-self.exact,
                    all_misses=self.n-self.exact,exact_set=self.exact,top1=self.top1,
                    macro_f1=float(self.macro)if self.n else None,
                    micro_f1=2*self.hit/(self.p+self.g)if self.n else None,
                    predicted_items=self.p,target_items=self.g,intersection=self.hit)
def evaluate(out,gold):
    need(type(out)is list and all(type(a)is str and a for a in out))
    p=frozenset(out)
    need(len(p)==len(out))
    return (len(gold&p),len(p),len(gold),bool(out) and out[0] in gold,p==gold),p

class Changes:
    def __init__(self):
        self.both=self.gains=self.losses=self.both_wrong=self.changed=0
    def add(self,prev,now,changed):
        self.changed+=changed
        if now and prev:self.both+=1
        elif now:self.gains+=1
        elif prev:self.losses+=1
        else:self.both_wrong+=1
    def final(self,a,b):
        need(self.both+self.gains+self.losses+self.both_wrong==a.n==b.n)
        need(self.both+self.losses==a.exact and self.both+self.gains==b.exact)
        return dict(gains=self.gains,losses=self.losses,net=self.gains-self.losses,
                    both_correct=self.both,both_wrong=self.both_wrong,changed_set=self.changed,
                    macro_f1_delta=float(b.macro-a.macro) if a.n else None)
def first_gates(scores):
    v=[];n=[]
    for h in HOPS:
        for s,arms in [('vanilla',['exact']),('ntm',FIRST[1:])]:
            k=f'{h}-hop/{s}'
            a=scores['pulse'][k]
            for arm in arms:
                b=scores[arm][k]
                need(a.n==b.n>0)
                ge=s=='vanilla'
                x=a.exact>=b.exact if ge else a.exact>b.exact
                y=a.macro>=b.macro if ge else a.macro>b.macro
                (v if ge else n).append(dict(hop=h,vs=arm,exact=x,macro_f1=y,both=x and y))
    return dict(vanilla_at_least_equal=v,ntm_strictly_better=n,passed=all(i['both'] for i in n+v))

def later_gates(scores,deltas):
    # Reject any inaccessible subgroup. An empty unseen panel cannot pass.
    def strict(h,suffix,ref):
        k=f'{h}-hop/ntm'+suffix
        a,b=scores['g4'][k],scores[ref][k]
        need(a.n==b.n)
        x=bool(a.n and a.exact>b.exact)
        y=bool(a.n and a.macro>b.macro)
        return dict(hop=h,n=a.n,vs=ref,exact=x,macro_f1=y,both=x and y)
    n=[strict(h,'','pulse')for h in HOPS]
    u=[strict(h,'/unseen','fine')for h in HOPS]
    progressive=[];remain=[]
    for prev,cur in zip(LATER[:4],LATER[1:5],strict=True):
        pair=deltas[prev,cur];orig=deltas['pulse',cur]
        progress=[pair[f'{h}-hop/ntm']for h in HOPS]
        net=sum(x.gains-x.losses for x in progress)
        no_loss=all(x.losses==0 for x in progress)
        progressive.append(dict(before=prev,after=cur,net=net,loss_free=no_loss,passed=no_loss and net>0))
        d=[orig[f'{h}-hop/vanilla'].losses for h in HOPS]
        remain.append(dict(arm=cur,vanilla_losses_by_hop=d,passed=not any(d)))
    return dict(vanilla_retention=remain,ntm_final=n,ntm_final_unseen=u,transitions=progressive,
                retention=all(m['passed']for m in remain),retention_final=remain[-1]['passed'],
                transfer_all=all(m['both']for m in n),transfer_unseen=all(m['both']for m in u),
                transfer=all(m['both']for m in n+u),progress=all(m['passed']for m in progressive))
def controls():
    a,b=Count(),Count();d=Changes()
    for x,y,target in [(['X'],[],{'X'}),(['X'],['Y'],{'Y'}),([],['B'],{'A','B'}),(['C'],['C'],{'C'})]:
        u,ua=evaluate(x,target);v,va=evaluate(y,target)
        a.add(u);b.add(v);d.add(u[-1],v[-1],ua!=va)
    c=d.final(a,b)
    need(a.macro==Fraction(1,2) and b.macro==Fraction(2,3) and c['gains']==c['losses']==1 and c['net']==0)
    need(fine('[]Foo_text')==('[]','foo','text'))
    groups_seen=groups(3,'ntm','[a] Foo',({'[] Foo'},{('[]','foo')}))
    need('3-hop/ntm/old' in groups_seen and 'ntm/seen' in groups_seen)
    try:evaluate(['A','A'],{'A'})
    except ValueError:pass
    else:raise ValueError('duplicate')
    f={arm:defaultdict(Count) for arm in LATER}
    move={(a,b):defaultdict(Changes) for a in LATER for b in LATER}
    for h in HOPS:
        for arm in LATER:
            f[arm][f'{h}-hop/ntm'].add((0,0,1,False,False))
    z=later_gates(f,move)
    need(not z['transfer'] and not z['transfer_unseen'] and not z['progress'] and z['retention'])
    return dict(controlled_scores=True,duplicate_denied=True,empty_unseen_and_equal_denied=True)
def paired(source_root,owner,proj,seal,original,extra=None,pairs=None):
    adapt=extra is not None
    names=LATER if adapt else FIRST
    raw=seal.read_bytes()
    if not adapt:need(identity(raw)==FIRST_PIN)
    evidence=json.loads(raw)
    pins=evidence['sha']
    need(set(pins)==set(names) and pins['pulse']==PULSE)
    need(re.fullmatch('[0-9a-f]{64}',evidence['program'])is not None)
    files={a:(original if not adapt or a=='pulse' else extra)/(a+'.jsonl')for a in names}
    for a in names:verified(files[a],pins[a])
    lex=lexicons(proj,pairs) if adapt else None
    scores={a:defaultdict(Count)for a in names}
    diffs=([(a,'pulse')for a in FIRST[1:]] if not adapt else
           [('pulse',a)for a in LATER[1:]]+list(zip(LATER[1:4],LATER[2:5],strict=True))+[('fine','g4')])
    deltas={p:defaultdict(Changes)for p in diffs}
    with ExitStack()as stack:
        live={a:stack.enter_context(files[a].open('rb'))for a in names}
        dig={a:sha256()for a in names}
        for h,s,q,gold in labels(source_root,owner,proj):
            keys=groups(h,s,q,lex)
            out={}
            for a in names:
                b=live[a].readline();dig[a].update(b)
                m,p=evaluate(json.loads(b.decode('utf8')),gold)
                out[a]=(m[-1],p)
                for k in keys:scores[a][k].add(m)
            for p in diffs:
                prev,u=out[p[0]];now,v=out[p[1]]
                for k in keys:deltas[p][k].add(prev,now,u!=v)
        for a in names:
            need(not live[a].read(1)and dig[a].hexdigest()==pins[a]and scores[a]['all'].n==source.TOTAL)
    if adapt:
        for s in ('vanilla','ntm'):
            for h in HOPS:
                for cat in ('old','outside_old','seen','unseen'):
                    k=f'{h}-hop/{s}/{cat}'
                    for a in names:scores[a][k]
                    for p in diffs:deltas[p][k]
        gate=later_gates(scores,deltas)
    else:gate=first_gates(scores)
    summary={a:{k:x.final() for k,x in sorted(g.items())}for a,g in scores.items()}
    change={a+'_to_'+b:{k:x.final(scores[a][k],scores[b][k])for k,x in sorted(ds.items())}
            for (a,b),ds in deltas.items()}
    # Check all first-round metrics against the locked independent scorer.
    for a in (('pulse',)if adapt else FIRST):
        report=json.loads((HERE/('meta_'+a+'.json')).read_bytes())
        need(report['predictions_sha256']==pins[a])
        for k,v in report['counts'].items():
            for t,x in v.items():
                if t=='macro_f1_sum':continue
                obs=summary[a][k][t]
                need(math.isclose(x,obs,rel_tol=0,abs_tol=1e-11)if type(x)is float else x==obs)
    return dict(score_sha256=identity(Path(__file__).read_bytes()),source_pin=SOURCE_PIN,
                receipt_pin=OWNER_PIN,questions=BLIND,seals=evidence,seals_sha256=identity(raw),
                pairs=PAIRS if adapt else None,tokenizer_blob=ROLE_BLOB if adapt else None,
                mode='progress' if adapt else 'initial',locked_base_reconciled=True,
                gates=gate,counts=summary,changes=change)
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:result=controls()
    else:
        need(len(sys.argv)in(6,8))
        result=paired(*map(Path,sys.argv[1:]))
    print(json.dumps(result,sort_keys=True,indent=2))
