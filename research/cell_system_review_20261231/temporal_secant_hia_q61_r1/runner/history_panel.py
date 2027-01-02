"""Frozen and new synthetic histories for exact two-timescale finite responses."""
from collections import Counter
from fractions import Fraction
import hashlib
import random
import struct
from native_kernel import F, H, MAX_TAU, U64, packet, require

PARENT_LEDGER = '69bbf8ef4cff5df36b1f85d2790cce1048f51f64146953beb1de4ac367fb983f'

def rational(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}

def cases():
    return {'zero': [0]*24, 'constant_positive': [H]*24,
            'alternating': [H if i % 2 == 0 else -H for i in range(24)],
            'impulse': [H if i == 4 else 0 for i in range(24)],
            'staircase': [-H+(2*H*i)//23 for i in range(24)],
            'sub_q24': [0,1,0,-1]*6,
            'irregular': [((i*104729+13)**3 % (2*H+1))-H for i in range(24)]}

def closed(drives, intervals, tau):
    factors = [Fraction(tau,tau+h) for h in intervals]
    y = g = Fraction(0)
    for j,drive in enumerate(drives):
        later = factors if j == 0 else factors[j:]
        weight = Fraction(1) if j == 0 else 1-factors[j-1]
        for a in later:
            weight *= a
        derivative = sum((1-a for a in later),Fraction(0))
        if j:
            derivative -= factors[j-1]
        y += drive*weight
        g += drive*weight*derivative
    return y,g

def old_pairs(raw):
    require(hashlib.sha256(raw).hexdigest()==PARENT_LEDGER,'Frozen v4 ledger changed')
    at,rows=0,[]
    while at<len(raw):
        n,c,status,wall,cpu=struct.unpack_from('<IIQQQ',raw,at)
        at+=32
        require(at+n+c<=len(raw),'Truncated parent ledger')
        rows.append((raw[at:at+n],raw[at+n:at+n+c],status))
        at+=n+c
    require(at==len(raw) and len(rows)==4697,'Parent ledger count differs')
    out,index={},3994
    for name in cases():
        for tau in [1,7,65537,MAX_TAU]:
            for i in range(24):
                request,reply,status=rows[index]
                require(status==152 and request[:8]==struct.pack('<Q',4),'Parent slice differs')
                out[(name,tau,i)]=reply
                index+=1
    require(index==4666,'Parent history extent differs')
    return out

def history(kernel,drives,intervals,tau,candidate,checks,parent=None,name=None):
    state=response=0
    bound=credit=Fraction(0)
    shadow=shadow_h=Fraction(0)
    events=[]
    for i,drive in enumerate(drives):
        h=0 if i==0 else intervals[i-1]
        raw=packet(state,response,drive,0,tau,candidate,h,i>0)
        reply=kernel.call(raw)
        state=int.from_bytes(reply[88:104],'little',signed=True)
        response=int.from_bytes(reply[104:120],'little',signed=True)
        q=int.from_bytes(reply[120:128],'little',signed=True)
        num=int.from_bytes(reply[160:176],'little',signed=True)
        den=int.from_bytes(reply[176:192],'little',signed=True)
        require((num,den)==((candidate-tau)*response,F*candidate),'Native rational output differs')
        if i:
            a,b=Fraction(tau,tau+h),Fraction(candidate,candidate+h)
            credit=b*credit+b*(1-a)*bound+(b+1)/F
            bound=a*bound+Fraction(1,F)
            shadow=a*shadow+(1-a)*drive
            shadow_h=b*shadow_h+(1-b)*shadow
        else:
            shadow=shadow_h=Fraction(drive)
        direct_y,direct_g=closed(drives[:i+1],intervals[:i],tau)
        candidate_y,_=closed(drives[:i+1],intervals[:i],candidate)
        r=shadow_h-shadow
        require(shadow==direct_y,'Online shadow differs from full-product value')
        require(candidate_y-shadow==Fraction(candidate-tau,candidate)*r,'Exact finite-edit identity failed')
        require(abs(Fraction(state,F)-shadow)<=bound,'Primary state error exceeded bound')
        require(abs(Fraction(response,F)-r)<=credit,'Cross-timescale response error exceeded bound')
        require(bound<=Fraction(tau+1,F) and credit<=Fraction(3*candidate+1,F),'Uniform bound failed')
        require(abs(state)<=1<<64 and abs(response)<=1<<65 and abs(state+response)<=1<<64,'Joint domain escaped')
        if tau==candidate:
            require(r==direct_g,'Equal-tau response differs from log-tau derivative')
            if parent is not None:
                old=parent[(name,tau,i)]
                require(reply[88:160]==old[80:152],'Version-4 numerical outputs changed at equal tau')
                checks['same_tau_matches_frozen_v4_numerical_reply']+=1
        checks['full_product_identity_and_error_prefix']+=1
        events.append({'state':state,'response':response,'q':q,'bound':bound,'credit':credit,
                       'hint':Fraction(num,den),'request_sha256':hashlib.sha256(raw).hexdigest()})
    return events

def compare_events(base,direct,tau,candidate,counts):
    maximum=Fraction(0)
    ratio=Fraction(0)
    final=None
    require(len(base)==len(direct),'Different complete history lengths')
    for i,(old,new) in enumerate(zip(base,direct)):
        hint=old['hint']
        radius=(old['bound']+new['bound']+2+abs(candidate-tau)*old['credit']/candidate) if i else Fraction(0)
        change=new['q']-old['q']
        gap=abs(change-hint)
        require(gap<=radius,'Finite Q24 change escaped exact-response radius')
        require(abs(Fraction(new['state']-old['state'],F)-hint)<=(radius-2 if i else 0),
                'Finite Q61 change escaped exact-response radius')
        require(radius<=2+Fraction(5*MAX_TAU-1,F),'Full-domain radius failed')
        counts['prefix_comparisons']+=1
        counts['q24_unchanged' if change==0 else 'q24_changed']+=1
        if hint-radius>0:
            require(change>0,'Positive interval contradicted actual change')
            counts['resolved_positive_change']+=1
        elif hint+radius<0:
            require(change<0,'Negative interval contradicted actual change')
            counts['resolved_negative_change']+=1
        else:
            counts['direction_unresolved']+=1
        if hint and not change:
            counts['nonzero_hint_but_quantized_plateau']+=1
        maximum=max(maximum,radius)
        if radius:
            ratio=max(ratio,gap/radius)
        final={'actual_q24_change':change,'hint_q24_words':rational(hint),'radius_q24_words':rational(radius),
               'base_final_request_sha256':old['request_sha256'],'direct_final_request_sha256':new['request_sha256']}
    return {'max_radius_q24_words':rational(maximum),'max_discrepancy_to_radius':rational(ratio),'final':final}

def run(kernel,checks,parent_path):
    original=old_pairs(parent_path.read_bytes())
    steps=[1,2,7,65537,4294967313]
    intervals=[steps[i%len(steps)] for i in range(23)]
    data={}
    taus=[1,7,65537,MAX_TAU]
    for name,drives in cases().items():
        for tau in taus:
            for candidate in taus:
                data[(name,tau,candidate)]=history(kernel,drives,intervals,tau,candidate,checks,original,name)
    frozen_counts=Counter()
    frozen=[]
    for name in cases():
        for tau in taus:
            for candidate in taus:
                if tau==candidate:
                    continue
                summary=compare_events(data[(name,tau,candidate)],data[(name,candidate,candidate)],
                                       tau,candidate,frozen_counts)
                frozen.append({'history':name,'tau':tau,'candidate':candidate,**summary})
    require(len(frozen)==84 and frozen_counts['prefix_comparisons']==2016,'Frozen comparison extent changed')
    rng=random.Random(0xD0535)
    pair_choices=[(1,MAX_TAU),(MAX_TAU,1),(7,65537),(65537,7),(123,1003),(1003,123),
                  (MAX_TAU-1,MAX_TAU),(MAX_TAU,MAX_TAU-1)]
    h_choices=[1,2,17,65537,4294967313,U64//64]
    fresh,fresh_counts=[],Counter()
    for number in range(16):
        drives=[rng.randint(-H,H) for _ in range(32)]
        intervals=[rng.choice(h_choices) for _ in range(31)]
        require(1+sum(intervals)<=U64,'Fresh absolute clock overflow')
        tau,candidate=pair_choices[number%len(pair_choices)]
        base=history(kernel,drives,intervals,tau,candidate,checks)
        direct=history(kernel,drives,intervals,candidate,candidate,checks)
        summary=compare_events(base,direct,tau,candidate,fresh_counts)
        fresh.append({'history':number,'tau':tau,'candidate':candidate,'drives':drives,
                      'intervals':intervals,**summary})
    require(fresh_counts['prefix_comparisons']==512,'Fresh synthetic scope changed')
    return {'frozen_comparisons':frozen,'frozen_counts':dict(frozen_counts),
            'fresh_synthetic_comparisons':fresh,'fresh_synthetic_counts':dict(fresh_counts),
            'fresh_synthetic_seed':'0xD0535','parent_ledger_sha256':PARENT_LEDGER}
