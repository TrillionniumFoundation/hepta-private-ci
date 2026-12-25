"""Independent tree enumeration, exact hinge checks and IEEE binary32 bounds."""
from functools import lru_cache
from fractions import Fraction as F
from pathlib import Path
import json,struct,random,math
from pwlin import FiniteLaw,compile_model,rat,nested,prefix_step,clip,hinge_value,cells,mid


def atom(p,g,c,n,gap=False):return dict(p=str(p),gross=str(g),cost=str(c),next=n,gap=gap)


def fixture():
    levels=[]
    for t in range(4):
        if t==3:
            one=[atom('9/10',1,'1/10',0),atom('1/10',-10,'1/10',1)]
        elif t==2:
            one=[atom('3/5','3/2','1/10',0),atom('7/20',-5,'1/10',1),atom('1/20',0,0,1,True)]
        elif t==1:
            one=[atom('2/3','5/2','1/10',0),atom('1/3',-4,'1/10',1)]
        else:
            one=[atom('3/4',1,'1/10',0),atom('1/4',-2,'1/10',1)]
        two=[dict(z,gross=str(-rat(z['gross'])),next=1-z['next'])for z in one]
        none=[atom('1/2',0,0,0),atom('1/2',0,0,1)]
        levels.append({'0':one,'1':two,'4':none})
    return dict(objective='raw_cash_before_outer_clip',K='4',gamma='15/16',fee='1/10',levels=levels,unavailable=[4],initial={'0':'1/2','1':'1/2'})


def legal_credit_fixture():
    return dict(objective='bounded_instant',K='4',gamma='15/16',fee='0',initial={'0':'1'},unavailable=[],levels=[
        {'0':[atom('1/3',-2,0,0),atom('1/3',0,0,0),atom('1/3',4,0,0)]},
        {'0':[atom('2/25','399/100','1/100',0),atom('23/25','-3/10','1/100',0)]}])


def credit_aliasing(compiled,key,credits):
    q=compiled.Q[key]
    rows=[dict(a=a,q=[str(f(a))for f in q],action=(0,1,-1)[max(range(3),key=lambda j:q[j](a))])for a in credits]
    best=sum(max(f(a)for f in q)for a in credits)/len(credits)
    blind=max(sum(f(a)for a in credits)/len(credits)for f in q)
    return dict(objective=compiled.m.objective,credits=rows,optimal_value=str(best),credit_blind_value=str(blind),unavoidable_regret=str(best-blind))


class HistoryOracle:
    def __init__(self,m):self.m=m;self.visits=0

    @lru_cache(None)
    def solve(self,t,c,left,past):
        self.visits+=1;m=self.m
        if t==m.T or left==0:return nested(past,m.gamma,m.K),None
        q=[]
        for action in (0,1,-1):
            value=F(0)
            for event in m.levels[t][c]:
                r=m.payment(event,action)if action else F(0)
                rewards=(*past,r)
                if action and event['gap']:v=nested(rewards,m.gamma,m.K)
                else:v=self.solve(t+1,event['next'],left-int(action!=0),rewards)[0]
                value+=event['p']*v
            q.append(value)
        return (q[0]if c in m.unavailable else max(q)),tuple(q)


def f32(x):return struct.unpack('<f',struct.pack('<f',float(x)))[0]


def nearest32(q):
    # A native float is an already stored binary64 value. Its shortest decimal
    # spelling can fall on the other side of an exact binary32 midpoint.
    q=F.from_float(q)if isinstance(q,float)else rat(q)
    if q==0:return 0.
    sign=-1 if q<0 else 1;q=abs(q)
    v=struct.unpack('<I',struct.pack('<f',float(q)))[0]
    assert v<0x7f800000
    ids=[i for i in (v-1,v,v+1)if 0<=i<0x7f800000]
    v=min(ids,key=lambda i:(abs(F(struct.unpack('<f',struct.pack('<I',i))[0])-q),i&1))
    return sign*struct.unpack('<f',struct.pack('<I',v))[0]


def stored(row):return {k:[nearest32(a)for a in v]if isinstance(v,list)else nearest32(v)for k,v in row.items()}


def fp_value(row,x):
    x=nearest32(x);v=f32(row['bias']+f32(row['slope']*x))
    for w,k in zip(row['weights'],row['knots'],strict=True):v=f32(v+f32(w*max(0.,f32(x-k))))
    return v


def uniform_bound(row,domain):
    u=F(1,2**24);eta=F(1,2**150);D=domain*(1+u)+eta
    rr=stored(row);r={k:[F(x)for x in v]if isinstance(v,list)else F(v)for k,v in rr.items()}
    bias,slope=map(rat,(row['bias'],row['slope']))
    parameter=abs(bias-r['bias'])+D*abs(slope-r['slope'])
    sums=abs(r['bias'])+abs(r['slope'])*D
    mulerr=u*abs(r['slope'])*D+eta
    for k,w,kf,wf in zip(row['knots'],row['weights'],r['knots'],r['weights'],strict=True):
        k,w=map(rat,(k,w))
        parameter+=abs(w-wf)*max(F(0),D-k)+abs(wf)*abs(k-kf)
        # Subtraction, ReLU and multiplication, including gradual underflow.
        et=abs(wf)*((1+u)*(u*(D+abs(kf))+eta)+u*max(F(0),D-kf))+eta
        mulerr+=et;sums+=abs(wf)*max(F(0),D-kf)
    n=len(row['knots'])+1
    assert n*u<1
    arithmetic=mulerr+n*u/(1-n*u)*(sums+mulerr)+n*eta/(1-n*u)
    slopes=[slope]
    for w in row['weights']:slopes.append(slopes[-1]+rat(w))
    lipschitz=max(map(abs,slopes))
    bound=lipschitz*(u*domain+eta)+parameter+arithmetic
    assert sums+mulerr<2**120
    return bound,rr


def prefix_checks():
    G,K=F(15,16),F(4);n=0
    rng=random.Random(181214)
    for length in range(1,19):
        for _ in range(16):
            r=[F(rng.randint(-150,150),17)for _ in range(length)]
            state=(F(0),F(1),-K,K)
            for t,reward in enumerate(r):
                state=prefix_step(state,reward,G,K)
                x=F(rng.randint(-68,68),17)
                a,b,lo,hi=state
                v=x
                for q in reversed(r[:t+1]):v=clip(q+G*v,-K,K)
                assert v==clip(a+b*x,lo,hi)
                n+=1
            assert nested(r,G,K)==clip(state[0],state[2],state[3])
    p=[F(-4),F(4),F(4)];q=[F(209,64),F(0),F(0)]
    assert all(-K<=x<=K for x in p+q)
    assert sum(G**i*x for i,x in enumerate(p))==sum(G**i*x for i,x in enumerate(q))==F(209,64)
    return dict(prefix_identity_count=n,same_sum_example=dict(objective='bounded_instant',rewards=[[str(x)for x in p],[str(x)for x in q]],sum='209/64',utilities=[str(nested(p,G,K)),str(nested(q,G,K))]))


def model_checks(raw):
    m=FiniteLaw(raw);compiled=compile_model(m);oracle=HistoryOracle(m)
    root=sum(p*oracle.solve(0,c,2,())[0]for c,p in m.initial.items())
    assert root==compiled.value
    n=0;maxerr=F(0);maxbound=F(0);different=0;regret=F(0);largest=0;allknots=[]
    for key,q in compiled.Q.items():
        s,t,c=key;v=compiled.W[key]
        for f in (*q,v):
            assert all(F(0)<=a<=F(1)for a,b in f.lines)
            assert f.lines[0]==(F(0),-m.K)and f.lines[-1]==(F(0),m.K)
            largest=max(largest,len(f.knots));allknots.extend(f.knots)
        knots=sorted({k for f in (*q,v)for k in f.knots})
        domain=m.K*(1+m.gamma)
        points=set(knots)|{mid(lo,hi)for lo,hi in cells(knots)}|{F(-5),F(0),F(3)}
        bounds=[uniform_bound(f.hinge(),domain)for f in q]
        for x in sorted(points):
            xx=clip(x,-domain,domain)
            past=tuple([F(0)]*s+[x]+[F(0)]*(t-s-1))
            truth,qh=oracle.solve(t,c,1,past)
            assert truth/m.gamma**s==v(x)
            assert [val/m.gamma**s for val in qh]==[f(x)for f in q]
            for f,(bound,sr)in zip(q,bounds):
                assert f(xx)==f(x)
                assert hinge_value(f.hinge(),x)==f(x)
                observed=abs(F(fp_value(sr,xx))-f(x))
                assert observed<=bound,(key,x,float(observed),float(bound))
                maxerr=max(maxerr,observed);maxbound=max(maxbound,bound)
            action=max(range(3),key=lambda i:q[i](x))
            rounded=max(range(3),key=lambda i:fp_value(bounds[i][1],xx))
            different+=action!=rounded
            gap=q[action](x)-q[rounded](x)
            assert gap<=2*max(b for b,r in bounds)
            regret=max(regret,gap);n+=1
    ex=[]
    for a in [-5,0,4]:
        key=(2,3,0);q=compiled.Q[key]
        ex.append(dict(a=a,q=[str(f(a))for f in q],action=(0,1,-1)[max(range(3),key=lambda j:q[j](a))]))
    assert [z['action']for z in ex]==[-1,1,0]
    return dict(root_exact=str(root),root_float=float(root),history_states=oracle.visits,continuation_panels=len(compiled.Q),points=n,max_hidden_units=largest,credit_examples=ex,fp32_observed_max=float(maxerr),fp32_uniform_bound_max=float(maxbound),fp32_distinct_decisions=different,fp32_max_value_regret=float(regret)),compiled


def main():
    raw=fixture();summary=prefix_checks();report,compiled=model_checks(raw);summary.update(model=report)
    for value in [1.+2.**-24,-1.-2.**-24,1.+3*2.**-24,-1.-3*2.**-24]:
        assert nearest32(value)==f32(value)
    assert nearest32(1.+2.**-24)==1.
    summary['native_binary64_to_binary32_midpoint_checks']=4
    legal=compile_model(legal_credit_fixture());alias=credit_aliasing(legal,(0,1,0),[-2,0,4])
    assert [r['action']for r in alias['credits']]==[-1,1,0]
    assert rat(alias['unavoidable_regret'])==F(97,2400)
    original=HistoryOracle(legal.m)
    assert original.solve(0,0,2,())[0]==legal.value
    for row in alias['credits']:
        q=original.solve(1,0,1,(F(row['a']),))[1]
        assert list(map(str,q))==row['q']
    summary['legal_credit_aliasing']=alias
    blind=[]
    for first_action in (0,1,-1):
        values=[]
        for second_action in (0,1,-1):
            value=sum(z['p']*q['p']*nested([legal.m.payment(z,first_action)if first_action else 0,legal.m.payment(q,second_action)if second_action else 0],legal.m.gamma,legal.m.K)for z in legal.m.levels[0][0]for q in legal.m.levels[1][0])
            values.append(value)
        blind.append(values)
    assert max(x for row in blind for x in row)==F(2,3)
    assert legal.value==F(1697,2400)
    summary['legal_global_representation_gap']=dict(full_state_optimum=str(legal.value),credit_blind_optimum='2/3',regret='97/2400',
        fixed_action_matrix=[[str(x)for x in row]for row in blind],action_order=[0,1,-1])
    compatibility=fixture();compatibility['objective']='preclipped_cash_instant'
    compat=compile_model(compatibility);reference=HistoryOracle(compat.m)
    assert compat.value==sum(p*reference.solve(0,c,2,())[0]for c,p in compat.m.initial.items())
    summary['preclipped_model']=dict(root_exact=str(compat.value),root_float=float(compat.value),history_states=reference.visits)
    d=Path(__file__).resolve().parent
    (d/'fixture.json').write_text(json.dumps(raw,indent=2)+'\n')
    (d/'compiled.json').write_text(json.dumps(compiled.export(),indent=2)+'\n')
    (d/'legal_fixture.json').write_text(json.dumps(legal_credit_fixture(),indent=2)+'\n')
    (d/'verification.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
