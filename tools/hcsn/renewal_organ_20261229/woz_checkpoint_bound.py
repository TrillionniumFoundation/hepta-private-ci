"""HCSN clock checkpoint bounds and constructed carry-loss witnesses only.
No benchmark corpus, reference labels, or score files. --numeric needs only stdlib.
"""
from fractions import Fraction
from itertools import product
import argparse
import json

Q=1<<24
T=Q//8
BASE=2*Q+1
RADIX=BASE*BASE*6
NONE=(0,0,0)
# Each symbol is restaurant,hotel,train in half-Q units in chronological order.
UC_HI='102 020 100 010 020 010 020 020 010 020 010 000 100'
UC_LO='120 200 200 100 100 200 020 200 000 200 200 100 200 020'
C_BOTH='112 210 210 120 210 020 200 120 200 112 200 200 200 120 120'
UF='201 001 000 002 002 002 000 001 002 000 000 001 000 000 000 000 000 000 000 000 001 001 001 000 000'
CF='201 001 001 002 001 002 001 001 001 001 000 001 002 000 000 000 000 000 000 001 002 001 000 000 000'
WITNESSES=(
 ('uncoupled','slow_hi',UC_HI),('uncoupled','slow_lo',UC_LO),
 ('coupled','slow_hi',C_BOTH),('coupled','slow_lo',C_BOTH),
 ('uncoupled','fast',UF),('coupled','fast',CF))
CUT={'fast':(0,1),'slow_lo':(1,1),'slow_hi':(1,2)}


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def bits(n):
    return (n-1).bit_length()


def advance(z,d):
    u,v,w=z
    x=d*(Q//2)
    return (u+1)//2+x,(3*v+3)//4+x,(3*w+3)//4+u//2


def read(z,c):
    return (3*(z[0]//2)+z[1+int(c)]//4)//4


def owner(scores):
    m=max(scores)
    return scores.index(m) if m>=T and scores.count(m)==1 else None


def cut(z,c,mode):
    j,mask=CUT[mode]
    v=list(z)
    v[j*(1+int(c))]&=~mask
    return tuple(v)


def encode_clock(states):
    """Three synchronized triples (u, v_uncoupled, w_coupled) -> an integer.
    Range check only. This does not establish historical reachability.
    """
    check(len(states)==3,'three axes')
    code=0
    for u,v,w in states:
        delta=v-u
        correction=w-2*delta
        check(all(type(a) is int for a in (u,v,w)) and 0<=u<BASE and 0<=delta<BASE
              and -3<=correction<=2 and 0<=w<=4*Q,'joint coordinates')
        code=code*RADIX+6*(BASE*u+delta)+correction+3
    return code


def decode_clock(code):
    check(type(code) is int and 0<=code<RADIX**3,'clock code')
    out=[]
    for _ in range(3):
        code,k=divmod(code,RADIX)
        k,r=divmod(k,6)
        u,delta=divmod(k,BASE)
        w=2*delta+r-3
        check(0<=w<=4*Q,'unused code')
        out.append((u,u+delta,w))
    return tuple(reversed(out))


def envelope():
    closed={0}
    for _ in range(4):
        closed={(3*d-2*t+3)//4 for d in closed for t in range(-1,4)}
    check(closed==set(range(-3,3)),'correction enclosure')
    seed=1234567
    z=NONE
    first={}
    for i in range(1,513):
        seed=(1664525*seed+1013904223)%(1<<32)
        z=advance(z,(seed>>8)%3)
        u,v,w=z
        first.setdefault(w-2*v+2*u,i)
        check(decode_clock(encode_clock((z,NONE,NONE)))[0]==z,'codec')
    check(set(first)==closed,'all six attainable')
    # Earliest occupancy of each carry bit. Half amplitude is legal even at
    # turn 1 through a simultaneous full mention on ANOTHER axis.
    # Certify possible first appearances via reduced short prefixes.
    starts={}
    for a,b in product(range(3),repeat=2):
        z=NONE
        for n,digit in enumerate([a,b]+[0]*25,1):
            z=advance(z,digit)
            for j,k in enumerate(('fast','uncoupled','coupled')):
                for bit in (range(1) if not j else range(2)):
                    if z[j]&(1<<bit):
                        name=k+'_'+str(bit)
                        starts[name]=min(starts.get(name,n),n)
    check(starts=={'fast_0':24,'uncoupled_0':13,'uncoupled_1':12,
                   'coupled_0':13,'coupled_1':13},'first carried bits')
    # Through turn 14, inputs at steps 6..14 have contributions divisible
    # by 16 to the expanded slow register and by 8 to the fast register, so
    # deleting the carry cannot change the READ DIFFERENCE via these inputs.
    checks=0
    for prefix in product(range(3),repeat=5):
        z=NONE
        for d in prefix+(0,)*8:
            z=advance(z,d)
        y=read(advance(z,0),True)
        for mask in (1,2,3):
            u,v,w=z
            check(read(advance((u,v,w&~mask),0),True)==y,'no coupled read split at 14')
            checks+=1
    return dict(first_remainder_bit=starts,correction_first_seen=first,
                reduced_prefix_checks=checks)


def bounds():
    p=8**3*9**3*1441*12
    reset=8*9*1441+8*9*9+8*12-2
    echo=p//(1441*9)
    controls=13
    n=RADIX**3
    whole=n*8*controls*p**4*echo
    # Lower-bound code. Within a 3-turn block, all choices share the same
    # end u and one of three distinct input vectors to the slower clocks.
    blocks=[((0,0,0),(1,1,2)),((2,0,0),(0,1,2)),((0,2,0),(1,0,2))]
    check(all(tuple(x+2*y for x,y in zip(a,b))==(2,2,4) for a,b in blocks),'shared u')
    r=Fraction(27,64)
    gap=Fraction(3*Q,16)*Fraction(3,4)**24
    sep=[]
    for b in (8,9):
        margins=[gap*r**k*(1-sum(r**i for i in range(1,b-k))) for k in range(b)]
        sep.append(min(margins))
    check(sep[1]>=3 and 2*sep[0]>=7,'separation')
    suffix=13*7**23
    u_lower=suffix*3**9
    c_lower=suffix*3**8
    return dict(fast_alone_exact_bits=bits(BASE),slow_alone_upper_bits=bits(4*Q+1),
                fields=dict(states=p,bits=bits(p),reset_states=reset,reset_bits=bits(reset),
                            reset_conditional_bits=3,echo_conditional_upper_bits=bits(echo)),
                controls=dict(states=controls,bits=bits(controls)),
                clock_three_axes=dict(uncoupled_upper=bits(BASE**6),
                     coupled_upper=bits((BASE*(4*Q+1))**3),joint_upper=bits(n),
                     uncoupled_or_joint_lower=bits(u_lower),coupled_lower=bits(c_lower)),
                single_persistent_field_plus_joint_clock_lower=bits(p*u_lower),
                single_persistent_field_plus_coupled_lower=bits(p*c_lower),
                behavioral_upper=dict(circuit=bits(whole),circuit_and_synchronized_pin=bits(whole*p)),
                nominal_separation_after_suffix=[str(x) for x in sep])


def parse(path):
    seq=[tuple(map(int,s)) for s in path.split()]
    check(all(len(e)==3 and (e.count(2)==1 or not 2 in e and e.count(1)<=1) for e in seq)
          and (2 in seq[0] or not any(seq[0])),'turn alphabet')
    return seq


def theory(arm,flag,path):
    events=parse(path)
    c=arm=='coupled'
    z=(NONE,)*3
    for e in events[:-1]:
        z=tuple(advance(a,d) for a,d in zip(z,e))
        check(decode_clock(encode_clock(z))==z,'clock codec')
    out=dict(arm=arm,dropped=flag,steps=len(events),symbols=path,extended_before=z)
    for name,current in [('full',z),('cut',tuple(cut(x,c,flag) for x in z))]:
        score=tuple(read(advance(a,d),c) for a,d in zip(current,events[-1]))
        out[name]=dict(scores=score,owner=owner(score))
    check(out['full']['owner']!=out['cut']['owner'],'counterexample')
    return out


def sentence(e,last):
    if 2 in e:
        order=[i for i,d in enumerate(e) if d==1]+[e.index(2)]
        domains=('a restaurant','a hotel','a train')
        return 'I need '+' and '.join(domains[i] for i in order)+(' for two people.' if last else '.'),''
    if 1 in e:
        role=('restaurant','hotel','train')[e.index(1)]
        if last:
            return 'Two.',f'How many people for the {role}?'
        return 'Yes.',f'Are you asking about the {role}?'
    return ('For two people.' if last else 'Please continue.'),''


def actual(engine,trial,record,cell):
    # Intervene on this fresh temporary circuit only. No source changes.
    arm,flag=record['arm'],record['dropped']
    events=parse(record['symbols'])
    sync=record['extended_before']
    results={}
    for mode in ('full','cut'):
        obj=trial(engine)
        for e in events[:-1]:
            replies=obj.turn(*sentence(e,False))
            check(not replies[arm],'unintended prior field')
        wrapper=obj.clock[arm]
        bus=getattr(wrapper,'inner',wrapper)
        c=arm=='coupled'
        for i,(u,v,w) in enumerate(sync):
            check(u==2*bus.value[i]+2*bus.residual[i]//cell.h.S,'fast HIA state')
            check((w if c else v)==4*bus.value[i+3]+4*bus.residual[i+3]//cell.h.S,'slow HIA state')
        if mode=='cut':
            j,mask=CUT[flag]
            unit=cell.h.S//(4 if j else 2)
            rem=list(bus.residual)
            for i in range(j*3,j*3+3):
                rem[i]=((rem[i]//unit)&~mask)*unit
            bus.residual=tuple(rem)
        token=events[-1]
        result=obj.turn(*sentence(token,True))[arm]
        y,_=engine.step(bus.value+(0,)*26,cell.read_rows(),cell.Z)
        check(y[:3]==record[mode]['scores'],'native scores')
        selected=record[mode]['owner']
        if wrapper is not bus and token.count(2)==1 and token.count(0)==2:
            selected=token.index(2)
        wanted={} if selected is None else {cell.KEYS[(1,4,7)[selected]]:'2'}
        check(result==wanted,'native field')
        results[mode]=result
    check(results['full']!=results['cut'],'native observable')
    return results


def replay(report,assembly):
    import woz_cell as cell
    import woz_pin as pin
    engine=cell.h.CarryAssembly() if assembly else cell.h.CarryNative()
    check(cell.h.Q==Q and cell.h.S==1<<38,'scale')
    for r in report['witnesses']:
        r['circuit']=actual(engine,cell.Circuit,r,cell)
        if r['arm']=='coupled':
            r['explicit']=actual(engine,pin.paired,r,cell)
    # Counter is not needed to advance the state; it is observable in audits.
    a=cell.Circuit(engine)
    b=pin.paired(engine)
    for _ in range(2):
        for line in ['I need a train.']*63+['I need a hotel.']:
            a.turn(line,'')
            b.turn(line,'')
            left=a.clock['coupled']
            right=b.clock['coupled'].inner
            check(left.value==right.value and left.residual==right.residual,'shared pin state')
    hits=b.clock['coupled'].overrides
    check(hits>=2,'unbounded witness blocks')
    gaps={}
    for omitted in (1,2):
        obj=pin.paired(engine)
        obj.turn('I need a train.','')
        for _ in range(omitted):
            obj.turn('Please continue.','')
        output=obj.turn('For two people.','')
        gaps[omitted]={key:output[key] for key in ('uncoupled','coupled')}
        check(all(v==({'train-bookpeople':'2'} if omitted==1 else {}) for v in gaps[omitted].values()),
              'silent gap')
    report['hia']=dict(backend=engine.backend,calls=engine.calls,overrides_two_blocks=hits,
                       silent_turns_between_payloads=gaps)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--numeric',action='store_true',help='independent stdlib integer replay only')
    p.add_argument('--assembly',action='store_true',help='use HIA source interpreter rather than native')
    opt=p.parse_args()
    report=dict(synthetic_only=True,threshold=T,bounds=bounds(),envelope=envelope(),
                witnesses=[theory(*row) for row in WITNESSES])
    if not opt.numeric:
        replay(report,opt.assembly)
    print(json.dumps(report,indent=2,sort_keys=True))


if __name__=='__main__':
    main()
