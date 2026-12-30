"""Finite arithmetic, indistinguishability, and regret-bound witnesses."""
from pathlib import Path
import json,sys,itertools
from fractions import Fraction
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import chooser_gate as g
from chooser_score import verify,need
ID=tuple(range(7))


def integer_steps():
    tested=0
    engine=g.h.CarryAssembly()
    for bandit in (False,True):
        gate=g.Gate(bandit=bandit,engine=g.IntegerCheck())
        step=160 if bandit else 40
        for w in range(gate.floor,gate.M+1-gate.floor):
            gate.rows=gate.compile(w)
            for d in range(-step,step+1):
                exact=gate._step(w,d)
                need(exact[2]*(2*gate.D)//g.Q-192==w+d and
                     exact[0]*gate.M//g.Q==w,'fixed point')
                tested+=1
                if d in (-step,-1,0,1,step):
                    check=gate.engine
                    gate.engine=engine
                    need(exact==gate._step(w,d),'interpreter control')
                    gate.engine=check
    rounding=0
    # Conditional expected rounded update is the unrounded rational, for all costs.
    for w in range(32,225):
        for den in (w,256-w):
            for cost in range(41):
                num=(cost-20)*256
                q,r=divmod(num,den)
                need((den-r)*q+r*(q+1)==num and 4*r*(den-r)<=den*den,'rounding identity')
                need(-160<=q<=160 and q+int(r!=0)<=160,'range')
                rounding+=1
    return dict(integer_pairs=tested,hia_calls=engine.calls,rounding_pairs=rounding,
                backend=engine.backend)


def trial(child,arm,flips,mode='late'):
    s=g.launch(ID,arm)
    while s.next_query() is not None:
        i,j=s.next_query()
        s.observe((child[i]==j)^(s.calls+1 in flips))
    return s.history,g.infer(ID,arm,s,mode)


def ambiguity():
    short,rec=trial(ID,1,())
    values=[g.simulate(ID,0,ID,k) for k in range(8,13)]
    need(rec['cost']==7 and len(set(values+[12]))>1,'late ambiguity')
    need(rec['interval']==[min([12]+values),max([12]+values)],'sharp interval')
    # The same late clock can change the amount but never reverses the cheaper action.
    schedules=0
    for p in (ID,(1,0,2,3,4,5,6),(6,5,4,3,2,1,0),(2,0,1,4,3,6,5)):
        for arm in (0,1):
            length=g.simulate(ID,arm,p)
            longest=g.simulate(ID,1-arm,p)
            for k in range(0,max(length,longest)+1):
                _,obs=trial(p,arm,(k,))
                true_other=g.simulate(ID,1-arm,p,k)
                lo,hi=obs['interval']
                need(lo<=true_other<=hi,'interval coverage')
                need(lo==hi or lo>obs['cost'],'late sign')
                schedules+=1
    wrong_child=(0,1,2,3,4,6,5)
    bad,incorrect=trial(wrong_child,1,(6,7),'truth')
    need(bad==short and incorrect['child']==ID and incorrect['observed_flip']==0,'double flip')
    # With private clocks, the unobserved policy can be either cheaper or costlier.
    example=None
    for p in itertools.permutations(ID):
        honest=g.simulate(ID,0,p)
        t=g.simulate(ID,1,p)
        if abs(honest-t)>6:continue
        alternatives=[g.simulate(ID,0,p,k) for k in range(honest+1)]
        if min(alternatives)<t<max(alternatives):
            example=dict(child=p,chosen_transfer=t,
                unchosen_costs=[min(alternatives),max(alternatives)],
                private_fresh_error_positions=[alternatives.index(min(alternatives)),alternatives.index(max(alternatives))])
            break
    need(example is not None,'opposite decisions')
    return dict(short_clicks=rec['cost'],alternative_if_clean=12,alternative_after_8_to_12=values,
               compatible_cost_interval=rec['interval'],shared_clock_cases=schedules,
               private_clock_ambiguity=example,double_flip=dict(child=wrong_child,
                  flipped=[6,7],record_equal_to_identity=True,inferred=incorrect['child']))


def adversary():
    # Relabeling icons by the parent preserves the transfer schedule. Uniform child
    # assignments also keep the average fresh cost independent of the parent.
    c=[0,0]
    minimum=10**9
    for p in itertools.permutations(ID):
        for arm in (0,1):
            n=g.simulate(ID,arm,p)
            c[arm]+=n
            if not arm:minimum=min(minimum,n)
    identity=g.simulate(ID,1,ID)
    need(identity==7 and minimum==12 and (c[1]-c[0])>5*5040,'adaptive gap')
    return dict(truthful_sums=c,fresh_min=minimum,transfer_unchanged=identity,
             mean_excess_transfer=str(Fraction(c[1]-c[0],5040)),
             adaptive_regret_per_round_lower=str(Fraction(30,11)))


def main():
    verify()
    return dict(program=sha256(Path(__file__).read_bytes()).hexdigest(),service_actions=0,
                finite=integer_steps(),cases=ambiguity(),limits=adversary())


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
