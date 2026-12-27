"""Exact T6 terminal substitution; no forward, graph construction or value/risk DP."""
from fractions import Fraction as F
import math
from projection import need

TERMINAL=(0,4,5)
MAX_STATES=1024
MAX_ATOMS=1458
def exact(value):
    if type(value) is F:x=value
    else:
        need(type(value) is str and 0<len(value)<=8192,"bounded original rational string")
        x=F(value);need(str(x)==value,"canonical original rational")
    need(x.numerator.bit_length()<=16384 and x.denominator.bit_length()<=16384,
         "bounded exact rational")
    return x
def stored(value):
    need(type(value) in (int,float) and math.isfinite(float(value)),"finite original stored word")
    y=float(value);need(type(value) is not int or int(y)==value,"exact original integer word")
    return F(y)
def atoms(action,posterior,charge):
    need(action in TERMINAL and 0<=posterior<=1 and charge>=0,"terminal input domain")
    if action==0:return {-charge:F(1)}
    correct=posterior if action==5 else 1-posterior
    out={}
    if correct:out[1-charge]=correct
    if correct!=1:out[-1-charge]=1-correct
    return out
def add_atoms(target,source,weight):
    need(0<=weight<=1,"original terminal incoming probability")
    if weight:
        for payoff,mass in source.items():target[payoff]=target.get(payoff,F(0))+weight*mass
    need(len(target)<=MAX_ATOMS,"fixed root atom cap")
def checked_distribution(items):
    out={}
    for x,p in items:
        a,b=exact(x),exact(p)
        need(b>0 and a not in out,"positive unique retained root atom")
        out[a]=b
    need(0<len(out)<=MAX_ATOMS and sum(out.values(),F(0))==1,"complete retained root law")
    return out
def metrics(table):
    need(0<len(table)<=MAX_ATOMS and all(v>0 for v in table.values())
         and sum(table.values(),F(0))==1,"complete exact root distribution")
    items=sorted(table.items());mean=sum((x*p for x,p in items),F(0))
    second=sum((x*x*p for x,p in items),F(0));alpha=F(1,20)
    remaining=alpha;tail=F(0);threshold=None
    for x,p in items:
        take=min(p,remaining);tail+=x*take;remaining-=take
        if remaining==0:threshold=x;break
    need(remaining==0 and threshold is not None,"complete lower tail")
    cvar=tail/alpha
    dual=threshold-sum((max(threshold-x,F(0))*p for x,p in items),F(0))/alpha
    need(cvar==dual and second>=mean*mean,"two CVaR formulae and variance identity")
    return {"mean":mean,"variance":second-mean*mean,
      "negative_probability":sum((p for x,p in items if x<0),F(0)),
      "expected_shortfall_at_zero":sum((-x*p for x,p in items if x<0),F(0)),
      "lower_CVaR_5_percent":cvar,"minimum":items[0][0],"maximum":items[-1][0]}
def cdf_dominance(new,old):
    cnew=cold=F(0);slack=[]
    for x in sorted(set(new)|set(old)):
        cnew+=new.get(x,F(0));cold+=old.get(x,F(0));slack.append(cold-cnew)
    need(cnew==cold==1,"complete paired CDF")
    return {"new_first_order_dominates_A":all(x>=0 for x in slack),
      "minimum_A_CDF_minus_new_CDF_exact":str(min(slack)),
      "strict_at_some_support_boundary":any(x>0 for x in slack),
      "support_boundaries":len(slack)}
def evaluate_T6_root(states,masks,occupancy,posteriors,rewards,old_actions,new_actions,
                     baseline_root,baseline_fee,baseline_eta,baseline_distribution):
    """All supplied data must be separately bound to original immutable evidence."""
    n=len(states)
    need(0<n<=MAX_STATES and all(len(z)==n for z in
         (masks,occupancy,posteriors,rewards,old_actions,new_actions)),"one original world extent")
    need(states[0]["tick"]==0,"original root")
    d=[exact(x) for x in occupancy]
    need(d[0]==1 and all(0<=x<=1 for x in d),"original normalized DAG occupancy")
    baseline_root,baseline_fee,baseline_eta=map(exact,(baseline_root,baseline_fee,baseline_eta))
    old_table={};new_table={};old_R=new_R=terminal_charge=mass=F(0)
    old_roundoff=new_roundoff=delta_substitution=F(0)
    changed=changed_reachable=direction_flips=stop_changes=0
    conditional_FSD_all=True;conditional_FSD_reachable=True
    terminal_rows=0;rows=[]
    for i,(s,mask,a,b) in enumerate(zip(states,masks,old_actions,new_actions,strict=True)):
        need(type(s["tick"]) is int and 0<=s["tick"]<=6 and
             type(mask) is list and len(mask)==6 and all(type(v) is bool for v in mask),
             "original tick/mask")
        need(type(a) is int and type(b) is int and 0<=a<6 and 0<=b<6
             and mask[a] and mask[b],"two legal fixed actions")
        need(type(rewards[i]) is list and len(rewards[i])==6,"six stored terminal rewards")
        q=stored(posteriors[i]);charge=stored(s["charges"])
        need(0<=q<=1 and charge>=0,"original posterior/charge domain")
        if s["tick"]!=6:need(a==b,"same entire A prefix")
        else:need(mask==[True,False,False,False,True,True] and a in TERMINAL and b in TERMINAL,
                  "T6 terminal-only policy difference")
        if a not in TERMINAL:
            need(b==a,"unchanged continuation action");continue
        terminal_rows+=1;mass+=d[i];terminal_charge+=d[i]*charge
        da,db=atoms(a,q,charge),atoms(b,q,charge)
        add_atoms(old_table,da,d[i]);add_atoms(new_table,db,d[i])
        ra,rb=stored(rewards[i][a]),stored(rewards[i][b])
        ideal_a=sum(((x+charge)*p for x,p in da.items()),F(0))
        ideal_b=sum(((x+charge)*p for x,p in db.items()),F(0))
        old_R+=d[i]*ra;new_R+=d[i]*rb
        old_roundoff+=d[i]*(ideal_a-ra);new_roundoff+=d[i]*(ideal_b-rb)
        if s["tick"]==6:delta_substitution+=d[i]*(rb-ra)
        if a!=b:
            changed+=1;changed_reachable+=d[i]>0
            direction_flips+=a in (4,5) and b in (4,5)
            stop_changes+=a==0 or b==0
            fsd=cdf_dominance(db,da)["new_first_order_dominates_A"]
            conditional_FSD_all=conditional_FSD_all and fsd
            if d[i]>0:conditional_FSD_reachable=conditional_FSD_reachable and fsd
            rows.append({"row":i,"old":a,"new":b,"incoming_occupancy_exact":str(d[i]),
               "delta_stored_reward_exact":str(rb-ra),"delta_ideal_reward_exact":str(ideal_b-ideal_a),
               "root_primary_contribution_exact":str(d[i]*(rb-ra)),
               "conditional_terminal_FSD":fsd})
    need(mass==1,"original full terminal hitting probability")
    retained=checked_distribution(baseline_distribution)
    need(old_table==retained,"independent terminal-mixture reconstruction of old root law")
    initial_charge=stored(states[0]["charges"])
    need(old_R-baseline_fee==baseline_root,"old stored reward/fee/root identity")
    need(baseline_fee==terminal_charge-initial_charge+baseline_eta,"old fee eta identity")
    new_root=new_R-baseline_fee
    need(new_root-baseline_root==delta_substitution,"exact prefix-preserving root substitution")
    old_metrics,new_metrics=metrics(old_table),metrics(new_table)
    need(old_metrics["mean"]==baseline_root+baseline_eta+old_roundoff-initial_charge
         and new_metrics["mean"]==new_root+baseline_eta+new_roundoff-initial_charge,
         "stored reward and posterior-risk mean with original eta and reward roundoff")
    need(new_metrics["mean"]-old_metrics["mean"]==
         delta_substitution+new_roundoff-old_roundoff,"difference correction identity")
    fsd=cdf_dominance(new_table,old_table)
    if conditional_FSD_reachable:
        need(fsd["new_first_order_dominates_A"],"positive mixture preserves conditional FSD")
    delta={k:new_metrics[k]-old_metrics[k] for k in old_metrics}
    return {"status":"COMPLETE_T6_TERMINAL_SUBSTITUTION",
      "baseline_root_exact":str(baseline_root),"candidate_root_exact":str(new_root),
      "delta_primary_exact":str(delta_substitution),"delta_fee_exact":"0",
      "expected_terminal_charge_exact":str(terminal_charge),
      "unchanged_expected_stored_fee_exact":str(baseline_fee),
      "unchanged_expected_fee_eta_exact":str(baseline_eta),
      "A_reward_roundoff_exact":str(old_roundoff),"candidate_reward_roundoff_exact":str(new_roundoff),
      "A_risk":{k:str(v) for k,v in old_metrics.items()},
      "candidate_risk":{k:str(v) for k,v in new_metrics.items()},
      "risk_delta":{k:str(v) for k,v in delta.items()},
      "changed_T6_rows":changed,"changed_reachable_T6_rows":changed_reachable,
      "pure_direction_flips":direction_flips,"STOP_changes":stop_changes,
      "all_changed_terminal_components_FSD":conditional_FSD_all,
      "all_reachable_changed_terminal_components_FSD":conditional_FSD_reachable,
      "root_CDF_FSD":fsd,"changes":rows,
      "candidate_root_distribution":[[str(x),str(p)] for x,p in sorted(new_table.items())],
      "counts":{"stored_state_rows":n,"terminal_mixture_rows":terminal_rows,
                "new_model_forward":0,"new_value_DP":0,"new_risk_DP":0,
                "new_occupancy_solve":0,"new_graphs":0},
      "scope":"Original normalized fixed law and stored posterior; original occupancy is an independently bound input."}
