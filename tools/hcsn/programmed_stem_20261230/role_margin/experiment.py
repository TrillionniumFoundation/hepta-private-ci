"""Freeze first, then run the synthetic factorial and drift panels."""
import hashlib,json,sys,tempfile,random
from collections import Counter,defaultdict
from itertools import product
from fractions import Fraction as F
from pathlib import Path
from model import Frame,g,generations,HERE,CHANNELS
from editor import Profile,Q,edit,feasible,inequalities
from cases import DEV,HELD,parts,held,drift,ambiguous
FILES=['editor.py','model.py','cases.py','experiment.py','PROTOCOL_ZH.md',
 '../role_growth/grow.py','../hia_theta.py','../span_relation/roles.py','../span_relation/FIELD.json',
 '../span_relation/fill.py','../span_cell/run.py','../span_cell/BASIS.json','../span_cell/reader.py','../span_norm/matched.py']
LOCK=HERE/'LOCK.json'
MODES=('real','float','q32','q16')
MAPPINGS={'scalar':(0,0,0,0),'neg_only':(0,1,0,0),'merged':(0,1,1,1),'separate':(0,1,2,3)}
PAD=4


def hashes():
    return {name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def demand(frames,targets,groups,origin,pad=PAD):
    items=[(f.profile.grouped(groups),f.target(y)) for f,y in zip(frames,targets,strict=True)]
    answer=edit(items,[origin]*(max(groups)+1),pad)
    if answer is None:return None
    expanded=tuple(answer[i] for i in groups)
    for frame,target in zip(frames,targets,strict=True):
        for mode in MODES if pad>=4 else ('real',):
            assert frame.title(frame.answer(expanded,mode))==target
    return expanded


def development():
    panel=generations('praised')
    assert [v.rows[0][2] for v in panel]==[25823,31943,9799]
    frames=[]
    targets=[]
    logs=[]
    for col,(first,second,target) in enumerate(parts('praised',DEV)):
        doc=first+' '+second
        f=Frame(doc,'Who did Miro praise?',panel[-1])
        i=f.target('Alba');j=f.target('Dara')
        p=f.profile
        assert tuple(i for i,s in enumerate(p.strength) if s)==(j,)
        assert p.channel[j]==col and p.strength[j]==4 and i<j
        assert max(range(len(p.base)),key=p.base.__getitem__)==i
        threshold=(F(p.base[i])-F(p.base[j]))*Q/4
        logs.append(dict(doc=doc,target=target,channel=CHANNELS[col],
            first_Dara=int(threshold//1)+1,exact_crossing=str(threshold),current=frame_text(f,(9799,)*4)))
        frames.append(f)
        targets.append(target)
    methods={k:demand(frames,targets,v,31943) for k,v in MAPPINGS.items()}
    pair_tests={}
    for i in range(1,4):
        sub=[frames[0],frames[i]]
        want=[targets[0],targets[i]]
        pair_tests[CHANNELS[i]]={key:demand(sub,want,groups,31943) for key,groups in MAPPINGS.items()}
    plans={}
    for choice in product(('Alba','Dara'),repeat=4):
        name=''.join(str(int(s=='Dara')) for s in choice)
        weights=demand(frames,choice,MAPPINGS['separate'],31943)
        assert weights is not None
        plans[name]=weights
    assert methods['scalar'] is None and methods['neg_only'] is None
    assert methods['merged'] and methods['separate']
    protected=[(f.profile,f.target(target)) for f,target in zip(frames,targets)]
    incompatible=protected+[(frames[0].profile,frames[0].target('Alba'))]
    assert edit(incompatible,(31943,)*4) is None
    return dict(examples=logs,weights=methods,pair_tests=pair_tests,independent=plans,
        contradictory_offered=False,original_clock=[v.rows[0][2] for v in panel])


def frame_text(f,gs):return f.title(f.answer(gs))


def synthetic_solver_check():
    # Compare the monotone propagation primitive with an independent tiny integer grid.
    rng=random.Random(731902)
    counts=Counter()
    for _ in range(500):
        n=rng.randint(1,3)
        lines=tuple((rng.randrange(n),rng.randrange(n),rng.randrange(6),rng.randrange(6),
                     rng.randint(-9,10)) for _ in range(rng.randint(1,7)))
        region=[(rng.randint(0,2),rng.randint(3,6)) for _ in range(n)]
        got=feasible(lines,region)
        all_ok=[x for x in product(*(range(a,b+1) for a,b in region)) if
            all(a*x[i]-b*x[j]>=h for i,j,a,b,h in lines)]
        assert got==(min(all_ok) if all_ok else None)
        if all_ok:assert all(all(x<=y for x,y in zip(got,w)) for w in all_ok)
        counts['possible' if all_ok else 'impossible']+=1
    tie=Profile((0.,0.),(0.,1.),(0,0))
    assert edit([(tie,0)],(Q,))==(0,)
    assert edit([(tie,1)],(0,))==(1,)
    exact=Profile((0.,0.),(1.,1.),(0,0))
    assert edit([(exact,1)],(Q,)) is None
    near=Profile((0.,1/(4*Q)),(0.,0.),(0,0))
    zero=(0,)
    answer={m:near.winner(zero,m) for m in MODES}
    assert answer==dict(real=1,float=1,q32=0,q16=0)
    assert edit([(near,1)],(Q,),4) is None
    # Product retained vs final nearest-even output rounding.
    late=Profile((0.,0.),(0.,1/Q),(0,0))
    ans={m:late.winner((Q//2,),m) for m in MODES}
    assert ans==dict(real=1,float=1,q32=1,q16=0)
    return dict(random_grid=counts,earlier_tie=0,first_tick_for_later=1,prior_loss=answer,product_loss=ans)


def positive_clock():
    t=g.ThetaMemory(backend='hia')
    for _ in range(2):v=t.step(.5,dt=.27)
    return int(g.np.rint(min(1.,2*float(v))*Q))


def arms(f,view,methods,local,quant):
    if f.empty:return {key:(-1,-1) for key in ('parent','global','event','flat','mask',
        'only_negation','two','four','direct_rule','strict_rule')}
    k=f.index
    code=view.weights.get(k,0)
    vectors=dict(parent=(0,)*4,global_=(code,)*4,event=(local,)*4,flat=(Q,)*4,
        mask=(Q,0,0,0),only_negation=(local,0,local,local),
        two=methods['merged'],four=methods['separate'])
    answers={}
    for arm,gs in vectors.items():
        key='global' if arm=='global_' else arm
        got={mode:f.answer(gs,mode) for mode in MODES}
        answers[key]=got['float']
        for mode in MODES:quant[key][mode]+=int(got[mode]!=got['real'])
        quant[key]['observed']+=1
    answers['direct_rule']=f.rule()
    answers['strict_rule']=f.rule(strict=True)
    return answers


def panel(methods):
    local=positive_clock()
    sources={}
    sums=defaultdict(lambda:defaultdict(Counter))
    quant=defaultdict(Counter)
    witnesses={}
    for stem,past in HELD:
        stage=generations(past)
        view=stage[-1]
        sources[past]=[v.rows for v in stage]
        examples=[]
        for _,j,o,w,text,q,y in held(past,stem):
            groups=['template',CHANNELS[j],f'form_{w}',f'order_{o}','held_'+past]
            examples.append((groups,text,q,y))
        for label,text,q,y in drift(past,stem):examples.append((['drift','shift_'+label],text,q,y))
        for groups,text,q,y in examples:
            f=Frame(text,q,view)
            start=text.index(y)
            assert text.count(y)==1
            expected=(start,start+len(y))
            predictions=arms(f,view,methods,local,quant)
            assert predictions['global']==g.read(f.obj,q,view)[0]
            assert predictions['flat']==g.read(f.obj,q,view,'flat')[0]
            base=predictions['global']
            for arm,p in predictions.items():
                assert p==(-1,-1) or p in f.obj.span
                for group in groups:
                    sums[group][arm].update(n=1,hit=int(p==expected),reject=int(p==(-1,-1)),
                        gain=int(p==expected and base!=expected),loss=int(p!=expected and base==expected))
            label=groups[1]
            if predictions['four']!=expected and label not in witnesses:
                witnesses[label]=dict(text=text,q=q,target=y,answers={k:f.title(x) for k,x in predictions.items()})
    assert sums['template']['four']['n']==384 and sums['drift']['four']['n']==192
    return dict(sources=sources,local=local,summary=sums,quantization=quant,failures=witnesses)


def open_cases(methods):
    view=generations('praised')[-1]
    result={}
    for tag,text,q,y in ambiguous():
        f=Frame(text,q,view)
        answers=arms(f,view,methods,31943,defaultdict(Counter))
        result[tag]=dict(doc=text,q=q,wanted=y,prediction={arm:f.title(span) for arm,span in answers.items()})
    assert result['referent_A']['prediction']==result['referent_B']['prediction']
    return result


def main():
    if sys.argv[1]=='freeze':
        with LOCK.open('x') as f:f.write(json.dumps(hashes(),indent=1,sort_keys=True)+'\n')
        return
    lock=LOCK.read_bytes()
    assert hashes()==json.loads(lock)
    tempfile.tempdir=str(HERE)
    development_result=development()
    weights=development_result['weights']
    result=dict(lock=hashlib.sha256(lock).hexdigest(),development=development_result,
        solver=synthetic_solver_check(),panel=panel(weights),open=open_cases(weights))
    assert hashes()==json.loads(lock)
    with Path(sys.argv[1]).open('x') as f:f.write(json.dumps(result,indent=1,sort_keys=True)+'\n')


if __name__=='__main__':
    assert __debug__
    main()
