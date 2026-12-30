"""Independent integer replay and continuous Bellman generator certificate.
The only empirical inputs are two vectors of five published aggregate counts.
No compiler, native code, examples, external packages or network are used.
"""
from hashlib import sha256
from fractions import Fraction as F
from pathlib import Path
import json, sys

Q = 1 << 24
L = 1 << 40
P = 1 << 112
N = 768
PRICES = (0,1,2,4,6,8,16)
STEPS = (32,128,512,2048,8192)
AGG = {'joint':(478,573,618,658,696),'exact':(485,563,602,641,675)}
ROOT_HASH = {
    'main6src9/CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md':
        'd3fff35c852d3d25643f04592b0874cf92e1cd0986b98c0ca03da7aa65c628b4',
    'jumpedit_run.py':'03cc88aa08a616e8dd289432f863340398c7eb3d4f5000db749455a6e9a2811d',
    'jumpedit.hepta':'3ee6f5a683f105bf8b59ee46c52166036b49e56827ddbd2623ab8966945e4711',
    'jump9receipt.json':'e674badcfaff02fcce36e9915c976d713af7c092d07bdc9d2c56e8847ee33af9'}
AGG_HASH = 'd523762f8c310446b62cd5e360fea62265c13b6cb4c73ffbf7554019a9efaba7'


SLICE_HASH = '17bb8e949bd679b0d73e0174dcb63a9ac4f92cb96477870b5b21f426987da49d'
SLICES = [(107149,'spanroot',109585,110194),(29227,'span1',31654,32262),
          (38980,'span2',41408,42016),(48722,'span3',51150,51757),
          (77930,'spanlocal',80364,80972)]


def check_aggregate(root):
    # Only these five prelocated aggregate objects and their arm names.
    digest = sha256()
    with (root/'f4res9/fourth_scores.json').open('rb',buffering=0) as f:
        for j,(pos,key,a,b) in enumerate(SLICES):
            f.seek(pos)
            check(f.read(len(key)+4)==('"'+key+'":{').encode(),'arm identity')
            f.seek(a)
            item = f.read(b-a)
            digest.update(item)
            check(item.startswith(b'"all":{'),'aggregate path')
            summary = json.loads(item[6:])
            check(summary['n']==N and all(summary[m]==v[j] for m,v in AGG.items()),
                  'five aggregate counts')
    check(digest.hexdigest()==SLICE_HASH,'score summary identity')


def check(x,msg):
    if not x:
        raise ArithmeticError(msg)


def ceil(a,b):
    return -((-a)//b)


def p(z):
    return z-z*z/4


def exp_minus_eighth():
    """Alternating series, two exact rational endpoints."""
    t = a = F(1)
    for i in range(1,23):
        t *= -F(1,8*i)
        a += t
    return a-t,a


def simple(hits,price):
    """All signs follow from these rational inequalities, before integration."""
    l,u = exp_minus_eighth()
    e = l**9
    check(9*e/(1+8*e)>F(81,100) and u<F(89,100),'rational constants')
    gaps = [b-a for a,b in zip(hits,hits[1:])]
    check(all(N >= x >= y >= 0 for x,y in zip(gaps,gaps[1:]+[0])),'ordered gaps')
    signs,margin = [],[]
    for z in gaps:
        # compare z'=s*z/(100*768) with threshold via p(z')-price/128
        # common denominator 4*(100*768)^2 is divisible by 128
        h = 100*N
        def num(s):
            return (4*h-s*z)*s*z - (4*h*h//128)*price
        a,b = num(81), num(89)
        signs.append(1 if a>0 else 0 if b<0 else None)
        margin.append(max(a,-b))
    return signs,margin


# Outward intervals use integer multiples of 2^-112.
def point(q):
    q = F(q)
    return (q*P//1,-((-q*P)//1))


def add(a,b):
    return a[0]+b[0],a[1]+b[1]


def sub(a,b):
    return a[0]-b[1],a[1]-b[0]


def div(a,n):
    return a[0]//n,ceil(a[1],n)


def times(a,b):
    x,y=a
    w,z=b
    vals=(x*w,x*z,y*w,y*z)
    return min(vals)//P,ceil(max(vals),P)


def adv(box,price):
    c = price*(P//128)
    a,b = box
    check(0<=a<=b<=P,'gap range')
    return a-ceil(a*a,4*P)-c,b-(b*b//(4*P))-c


def coeffs(x,active,price,order):
    """Taylor coefficients for d'=-d/8-M(d)+M(d_next)."""
    z = [x]
    for k in range(order):
        m = [(0,0)]*(len(x)+1)
        for i,on in enumerate(active):
            if not on:
                continue
            acc = (0,0)
            for j in range(k+1):
                acc = add(acc,times(z[j][i],z[k-j][i]))
            val = sub(z[k][i],div(acc,4))
            m[i] = sub(val,point(F(price,128))) if k==0 else val
        z.append([div(sub(sub(m[i+1],m[i]),div(v,8)),k+1) for i,v in enumerate(z[k])])
    return z


def continuous(hits,price,base=32,order=9):
    """No floating point. Split at undecided thresholds, never differentiate
    through a possible switch. On the smallest tubes integrate the full
    Lipschitz right hand side by an outward rectangle bound."""
    x = [point(F(b-a,N)) for a,b in zip(hits,hits[1:])]
    steps = CounterLike()
    near = [None]*len(x)
    def advance(x,index,n):
        # time is [index/n,(index+1)/n], all d_i sorted and decreasing
        tube = [(a*(8*n-9)//(8*n),b) for a,b in x]
        vals = [adv(v,price) for v in tube]
        mixed = [a<=0<b for a,b in vals]
        if any(mixed):
            if n < (1<<30):
                w = advance(x,index*2,n*2)
                return advance(w,index*2+1,n*2)
            steps.rough += 1
            for i,flag in enumerate(mixed):
                if not flag:
                    continue
                old = near[i]
                near[i] = [min(index,old[0]),max(index+1,old[1])] if old else [index,index+1]
            gain = [(max(0,a),max(0,b)) for a,b in vals]+[(0,0)]
            z = [add(x[i], div(sub(sub(gain[i+1],gain[i]),div(tube[i],8)),n))
                 for i in range(len(x))]
        else:
            steps.smooth += 1
            active = [a>0 for a,b in vals]
            regular = coeffs(x,active,price,order-1)
            tail = coeffs(tube,active,price,order)[order]
            z = tail
            for k in reversed(range(order)):
                z = [add(a,div(b,n)) for a,b in zip(regular[k],z)]
        z = [(max(a,c),min(b,d)) for (a,b),(c,d) in zip(z,tube)]
        check(all(a<=b for a,b in z),'empty enclosure')
        return z
    for k in range(base):
        x = advance(x,k,base)
    last = F(N-hits[-1],N)
    l,r = exp_minus_eighth()
    losses = [(point(last*l)[0],point(last*r)[1])]
    for z in reversed(x):
        losses.insert(0,add(z,losses[0]))
    margins = [adv(z,price) for z in x]
    return dict(loss=losses,margins=margins,switches_q30=near,
                smooth=steps.smooth,nonsmooth=steps.rough)


class CounterLike:
    def __init__(self):
        self.smooth = self.rough = 0


def sign(interval):
    a,b = interval
    return 1 if a>0 else 0 if b<0 else None


def force(a,b,c):
    """Unsigned order matching the text of the HIA, not the signed shortcut."""
    z = a-min(a,b)
    gross = z*(8*Q)
    bill = 8*Q*c+2*z*z
    return a*Q+max(gross,bill)-bill,int(gross>bill)


def carry_step(loss_q24,fee_q24,m,memory=None):
    """Low-cost alternative. Returns new Q24 states, decisions and residues.
    Initial residue D/2 exactly recovers rounded first step. State and
    residue vectors use the same length, last state's successor is itself."""
    check(type(m) is int and 2<=m<=65536 and type(fee_q24) is int
          and 0<=fee_q24<=Q//8,'invalid parameters')
    D = 8*Q*m
    if memory is None:
        memory = [D//2]*len(loss_q24)
    check(1<=len(loss_q24)<=4096 and len(loss_q24)==len(memory),'bad dimensions')
    check(all(type(z) is int and 0<=z<=Q for z in loss_q24),'bad state')
    check(all(type(z) is int and 0<=z<D for z in memory),'bad residual')
    x,act,w = [],[],[]
    for i,a in enumerate(loss_q24):
        b = loss_q24[min(i+1,len(loss_q24)-1)]
        f,k = force(a,b,fee_q24)
        z,r = divmod(f+memory[i],D)
        check(0<=z<=a and f+memory[i] < 1<<52,'word range')
        x.append(a-z)
        act.append(k)
        w.append(r)
    return x,act,w


def real_initial_speed(loss,c):
    gains = [max(F(0),p(x-y)-c) for x,y in zip(loss,loss[1:]+loss[-1:])]
    return max(x/8+g for x,g in zip(loss,gains))


def carried_bound(loss,x0,c,m):
    # Terminal bound of the compensated trajectory in Q24 tick units.
    initial = max(abs(v-y*Q) for v,y in zip(x0,loss))
    return initial+F(25,16)+F(17*Q,16*m)*real_initial_speed(loss,c)


def true_discrete(box,fee,m):
    # Apply monotone real Euler directly at each endpoint, on another scale.
    out = []
    for (a,b),(c,d) in zip(box,box[1:]+box[-1:]):
        def speed(x,y):
            u = x-y
            return x*P+max(0,8*P*(u-fee)-2*u*u)
        low = a-ceil(speed(a,c),8*P*m)
        high = b-speed(b,d)//(8*P*m)
        out.append((low,high))
    return out


def replay(hits,price,m):
    raw = [F(N-k,N) for k in hits]
    initial = [(2*(N-k)*Q+N)//(2*N) for k in hits]
    prior = max(abs(y*Q-v) for y,v in zip(raw,initial))
    radius = -((-prior*L/Q)//1)
    D,c = 8*Q*m,price*(Q//128)
    exact = [point(F(y,Q)) for y in initial]
    path = sha256()
    orig = initial
    carry = initial
    memory = None
    edits = 0
    tight = shadow = radius
    for _ in range(m):
        x,bits,largest,err = [],[],0,0
        for a,b in zip(orig,orig[1:]+orig[-1:]):
            f,k = force(a,b,c)
            d = (f+D//2)//D
            x.append(a-d)
            bits.append(k)
            err = max(err,abs(d*D-f))
            largest = max(largest,f)
        edits += sum(bits)
        path.update(bytes(bits))
        radius = (ceil(radius*8*m,8*m+1)+ceil(L*25*largest,128*Q*Q*m*m)+
                  ceil(L*err,D*Q))
        tight = (ceil(tight*8*m,8*m+1)+ceil(L*17*largest,128*Q*Q*m*m)+
                 ceil(L*err,D*Q))
        orig = x
        mag = max(force(a,b,c)[0] for a,b in zip(carry,carry[1:]+carry[-1:]))
        off = max(abs(w-D//2) for w in memory) if memory is not None else 0
        shadow = (ceil(shadow*8*m,8*m+1)+ceil(L*17*mag,128*Q*Q*m*m)
                  +ceil(17*L*off,8*m*D*Q))
        carry,_,memory = carry_step(carry,c,m,memory)
        exact = true_discrete(exact,price*(P//128),m)
        check(stated_top_error(carry,exact)*Q*16<=25*P,'carried rounding budget')
    flags = []
    for a,b in zip(orig,orig[1:]):
        score = 8*Q*(a-b-c)-2*(a-b)**2
        flags.append(int(score>0) if abs(score)*L>24*radius*Q*Q else None)
    native = dict(n=m,loss_q24=orig,radius_q40=radius,hold0_edit1=flags,
                  grid_edit_count=edits,trace=path.hexdigest())
    cb = carried_bound(raw,initial,F(price,128),m)
    old17 = [int(t>0) if abs(t)*L>24*tight*Q*Q else None for t in
             (8*Q*(a-b-c)-2*(a-b)**2 for a,b in zip(orig,orig[1:]))]
    local = shadow + ceil(L*max(abs(w-D//2) for w in memory),D*Q)
    same,cf,cl = [],[],[]
    for a,b in zip(carry,carry[1:]):
        diff = F(a-b,Q)
        lo,hi = diff-2*cb/Q,diff+2*cb/Q
        check(hi<=2,'monotone comparison')
        cl.append(int(p(diff)>F(c,Q)) if abs(p(diff)-F(c,Q))>F(3*local,L) else None)
        same.append(int(p(diff)>F(c,Q)) if abs(p(diff)-F(c,Q))>3*cb/Q else None)
        cf.append(1 if p(lo)>F(price,128) else 0 if p(hi)<F(price,128) else None)
    return native,carry,cb,cf,same,old17,tight,exact,local,cl


def controls():
    out = []
    for c in (0,15000):
        for m in (4,64,1024,8192,65536):
            old = [16384] if c==0 else [16384,0]
            adjusted = old
            memory = None
            old_radius = 0
            for _ in range(m):
                f = force(old[0],old[-1],c)[0]
                D = 8*Q*m
                old_radius = (ceil(old_radius*8*m,8*m+1)+ceil(L*25*f,128*Q*Q*m*m)
                              +ceil(L*abs((f+D//2)%D-D//2),D*Q))
                old = [(a-(force(a,b,c)[0]+4*Q*m)//(8*Q*m)) for a,b in zip(old,old[1:]+old[-1:])]
                adjusted,_,memory=carry_step(adjusted,c,m,memory)
            cb = carried_bound([F(16384,Q)]+([F(0)] if c else []),[16384]+([0] if c else []),F(c,Q),m)
            row = dict(fee_ticks=c,m=m,ordinary=old[0],carried=adjusted[0],
                       carried_radius_tick=str(cb))
            row['original_q40_radius']=old_radius
            if c:
                z = 8*Q*(old[0]-c)-2*old[0]**2
                row['ordinary_certified'] = int(z>0) if abs(z)*L>24*old_radius*Q*Q else None
                row['ordinary_edit'] = force(old[0],0,c)[1]
                row['carried_edit'] = force(adjusted[0],0,c)[1]
                if m>=8192:
                    check(row['ordinary_edit']==1 and row['carried_edit']==0 and row['ordinary_certified'] is None,'wrong-sign counterexample')
                    check(p(F(adjusted[0]+2*cb,Q))<F(c,Q) and
                          F(16384*89,100)<c,'robust hold')
            else:
                lo,hi = exp_minus_eighth()
                check(adjusted[0]-cb<=lo*16384<=hi*16384<=adjusted[0]+cb,'exact scalar')
                if m>=8192:
                    check(old[0]==16384,'stalled state')
            out.append(row)
    # Even exact residual carry cannot safely resolve an arbitrary sub-tick gap.
    m = 8192
    state,w = [10,0],None
    for _ in range(m):
        state,_,w=carry_step(state,7,m,w)
    cb = carried_bound([F(10,Q),F(0)],[10,0],F(7,Q),m)
    check(state==[7,0] and force(*state,7)[1]==0 and
          p(F(81*10,100*Q))>F(7,Q) and abs(p(F(7,Q))-F(7,Q))<=3*cb/Q,
          'subtick refusal')
    out.append(dict(initial_ticks=[10,0],m=m,fee_ticks=7,carried=7,
                    carried_edit=0,true_edit=1,certified=None))
    return out


def stated_top_error(raw,loss):
    return max(max(abs(y*P//Q-a),abs(y*P//Q-b)) for y,(a,b) in zip(raw,loss))


def scaled(box,unit):
    return [box[0]*unit//P,ceil(box[1]*unit,P)]


def build(receipt=None):
    stories = {}
    summary = dict(total_continuous_signs=0,analytic_signs=0,compared_paths=0,
                   ordinary_certified={m:0 for m in STEPS},
                   carry_certified={m:0 for m in STEPS},
                   carry_original_test={m:0 for m in STEPS},
                   carry_local_original_test={m:0 for m in STEPS},
                   ordinary_lip17_test={m:0 for m in STEPS},
                   max_ordinary_rounding_milliticks={m:0 for m in STEPS},
                   max_carried_rounding_milliticks={m:0 for m in STEPS},
                   max_ordinary_error_milliticks={m:0 for m in STEPS},
                   max_carried_error_milliticks={m:0 for m in STEPS},
                   max_continuous_width_q112=0)
    minimum = None
    least = None
    for name,hits in AGG.items():
        prices = {}
        for fee in PRICES:
            verdict,margins = simple(hits,fee)
            coarse = continuous(hits,fee,32)
            fine = continuous(hits,fee,64)
            for key in ('loss','margins'):
                check(all(max(a,c)<=min(b,d) for (a,b),(c,d) in zip(coarse[key],fine[key])),
                      'inconsistent continuous tubes')
            for i,(a,b) in enumerate(fine['margins']):
                check((a>0 or b<0) and sign((a,b))==verdict[i],'analytic comparison')
                candidate=(min(abs(a),abs(b)),name,fee,i)
                if minimum is None or candidate<minimum:
                    minimum = candidate
                least = min(least,margins[i]) if least is not None else margins[i]
            if receipt:
                branch=receipt['terminal'][name]
                check(list(hits)==branch['hits'],'wrong aggregate counts')
                record=branch['prices'][str(fee)]
                check(verdict==record['certified'],'published verdict')
            summary['analytic_signs'] += len(verdict)
            summary['total_continuous_signs'] += len(fine['margins'])
            summary['max_continuous_width_q112']=max(summary['max_continuous_width_q112'],
                                  max(b-a for a,b in fine['loss']))
            runs = []
            for j,m in enumerate(STEPS):
                native,carried,cb,cf,same,old17,tight,discrete,local,cl = replay(hits,fee,m)
                for values,tag in ((native['loss_q24'],'max_ordinary_rounding_milliticks'),
                                   (carried,'max_carried_rounding_milliticks')):
                    summary[tag][m] = max(summary[tag][m],
                        ceil(stated_top_error(values,discrete)*1000*Q,P))
                oe = stated_top_error(native['loss_q24'],fine['loss'])
                ce = stated_top_error(carried,fine['loss'])
                check(ce*L<=P*local,'local shadow bound')
                check(oe*L<=P*tight<=P*native['radius_q40'] and ce*Q<=P*cb,'numerical bound')
                if receipt:
                    check(native==record['grids'][j],'receipt grid mismatch')
                for flags,key in ((native['hold0_edit1'],'ordinary_certified'),(cf,'carry_certified'),
                                  (same,'carry_original_test'),(old17,'ordinary_lip17_test'),
                                  (cl,'carry_local_original_test')):
                    check(all(v is None or v==s for v,s in zip(flags,verdict)),'wrong certification')
                    summary[key][m] += sum(v is not None for v in flags)
                summary['compared_paths']+=1
                for key,e in [('max_ordinary_error_milliticks',oe),('max_carried_error_milliticks',ce)]:
                    summary[key][m] = max(summary[key][m],ceil(e*1000*Q,P))
                runs.append(dict(m=m,carried_q24=carried,
                           bound_milliticks=ceil(cb.numerator*1000,cb.denominator),
                           carried_signs=cf,carried_original_test=same,
                           local_radius_q40=local,local_original_test=cl))
            prices[fee]=dict(decisions=verdict,analytic_test_numerator=margins,
                    loss_at_1_q60=[scaled(z,1<<60) for z in fine['loss']],
                    gain_at_1_q60=[scaled(z,1<<60) for z in fine['margins']],
                    switching_tubes_q30=fine['switches_q30'],runs=runs)
        stories[name]=dict(counts=hits,prices=prices)
    summary['minimum_analytic_numerator']=least
    summary['analytic_denominator']=4*(100*N)**2
    summary['smallest_abs_gain_q60_floor']=minimum[0]//(P//(1<<60))
    summary['smallest_at']=minimum[1:]
    return dict(assumptions='generator demonstration, no observed rates',
                proof_sources=ROOT_HASH,declared_score_hash=AGG_HASH,aggregate_slice_hash=SLICE_HASH,
                summary=summary,control_examples=controls(),cases=stories)


def main():
    receipt = None
    if len(sys.argv)>1:
        check(len(sys.argv)==3 and sys.argv[1]=='--basis','expected --basis ROOT')
        root = Path(sys.argv[2])
        for key,digest in ROOT_HASH.items():
            check(sha256((root/key).read_bytes()).hexdigest()==digest,'source identity')
        check_aggregate(root)
        receipt=json.loads((root/'jump9receipt.json').read_bytes())
        check(receipt['source']==ROOT_HASH['jumpedit_run.py'] and
              receipt['score']==AGG_HASH,'receipt input identity')
    print(json.dumps(build(receipt),sort_keys=True,indent=1))


if __name__=='__main__':
    main()
