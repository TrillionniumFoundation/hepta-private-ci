"""Exact discrete clock audit. Only the public algorithm and constructed signals.
Run beside woz_cell.py. No benchmark samples, labels or scores are opened.
"""
from bisect import bisect_left
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random
import argparse
import woz_cell as target

Q,S=target.h.Q,target.h.S
T=Q//8
NAMES=('uncoupled','coupled')
EVENTS=tuple(e for e in product(range(3),repeat=3)
             if e.count(2)==1 or (2 not in e and e.count(1)<=1))
FIRST=tuple(e for e in EVENTS if 2 in e or not any(e))
ZERO=(0,0,0)
TRAIN=(0,0,2)
HOTEL=(0,2,0)
SOFT=(0,1,0)
MIX=(0,2,1)


def check(ok,cause):
    if not ok:
        raise ValueError(cause)


def advance(state,d,c):
    # u=2f+2r_f/S, v=4b+4r_b/S. d is a symbol in half-Q units.
    u,v=state
    s=d*(Q//2)
    return ((u+1)//2+s,(3*v+3)//4+(u//2 if c else s))


def read(z):
    u,v=z
    return (3*(u//2)+v//4)//4


def choice(y):
    best=max(y)
    return y.index(best) if best>=T and y.count(best)==1 else None


def scalar(path,c,z=(0,0)):
    for d in path:
        z=advance(z,d,c)
    return z


def text_of(e,payload=False):
    # One witness per possible signal. Only the current USER gives an argument.
    if 2 in e:
        idx=[i for i,x in enumerate(e) if x==1]+[e.index(2)]
        phrases=('a restaurant','a hotel','a train')
        return 'I need '+' and '.join(phrases[i] for i in idx)+(' for two people.' if payload else '.'),''
    if 1 in e:
        role=target.DOM[e.index(1)]
        return (('Two.',f'How many people for the {role}?') if payload else
                ('Yes.',f'Are you asking about the {role}?'))
    return ('For two people.' if payload else 'Please continue.'),''


def warm_cell(eng,cells):
    obj=target.Circuit(eng)
    for e in cells:
        obj.turn(*text_of(e))
    return obj


def packed(bus):
    out=[]
    for i in range(3):
        p,a=divmod(2*bus.residual[i],S)
        r,b=divmod(4*bus.residual[i+3],S)
        check(a==b==0,'remainder grid')
        out.append((bus.value[i]*2+p,bus.value[i+3]*4+r))
    return out


def verify_clock(circuit,expected):
    output={}
    for c,name in enumerate(NAMES):
        bus=circuit.clock[name]
        check(packed(bus)==expected[c],'native hidden state')
        y,_=bus.engine.step(bus.value+(0,)*26,target.read_rows(),target.Z)
        check(y[:3]==tuple(map(read,expected[c])) and not any(y[3:]),'native readout')
        output[name]=dict(scores=y[:3],owner=choice(y[:3]))
    return output


def event_check(eng):
    for event in EVENTS:
        circ=target.Circuit(eng)
        out=circ.turn(*text_of(event,True))
        for c,n in enumerate(NAMES):
            expected=[advance((0,0),d,c) for d in event]
            check(packed(circ.clock[n])==expected,'event grammar')
            j=choice(tuple(map(read,expected)))
            wanted={} if j is None else {target.KEYS[(1,4,7)[j]]:'2'}
            check(out[n]==wanted,'final synthetic field')
    # Each row is separable. Verify every scalar prefix through length four using
    # actual Circuit.turn, not only the independent recurrence.
    for digits in product(range(3),repeat=4):
        circ=target.Circuit(eng)
        expected=[[(0,0)]*3 for _ in NAMES]
        for d in digits:
            circ.turn(*text_of((0,0,d)))
            for c in range(2):
                expected[c][2]=advance(expected[c][2],d,c)
            verify_clock(circ,expected)
    return dict(symbols=len(EVENTS),first_without_previous=len(FIRST),
                scalar_prefixes=sum(3**n for n in range(1,5)),axes=target.DOM)


def enumerate_paths():
    levels={}
    for n in range(1,5):
        scores={s:tuple(read(scalar(s,c)) for c in range(2)) for s in product(range(3),repeat=n)}
        flags=Counter()
        for seq in product(EVENTS,repeat=n):
            y=tuple(zip(*(scores[s] for s in zip(*seq))))
            a,b=map(choice,y)
            ordinary=seq[0] in FIRST
            if ordinary:
                flags['cold_paths']+=1
                if y[0]!=y[1]:
                    flags['score_different']+=1
            if a==b:
                continue
            flags['including_initial_system_different']+=1
            if not ordinary:
                continue
            flags['owner_different']+=1
            last=seq[-1]
            check(last.count(max(last))==1 and a==last.index(max(last)) and b is not None,'first split')
            flags['direct_last' if 2 in last else 'system_last']+=1
            if all(e.count(0)==2 and 2 in e for e in seq):
                flags['single_direct_only']+=1
        levels[n]=dict(paths_including_initial_system=len(EVENTS)**n,**{
           k:flags[k] for k in ('cold_paths','score_different','owner_different','direct_last',
               'system_last','single_direct_only','including_initial_system_different')})
    check([v['owner_different'] for v in levels.values()]==[0,0,0,2490],'earliest divergence')
    return levels


def persistence(eng):
    out={}
    full=(2*Q,4*Q)
    # Reach the componentwise maximum and witness the worst delays with turn().
    circ=target.Circuit(eng)
    sat=[None,None]
    zero=[None,None]
    for n in range(1,66):
        circ.turn(*text_of(TRAIN))
        for c,name in enumerate(NAMES):
            state=packed(circ.clock[name])[2]
            check(state==scalar((2,)*n,c),'saturation')
            if state==full and sat[c] is None:
                sat[c]=n
    rows=[[],[]]
    for n in range(1,66):
        circ.turn(*text_of(ZERO))
        for c,name in enumerate(NAMES):
            state=packed(circ.clock[name])[2]
            check(state==scalar((0,)*n,c,full),'decay')
            rows[c].append(read(state))
            if state==(1,3) and zero[c] is None:
                zero[c]=n
    for c,name in enumerate(NAMES):
        first=next(k for k,x in enumerate(rows[c],1) if x<T)
        out[name]=dict(saturation=sat[c],silence_scores=rows[c][:6],first_below_threshold=first,
                       first_both_values_zero=zero[c],limit_extended=packed(circ.clock[name])[2])
        check((sat[c],first,zero[c])==((61,5,61),(63,6,63))[c],'decay boundary')
    for tag,signal in [('solo_switch',HOTEL),('mixed_switch',MIX),('system_switch',SOFT)]:
        circ=warm_cell(eng,[TRAIN]*63)
        for t in range(1,4):
            circ.turn(*text_of(signal))
            for c,name in enumerate(NAMES):
                scores=tuple(map(read,packed(circ.clock[name])))
                if choice(scores)==1:
                    out[name].setdefault(tag,t)
        for c,name in enumerate(NAMES):
            check(out[name][tag]==(2 if not c or tag=='solo_switch' else 3),'switch boundary')
    return out


def sample_rounding():
    rng=Random(20261229)
    report={}
    for c,name in enumerate(NAMES):
        e=[]
        for _ in range(32):
            z=(0,0)
            a=b=F(0)
            for _ in range(64):
                d=rng.randrange(3)
                u=d*(Q//2)
                a,b=(a+u)/2,(3*b+(a if c else u))/4
                z=advance(z,d,c)
                y=read(z)
                err=y-(3*a+b)/4
                lo,hi=((F(-21,16),F(9,16)),(F(-23,16),F(11,16)))[c]
                check(lo<=err<hi,'uniform error')
                e.append(err)
        report[name]=dict(checks=len(e),min_raw_error=float(min(e)),max_raw_error=float(max(e)),
                          lower_bound=float(lo),upper_exclusive=float(hi))
    return report


def witness(eng,dialog):
    obj=target.Circuit(eng)
    out=[]
    expected=[[(0,0)]*3 for _ in NAMES]
    for s,p,event in dialog:
        result=obj.turn(s,p)
        for c in range(2):
            expected[c]=[advance(a,b,c) for a,b in zip(expected[c],event)]
        row=verify_clock(obj,expected)
        for name in NAMES:
            row[name]['fields']=result[name]
        out.append(dict(user=s,previous_system=p,signal=event,observed=row))
    return out


def examples(eng):
    easy=[('I need a train.','',TRAIN),
          ('My train should leave Monday.','Which day works?',TRAIN),
          ('Can I reserve the train?','I can help.',TRAIN),
          ('Book a hotel for two people.','Anything else?',HOTEL)]
    ambiguous=[('I need a train.','',TRAIN),('I need a bed for my trip too.','Anything else?',ZERO),
               ('Monday, please.','Which day for the train?',(0,0,1))]
    hotel=('Two.','How many people for the hotel?',SOFT)
    train=('Two passengers.','The train station is beside the hotel. How many people will be riding?',SOFT)
    cases={}
    for k,dialog in [('direct',easy),('system',ambiguous+[hotel]),('passing_mention',ambiguous+[train])]:
        r=witness(eng,dialog)
        final=r[-1]['observed']
        check(all(t['observed'][NAMES[0]]['fields']==t['observed'][NAMES[1]]['fields'] for t in r[:-1]),'prefix')
        check(final['uncoupled']['fields']=={'train-day':'monday','hotel-bookpeople':'2'}
              and final['coupled']['fields']=={'train-day':'monday','train-bookpeople':'2'},'field split')
        cases[k]=r
    check(cases['system'][-1]['observed']==cases['passing_mention'][-1]['observed'],'signal collision')
    obj=target.Circuit(eng)
    history=[('Book a hotel for two people.',''),('Cancel the hotel reservation.','All right.'),
             ('For four people.','How many people?')]
    frames=[]
    for s,p in history:
        replies=obj.turn(s,p)
        frames.append(dict(user=s,previous_system=p,fields={name:replies[name] for name in NAMES}))
    for _ in range(70):
        quiet=obj.turn(*text_of(ZERO))
    for name in NAMES:
        check([row['fields'][name]['hotel-bookpeople'] for row in frames]==['2','2','4'],'cancel leakage')
        check(quiet[name]=={'hotel-bookpeople':'4'} and not any(obj.clock[name].value),'field persistence')
    cases['cancellation']=dict(turns=frames,after_70_silent={k:quiet[k] for k in NAMES})
    return cases


def two_sums(taps):
    return sorted((sum(a*b for a,b in zip(ds,taps)),ds) for ds in product(range(3),repeat=len(taps)))


def residual_search(c):
    # Exhaustive within a single isolated channel. Search exact real responses
    # within 2 units of T by a two-list sum. Anything else cannot cross T.
    nearby=0
    for n in range(1,21):
        scale=1<<(2*n+5)
        taps=[(Q//2)*(((1 if c else 3)*(scale>>((2 if c else 3)+i)))+
                      3**i*(scale>>((3 if c else 4)+2*i))) for i in range(n)]
        a,b=two_sums(taps[:n//2]),two_sums(taps[n//2:])
        for x,prefix in a:
            if x>(T+2)*scale:
                break
            left=bisect_left(b,((T-2)*scale-x,()))
            right=bisect_left(b,((T+2)*scale-x+1,()))
            for y,suffix in b[left:right]:
                nearby+=1
                ds=(prefix+suffix)[::-1]
                low=read(scalar(ds,c))
                high=read(scalar(ds,c,(1,3)))
                if low<T<=high:
                    return dict(length=n,symbols=ds,cold=low,warm=high,
                                exact_center_minus_threshold=str(F(x+y-T*scale,scale)),
                                nearby_examined_including_final=nearby)
    raise ValueError('no residual witness')


def residual_witness(eng,c):
    name=NAMES[c]
    row=residual_search(c)
    check(row['length']==(20 if c else 19),'residual length')
    for seed in (0,2):
        obj=warm_cell(eng,[(0,0,seed)]+[ZERO]*65)
        start=packed(obj.clock[name])[2]
        check(start==((1,3) if seed else (0,0)),'residual-only initial state')
        for i,d in enumerate(row['symbols'],1):
            payload=i==len(row['symbols'])
            actual=obj.turn(*text_of((0,0,d),payload))
            if not payload:
                check(actual[name]=={},'early payload')
        k='warm' if seed else 'cold'
        score=read(packed(obj.clock[name])[2])
        check(score==row[k] and actual[name]==({'train-bookpeople':'2'} if seed else {}),'residual-induced field')
        row[k+'_fields']=actual[name]
    return row


def run(engine):
    return dict(synthetic_only=True,backend=engine.backend,
         sha256={Path(p).name:sha256(Path(p).read_bytes()).hexdigest() for p in (__file__,target.__file__)},
         Q=Q,S=S,threshold=T,event_check=event_check(engine),exhaustive=enumerate_paths(),
         persistence=persistence(engine),rounding=sample_rounding(),examples=examples(engine),
         residual_reappears={name:residual_witness(engine,c) for c,name in enumerate(NAMES)},
         hia_calls=engine.calls)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--assembly',action='store_true')
    opts=parser.parse_args()
    result=run(target.h.CarryAssembly() if opts.assembly else target.h.CarryNative())
    print(json.dumps(result,sort_keys=True,indent=2))
