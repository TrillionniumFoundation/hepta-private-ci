"""Independent finite-path and breakpoint qualification; no actual model inputs."""
from fractions import Fraction as F
from itertools import product
from exact_math import need
import loss_core as core


def paths(law,policy,start=0):
    """Explicit path expansion, deliberately independent of the reverse-DAG core."""
    atoms={};occupancy=[]
    def terminal(loss,mass):
        if mass:
            atoms[loss]=atoms.get(loss,F(0))+mass
    def visit(index,cost,mass,depth):
        need(depth<=6,'reference path deadline')
        if not mass:
            return
        occupancy.append((index,cost,mass))
        action=policy[index]
        if action==0:
            terminal(cost,mass)
        elif action in (4,5):
            correct=law['posterior'][index] if action==5 else 1-law['posterior'][index]
            terminal(cost-1,mass*correct)
            terminal(cost+1,mass*(1-correct))
        else:
            for probability,child,fee in law['edges'][index][action]:
                visit(child,cost+fee,mass*probability,depth+1)
    visit(start,F(0),F(1),0)
    need(sum(atoms.values())==1,'reference full path mass')
    return atoms,occupancy


def mean(pmf):
    return -sum(x*p for x,p in pmf.items())


def positive_part(pmf,cost,eta):
    return sum(p*max(F(0),cost+x-eta) for x,p in pmf.items())


def cvar(pmf):
    left=F(1,20);total=F(0);eta=None
    for loss in sorted(pmf,reverse=True):
        take=min(left,pmf[loss]);total+=take*loss;left-=take
        if take:
            eta=loss
        if not left:
            break
    need(left==0,'reference complete tail')
    return total*20,eta


def mixture(pmfs):
    result={}
    for pmf in pmfs:
        for loss,mass in pmf.items():
            result[loss]=result.get(loss,F(0))+mass/len(pmfs)
    return result


def fixture(which):
    masks=[[True,True,True,False,True,True],
           [True,True,False,False,True,True],
           [True,True,False,False,True,True],
           [True,False,False,False,True,True]]
    edges=[[None]*6 for _ in range(4)]
    if which==0:
        posterior=[F(1,2),F(3,4),F(7,8),F(19,20)]
        fees=[F(1,8),F(1,4),F(3,8),F(1,2),F(1,8),F(1,4)]
        parent=[1,1,5,5]
    else:
        posterior=[F(7,20),F(9,20),F(1,10),F(3,100)]
        fees=[F(1,16),F(1,8),F(1,4),F(3,8),F(1,16),F(3,16)]
        parent=[2,4,1,4]
    edges[0][1]=[(F(1,2),1,fees[0]),(F(1,2),2,fees[1])]
    edges[0][2]=[(F(1,2),1,fees[2]),(F(1,2),2,fees[3])]
    edges[1][1]=[(F(1),3,fees[4])]
    edges[2][1]=[(F(1),3,fees[5])]
    law=dict(n=4,masks=masks,posterior=posterior,edges=edges,parent=parent)
    values=[];rows=[];advantages=[]
    for index in range(4):
        value=mean(paths(law,parent,index)[0]);values.append(value)
        row=[]
        for action,legal in enumerate(masks[index]):
            modified=parent.copy();modified[index]=action
            row.append(mean(paths(law,modified,index)[0]) if legal else None)
        rows.append(row);advantages.append([None if x is None else x-value for x in row])
    law.update(values=values,q=rows,advantage=advantages)
    return law


def qualify(ar,envelopes):
    pmfs=[{F(-1):F(1)},{F(0):F(1)},{F(1):F(1)},
          {F(-1):F(1,4),F(1):F(3,4)},
          {F(-1):F(3,4),F(2):F(1,4)},
          {F(-2):F(1,3),F(0):F(1,3),F(3):F(1,3)}]
    intervals=[(F(0),F(0)),(F(-2),F(3)),(F(0),F(1,7)),
               (F(-1,3),F(2,3)),(F(2),F(4))]
    etas=[F(-1,2),F(0),F(5,4)]
    breakpoint_cases=0
    for edited,parent,(low,high),eta in product(pmfs,pmfs,intervals,etas):
        ar.budget();core.validate_pmf(edited,ar);core.validate_pmf(parent,ar)
        actual=core.hinge_advantage_max(edited,parent,low,high,eta,ar)
        points={low,high,*(eta-x for x in edited if low<=eta-x<=high),
                *(eta-x for x in parent if low<=eta-x<=high)}
        expected=max(positive_part(edited,c,eta)-positive_part(parent,c,eta) for c in points)
        need(actual['maximum']==expected,'all-breakpoint independent maximum')
        need(low<=actual['argmax']<=high and
             positive_part(edited,actual['argmax'],eta)-
             positive_part(parent,actual['argmax'],eta)==expected,'reference maximizing point')
        breakpoint_cases+=1

    laws=[fixture(0),fixture(1)]
    parents=[paths(law,law['parent'])[0] for law in laws]
    parent_mix=mixture(parents);parent_risk,eta=cvar(parent_mix)
    parent_hinge=positive_part(parent_mix,F(0),eta)
    need(eta+20*parent_hinge==parent_risk,'common parent eta reference optimality')
    encoded=[[dict(payoff=str(-x),mass=str(p)) for x,p in pmf.items()] for pmf in parents]
    envelope=envelopes(encoded,['synthetic_world_0','synthetic_world_1'])
    scale=int(envelope['scale'])
    eta_low=F(envelope['lower_loss_measure']['tail_cutoff_loss_integer'],scale)
    eta_high=F(envelope['upper_loss_measure']['tail_cutoff_loss_integer'],scale)
    need(eta_low==eta_high==eta,'directed-envelope common exact cutoff')
    policy_cases=joint_safe=nonparent_safe=identities=utility_checks=0
    fixture_records=[]
    for world,law in enumerate(laws):
        tails,tail_stats=core.parent_distributions(law,ar)
        intervals_i,interval_stats=core.prefix_intervals(law,ar)
        gate,gate_stats=core.case_gate(law,tails,intervals_i,eta,ar)
        for i in range(law['n']):
            need(tails[i]==paths(law,law['parent'],i)[0],'independent all-state parent laws')
        world_safe=0
        choices=[[a for a,legal in enumerate(row) if legal] for row in law['masks']]
        for policy in product(*choices):
            ar.budget();pmf,visits=paths(law,policy)
            mean_sum=F(0);hinge_sum=F(0)
            for index,cost,mass in visits:
                low,high=intervals_i[index]
                need(low<=cost<=high,'every actual path lies in propagated cost interval')
                action=policy[index]
                modified=law['parent'].copy();modified[index]=action
                action_pmf=paths(law,modified,index)[0]
                mean_sum+=mass*law['advantage'][index][action]
                hinge_sum+=mass*(positive_part(action_pmf,cost,eta)-
                                positive_part(tails[index],cost,eta))
            need(mean(pmf)-mean(parents[world])==mean_sum,'finite-path mean performance identity')
            need(positive_part(pmf,F(0),eta)-positive_part(parents[world],F(0),eta)==hinge_sum,
                 'finite-path hinge performance identity')
            identities+=2
            candidate=parents.copy();candidate[world]=pmf;candidate_mix=mixture(candidate)
            risk,_=cvar(candidate_mix)
            need(risk-parent_risk<=10*hinge_sum,'global CVaR bound with half world weight')
            for kappa in (F(0),F(1,4),F(1),F(4)):
                actual_gain=mean(candidate_mix)-mean(parent_mix)-kappa*(risk-parent_risk)
                need(actual_gain>=F(1,2)*(mean_sum-20*kappa*hinge_sum),
                     'global NDU surrogate lower bound')
                utility_checks+=1
            safe=all(gate[i]['safe_bits']&(1<<policy[i]) for i in range(law['n']))
            if safe:
                need(mean_sum>=0 and hinge_sum<=0 and
                     mean(candidate_mix)>=mean(parent_mix) and risk<=parent_risk,
                     'joint-safe actual policy nonregression')
                joint_safe+=1;world_safe+=1;nonparent_safe+=list(policy)!=law['parent']
            policy_cases+=1
        fixture_records.append(dict(world=world,parent=law['parent'],mean=str(mean(parents[world])),
            tail_stats=tail_stats,interval_stats=interval_stats,gate_stats=gate_stats,
            safe_bits=[r['safe_bits'] for r in gate],joint_safe_policies=world_safe))
    need(breakpoint_cases==540 and policy_cases==480 and nonparent_safe>0,
         'complete predetermined synthetic axes with a nontrivial accepted change')

    bad=[lambda:core.validate_pmf({},ar),
         lambda:core.validate_pmf({F(0):F(1,2)},ar),
         lambda:core.validate_pmf({F(0):F(-1)},ar),
         lambda:core.validate_pmf({F(i):F(1,82) for i in range(82)},ar),
         lambda:core.validate_pmf({0:F(1)},ar),
         lambda:core.hinge_advantage_max(pmfs[0],pmfs[1],F(1),F(0),F(0),ar),
         lambda:core.action_distribution(laws[0],3,1,[None]*4,ar),
         lambda:ar.parse('2/4')]
    rejected=0
    for operation in bad:
        try:
            operation()
        except ValueError:
            rejected+=1
        else:
            raise ValueError('negative qualification unexpectedly accepted')
    return dict(complete=True,breakpoint_cases=breakpoint_cases,policy_cases=policy_cases,
        exact_performance_identities=identities,global_utility_lower_bound_checks=utility_checks,
        joint_safe_policies=joint_safe,nonparent_joint_safe_policies=nonparent_safe,
        expected_rejections=len(bad),actual_rejections=rejected,common_eta=str(eta),
        parent_global_cvar95=str(parent_risk),parent_global_mean=str(mean(parent_mix)),
        directed_envelope=envelope,fixtures=fixture_records,
        actual_model_inputs=0,actual_graph_inputs=0,model_forwards=0,gradient_steps=0,
        arithmetic=ar.summary(),reference_oracle_arithmetic_included_in_CPU_not_operation_counter=True)
