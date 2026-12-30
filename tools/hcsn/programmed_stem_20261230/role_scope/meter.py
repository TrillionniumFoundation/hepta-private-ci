"""Post hoc structural-distance variant, with an identity clock for differential testing."""
from pathlib import Path
from random import Random
from collections import defaultdict,Counter
from itertools import product,accumulate
import hashlib,json,sys,tempfile
from scope import route,proper,op,suffix,run,independent,FIELD,GROUPS,BE,side_weight,np,Frame,HERE
from run_scope import evaluate,generate,original,address,generations,LOCK,hashes
from panels import NAMES,VERBS,rows

EXTRA=HERE/'METER_LOCK.json'
WORDS=('briefly discreetly thoroughly cheerfully politely sincerely tirelessly genuinely deliberately '
       'responsibly remarkably diligently thoughtfully quietly repeatedly actively patiently calmly occasionally '
       'frequently individually jointly closely enthusiastically subtly attentively courteously respectfully '
       'openly silently cautiously steadily appreciatively privately generously impartially candidly').split()


def step_counts(obj,column,view,identity):
    flags=[identity or proper(obj.w[k]) or op(x)!='word' or suffix(x)!='word'
           or x in BE or x in ('by','that','with',',',':') or view.active(x)>=0 for k,x in enumerate(obj.l)]
    return [0,*accumulate(map(int,flags))]


def scan(f,view,identity):
    obj=f.obj
    strength=np.zeros(len(f.profile.base))
    if not f.query:return strength
    _,column,role,anchors=f.query
    t=step_counts(obj,column,view,identity)
    for i,token in enumerate(obj.l):
        if view.active(token)!=column:continue
        sentence=obj.s[i]
        index=[j for j,s in enumerate(obj.s) if s==sentence]
        before=[j for j in index if j<i]
        after=[j for j in index if j>i]
        pre=[op(obj.l[k]) for k in before]
        end=[suffix(obj.l[k]) for k in after]
        by=next((k for k in after if obj.l[k]=='by' and t[k]-t[i]<=4),None)
        passive=by is not None and any(obj.l[k] in BE and t[i]-t[k]<=4 for k in before)
        pivot=by if passive else i
        east=FIELD['role_to_side'][int(passive)][role]
        known={k for k in index if obj.r[k] in anchors and abs(t[k]-t[i])<=12 and
               (k<i if east else k>pivot)}
        if not known:continue
        if run('context',pre)!=0 or run('suffix',end)!=0:continue
        for j,((a,b),_) in enumerate(obj.parts):
            if obj.s[a]!=sentence or not (b<=i or a>pivot) or int(a>pivot)!=east:continue
            if any(obj.r[k] in anchors or view.active(obj.l[k])==column for k in range(a,b)):continue
            d=t[a]-t[pivot+1] if east else t[i]-t[b]
            if d>=8:continue
            def symbol(k,left):
                x=obj.l[k]
                if x in GROUPS['connect']:return 'conjunction'
                if left and x in GROUPS['companion']:return 'with'
                if left and x=='that':return 'reset'
                if proper(obj.w[k]):
                    matched=(k in known) if bool(east)==left else a<=k<b
                    return 'match' if matched else 'other'
                if not left and (x in (',',':') or view.active(x)==column):return 'stop'
                return 'word'
            u=[symbol(k,True) for k in before]
            v=[symbol(k,False) for k in after if k>pivot]
            gate=run('subject',u)==1 and run('complement',v)==1
            assert independent(pre,end,u,v)==gate
            if gate:
                strength[j]=max(strength[j],1.5+2.5*side_weight(d,'flow'))
    return strength


def extend(seed):
    rng=Random(seed)
    for (verb,key),n,j in product(VERBS,(8,16,32,64),range(16)):
        actors=rng.choice(NAMES)
        a,b,c,d=actors
        mid=' '.join(rng.choice(WORDS) for _ in range(n))
        tag,positive,clause=rows(verb,key,actors,mid)[j]
        q=rng.choice((f'Who did {a} {verb}?',f'Who was {key} by {a}?'))
        for case in ('isolated','contrast'):
            target=c if positive else b if case=='contrast' else None
            prefix=(f'{b} {key} {a}. ' if positive else f'{a} {key} {b}. ') if case=='contrast' else ''
            yield dict(panel=case,text=prefix+clause,q=q,key=key,target=target,label=tag,length=n)


def assess(cases,views):
    totals=defaultdict(lambda:defaultdict(Counter))
    diagnostics={}
    cnt=0
    for item in cases:
        key,t,q,y,panel=[item[s] for s in ('key','text','q','target','panel')]
        if key not in views:views[key]=generations(key)[-1]
        v=views[key]
        answers,_,f=evaluate(t,q,v)
        candidate=address(t,y)
        assert not f.empty
        base=np.array(f.profile.base)
        ts=scan(f,v,True)
        prior=route(f,v)[0]['scope']
        assert np.array_equal(ts,prior)
        cnt+=1
        semantic=scan(f,v,False)
        answers['meter']=f.select(base+semantic)
        answers['meter_constant']=f.select(base+4*(semantic>0))
        js=list(map(int,np.flatnonzero(semantic)))
        eligible={f.title(f.obj.span[j]) for j in js}
        answers['meter_strict']=(-1,-1) if len(eligible)!=1 else f.obj.span[
            max(js,key=lambda j:(base[j]+semantic[j],-j))]
        labels=[panel]
        if 'length' in item:labels+=[panel+'_'+str(item['length'])]
        for name in ('four_static','scope','strict','meter','meter_constant','meter_strict'):
            p=answers[name]
            ref=answers['strict' if name=='meter_strict' else 'scope']
            for label in labels:
                totals[label][name].update(n=1,hit=int(p==candidate),reject=int(p==(-1,-1)),
                    gain=int(p==candidate and ref!=candidate),loss=int(p!=candidate and ref==candidate))
        focus='meter_strict' if panel in ('alone','isolated') else 'meter'
        if answers[focus]!=candidate and panel not in diagnostics:
            diagnostics[panel]=dict(text=t,q=q,wanted=y,got=f.title(answers[focus]))
    return dict(equal_vectors=cnt,totals=totals,failures=diagnostics)


def main():
    assert hashes()==json.loads(LOCK.read_bytes())
    tempfile.tempdir=str(HERE)
    versions={k:hashlib.sha256((HERE/k).read_bytes()).hexdigest() for k in ('meter.py','METER_ZH.md','LOCK.json')}
    if sys.argv[1]=='freeze':
        with EXTRA.open('x') as f:f.write(json.dumps(versions,sort_keys=True,indent=1)+'\n')
        return
    assert json.loads(EXTRA.read_bytes())==versions
    digest=hashlib.sha256(EXTRA.read_bytes()).digest()
    ss=int.from_bytes(digest[:7],'big')
    baseline=int.from_bytes(hashlib.sha256(LOCK.read_bytes()).digest()[:7],'big')
    views={}
    report=dict(lock=digest.hex(),seed=ss,old=assess(original(),views),
        replay=assess(generate(baseline),views),long=assess(extend(ss),views))
    with Path(sys.argv[1]).open('x') as out:out.write(json.dumps(report,indent=1,sort_keys=True)+'\n')


if __name__=='__main__':
    assert __debug__
    main()
