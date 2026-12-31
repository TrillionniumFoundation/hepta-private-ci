"""Controlled two-slot model. Every deterministic and random payment is a modeled utility cost."""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from collections import Counter
from types import SimpleNamespace
from kernel import (S,N,Mode,ORDER,uniform,generator,root,condense,index,need,
                    norm,tv,weights)
from gate import (BASE,L,C,Span,backup,exact,terminal_vector,solve,summary,
                  transmission,transfer_error,conservative,FEE)

EDIT=Mode(F(1,8))
DRIFT=(F(0),F(1,16384),F(1,32),F(1,8))

def wrong_factor(p):
    # Match the status law and the two marginals conditional on status, lose A/B dependence.
    row=[]
    for m,a,b in S:
        z=sum(p[4*m:4*m+4])
        x=sum(p[index(m,a,j)] for j in range(2))
        y=sum(p[index(m,i,b)] for i in range(2))
        row.append(x*y/z if z else F(0))
    for m in range(4):
        for i in range(2):
            for selector in (lambda a,b:a,lambda a,b:b):
                need(sum((v-w) for (z,a,b),v,w in zip(S,p,row) if z==m and selector(a,b)==i)==0)
    return tuple(row)

def wrong_reset(p):
    # A broken comparison model assumes all pending failures have already restarted at observation.
    row=list(p)
    row[index(2,1,0)]+=sum(row[4:8])
    row[4:8]=[F(0)]*4
    return tuple(row)

def exact_alternative(packet,transform):
    # Each ablation defines a different discrete problem on the rational approximate rows.
    laws=tuple(transform(row) for row in packet.rows)
    need(all(sum(row)==1 and min(row)>=0 for row in laws))
    return SimpleNamespace(rows=laws,eps=F(0))

def run_case(parent,child):
    a,b=uniform(parent),uniform(child)
    x=solve(a,b)
    z=summary(x)
    z['mode']=child.tag()
    z['ablation']={}
    for label,args in (('omit_variance',{'backup_beta':F(0)}),('omit_mark_cost',{'fees':False})):
        alt=solve(a,b,**args)['gap']
        z['ablation'][label]=dict(gap=alt.decimal(),decision=alt.gate())
    for label,transform in (('split_channels',wrong_factor),('instant_repair',wrong_reset)):
        alt=solve(exact_alternative(a,transform),exact_alternative(b,transform))['gap']
        z['ablation'][label]=dict(gap=alt.decimal(),decision=alt.gate())
    # Frozen policy, same visible schema and same continuation budget under the declared model drift.
    z['residual_tv']={str(d):conservative(x['gap'],d,F(0)) for d in DRIFT}
    z['unknown_cost']=conservative(x['gap'],F(0),None)
    z['unknown_law']=conservative(x['gap'],None,F(0))
    # Compare the true fixed kernels at the same states, independent of any fitted predictor.
    q,_=generator(parent)
    r,_=generator(child)
    bound=min(F(1),norm(q-r)/2)
    tv_packet=transmission(a,b)
    z['row_tv_caps']=[float(tv_packet),float(bound)]
    need(max(F(0),tv_packet-2*(a.eps+b.eps))<=bound)
    # Comparing two always-keep policies, the fee applies once at the root.
    cap=min(F(2),transfer_error(min(tv_packet,bound))+C*FEE)
    need(max(x['keep_gap'].lo,-cap)<=min(x['keep_gap'].hi,cap))
    z['keep_transfer_bound']=float(cap)
    first=root(b.rows)
    marks=[sum(first[4*i:4*i+4]) for i in range(4)]
    z['after_one']=[float(v) for v in marks]
    z['visible_revert_mass']=float(sum(first[i] for i in z['revert']))
    return z

def matched():
    base=Mode(f=0)
    modes=[Mode(F(1,8),k,0) for k in [-1,0,1]]
    out=[]
    for mode in modes:
        x=run_case(base,mode)
        p=root(uniform(mode).rows)
        x['clean_moments']=[float(condense(p,g)) for g in (
            lambda m,a,b:a,lambda m,a,b:b,lambda m,a,b:a*b)]
        out.append(x)
    for j in (0,1):
        need(len({v['clean_moments'][j] for v in out})==1)
    need(out[0]['decision']=='loss' and out[2]['decision']=='gain')
    return out

def clocks():
    time=F(1,2)
    half=uniform(BASE,time)
    full=uniform(BASE)
    # Compare pure transition semigroup, separately from nested risk/discount.
    composed=tuple(tuple(sum(p[i]*half.rows[i][j] for i in range(N)) for j in range(N)) for p in half.rows)
    err=max(tv(p,q) for p,q in zip(composed,full.rows))
    need(err<=full.eps+2*half.eps)
    clean=Mode(f=0)
    short=uniform(clean,time)
    whole=uniform(clean)
    leaf=terminal_vector(0)
    real=backup(root(whole.rows),leaf,0,whole.eps)
    middle=[backup(p,leaf,0,short.eps,t=time) for p in short.rows]
    artificial=backup(root(short.rows),middle,0,short.eps,t=time)
    gap=artificial-real
    need(gap.gate()!='unresolved')
    q,_=generator(BASE)
    qstar=max(-v[i] for i,v in enumerate(q))
    need(qstar>1)
    t=F(1,4)
    euler=tuple(tuple(F(i==j)+t*q[i,j] for j in range(N)) for i in range(N))
    need(min(map(min,euler))>=0)
    actual=uniform(BASE,t)
    dist=max(tv(a,b) for a,b in zip(euler,actual.rows))
    need(dist+actual.eps<=(qstar*t)**2)
    return dict(semigroup_row_tv=float(err),semigroup_bound=float(full.eps+2*half.eps),
       one_real_step=real.decimal(),extra_virtual_risk_layer=artificial.decimal(),gap=gap.decimal(),
       qstar=str(qstar),one_step_euler_negative=str(1-qstar),
       quarter_euler_tv=float(dist),quarter_euler_bound=float((qstar*t)**2))

def rare():
    r=F(1,65536)
    dead,recover=uniform(Mode(f=r,r=0)),uniform(Mode(f=r))
    a,b=root(dead.rows),root(recover.rows)
    event=lambda row:sum(row[4:8])
    # Two full-slot records. Compare only the event 'down' versus its complement for the first slot.
    def joint(law):
        return tuple(sum(z*law.rows[i][j] for i,z in enumerate(root(law.rows))
                        if (S[i][0]==1)==h) for h in [False,True] for j in range(N))
    u,v=event(a),event(b)
    need(min(u,v)>dead.eps+recover.eps)
    p,q=joint(dead),joint(recover)
    margin=2*(dead.eps+recover.eps)
    joint_upper=tv(p,q)+margin
    gap=tv([x/u for x in p[N:]],[x/v for x in q[N:]])
    after=max(F(0),gap-2*dead.eps/u-2*recover.eps/v)
    need(joint_upper<F(1,10000) and after>F(1,2))
    # If no first failure exists, there is no overlap law for the reset branch.
    no_fail=root(uniform(Mode(f=0)).rows)
    need(event(no_fail)==0)
    # Same visible A and B, different counters. A second failure can be terminal.
    live=uniform(Mode(f=F(3,8)))
    normal=live.rows[index(0,1,0)]
    restarted=live.rows[index(2,1,0)]
    stop_before=sum(normal[12:])
    stop_after=sum(restarted[12:])
    need(stop_after-stop_before>2*live.eps)
    return dict(first_down_probability=[float(u),float(v)],two_slot_joint_tv_upper=float(joint_upper),
                conditional_tv=float(gap),conditional_tv_lower=float(after),
                conditional_formula_cap=float(min(F(1),joint_upper/max(u-dead.eps,v-recover.eps))),
                zero_support_first_down=0,transfer='unknown without physical law',
                stop_at_same_bits=[float(stop_before),float(stop_after)])

@dataclass(frozen=True)
class Decision:
    mode:Mode
    policy:tuple
    result:str
    def second(self,observation):
        need(type(observation)==int and 0<=observation<N)
        action=self.policy[observation]
        if action=='stop':return 'stop',None,F(0)
        if action=='revert':return action,BASE,FEE
        return action,self.mode,F(0)

def choose(proposal,drift=None,unpriced=None):
    need(type(proposal)==Mode)
    result=solve(uniform(BASE),uniform(proposal))
    verdict=conservative(result['gap'],drift,unpriced)
    if verdict=='gain':return Decision(proposal,tuple(result['actions']),verdict)
    return Decision(BASE,('keep',)*12+('stop',)*4,verdict)

def consumption():
    edited=Mode(F(1,8),1,F(1,8),0)
    passed=choose(edited,F(0),F(0))
    failed=choose(Mode(F(1,8),0,F(3,8)),F(0),F(0))
    uncertain=choose(edited)
    need(passed.mode==edited and failed.mode==uncertain.mode==BASE)
    need((passed.result,failed.result,uncertain.result)==('gain','loss','unknown'))
    uses=Counter()
    rates=[]
    for i in range(N):
        operation,mode,price=passed.second(i)
        uses[operation]+=1
        if i>=12:
            need(mode is None and price==0)
            continue
        need((operation=='revert')==(price==FEE))
        # Read the selected coefficient through the actual generator row, not a predicted score.
        q,_=generator(mode)
        m,a,b=S[i]
        b_flip=sum(q[i,j] for j,(z,_,x) in enumerate(S) if z==m and x!=b)
        target=F(9,16)+mode.w+F(5*a,32)
        if m in (0,2):need(b_flip==F(3,4)*abs(target-b))
        rates.append([i,operation,str(mode.w),str(b_flip),str(price)])
    need(uses['revert'] and uses['keep'] and uses['stop'])
    return dict(mode=edited.tag(),slots=uses,reads=rates,refused=failed.result,missing=uncertain.result,
                first_cost=str(FEE))

def experiment():
    all_modes=[Mode(F(1,8),k,f,r) for k,f,r in product((-1,0,1),
                     (0,F(1,32),F(1,16),F(1,8),F(3,8)),(0,F(3,4)))]
    grid=[run_case(BASE,m) for m in all_modes]
    cases=Counter(x['decision'] for x in grid)
    flips={key:[i for i,row in enumerate(grid) if row['ablation'][key]['decision']!=row['decision']]
                  for key in grid[0]['ablation']}
    flips['no_rollback']=[i for i,row in enumerate(grid) if row['keep_decision']!=row['decision']]
    early={}
    for j in ORDER:
        x=solve(uniform(BASE,J=j),uniform(EDIT,J=j))
        early[j]=dict(gap=x['gap'].decimal(),decision=x['gap'].gate(),ambiguous=len(x['unclear']))
    need(early[0]['decision']=='unresolved' and early[24]['decision']=='gain')
    return dict(grid=grid,decisions=cases,flips=flips,matched=matched(),
         controls=[run_case(BASE,Mode(w)) for w in (-F(1,8),0)],
         clocks=clocks(),rare=rare(),replay=consumption(),by_order=early)
if __name__=='__main__':
    import json
    print(json.dumps(experiment(),sort_keys=True,separators=(',',':')))
