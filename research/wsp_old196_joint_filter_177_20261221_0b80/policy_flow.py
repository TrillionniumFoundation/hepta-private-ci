"""Bounded full root-trajectory payoff evaluation, preserving canonical fee history."""
from fractions import Fraction as F
from filter_rule import need

MAX_NODES=121
MAX_LEAVES=27
MAX_ATOMS=54


def add_atom(pmf, value, mass, ar, cap=MAX_ATOMS):
    ar.check(value);ar.check(mass);need(mass>=0,'nonnegative exact probability')
    if not mass:return
    need(value in pmf or len(pmf)<cap,'complete finite support; no pruning')
    pmf[value]=ar.add(pmf.get(value,F(0)),mass)


def mean_value(pmf,ar):
    return ar.total(ar.mul(value,mass) for value,mass in pmf.items())


def validate(pmf,ar):
    need(0<len(pmf)<=MAX_ATOMS and all(mass>0 for mass in pmf.values()),'complete positive atoms')
    need(ar.total(pmf.values())==1,'complete root probability one')


def cvar95(pmf,ar):
    remaining=F(1,20);weighted=F(0)
    for loss in sorted(pmf,reverse=True):
        take=min(remaining,pmf[loss])
        weighted=ar.add(weighted,ar.mul(loss,take));remaining=ar.sub(remaining,take)
        if not remaining:break
    need(remaining==0,'exact partial-atom upper tail filled')
    return ar.mul(F(20),weighted)


def hinge(pmf,eta,ar):
    return ar.total(ar.mul(mass,max(F(0),ar.sub(loss,eta))) for loss,mass in pmf.items())


def root_flow(law,policy,ar,eta,*,old_policy=None):
    n=law['n'];need(type(policy) is bytes and len(policy)==n,'complete fixed policy')
    need(old_policy is None or type(old_policy) is bytes and len(old_policy)==n,'optional original arm')
    # The full tree is intentionally not merged by state. Different fee histories survive.
    stack=[(0,F(0),F(1),0,0)]
    losses={};fees={};calls={};action_mass=[F(0)]*6
    nodes=leaves=edges=0;maximum_depth=maximum_branch_depth=0
    expected_calls=expected_fallback=expected_fee_edges=F(0)
    sum_A=sum_B=F(0)
    while stack:
        ar.budget()
        state,fee,mass,depth,branches=stack.pop()
        nodes+=1;need(nodes<=MAX_NODES and depth<=6 and branches<=3,'deadline/read-budget prefix bound')
        need(0<=state<n and mass>0 and fee>=0,'positive root path')
        low,high=law['intervals'][state]
        need(low<=fee<=high,'actual canonical fee inside saved all-path interval')
        action=policy[state];need(action<6 and law['masks'][state][action],'original legal selected action')
        expected_calls=ar.add(expected_calls,mass)
        action_mass[action]=ar.add(action_mass[action],mass)
        if old_policy is not None and old_policy[state]!=action:
            expected_fallback=ar.add(expected_fallback,mass)
        sum_A=ar.add(sum_A,ar.mul(mass,law['A'][state][action]))
        sum_B=ar.add(sum_B,ar.mul(mass,law['B'][state][action]))
        maximum_depth=max(maximum_depth,depth);maximum_branch_depth=max(maximum_branch_depth,branches)
        if action in (0,4,5):
            leaves+=1;need(leaves<=MAX_LEAVES,'complete terminal path bound')
            add_atom(fees,fee,mass,ar);add_atom(calls,F(depth+1),mass,ar)
            if action==0:
                add_atom(losses,fee,mass,ar)
            else:
                correct=law['posterior'][state] if action==5 else ar.sub(F(1),law['posterior'][state])
                need(0<=correct<=1,'same stored own posterior')
                add_atom(losses,ar.sub(fee,F(1)),ar.mul(mass,correct),ar)
                add_atom(losses,ar.add(fee,F(1)),ar.mul(mass,ar.sub(F(1),correct)),ar)
            continue
        row=law['edges'][state][action]
        need(type(row) is list and 1<=len(row)<=3,'at most failure/zero/one observation outcomes')
        need(ar.total(p for p,_,_ in row)==1,'original row exact mass')
        positive=[edge for edge in row if edge[0]>0]
        next_branches=branches+int(len(positive)>1)
        need(next_branches<=3,'at most three nontrivial completion branches')
        for probability,child,charge in reversed(positive):
            need(state<child<n and charge>=0,'strict original forward fee edge')
            next_mass=ar.mul(mass,probability)
            expected_fee_edges=ar.add(expected_fee_edges,ar.mul(next_mass,charge))
            stack.append((child,ar.add(fee,charge),next_mass,depth+1,next_branches));edges+=1
    for pmf in (losses,fees,calls):validate(pmf,ar)
    reward=-mean_value(losses,ar);expected_fee=mean_value(fees,ar)
    need(mean_value(calls,ar)==expected_calls==ar.total(action_mass),'independent terminal/path call identity')
    need(expected_fee==expected_fee_edges,'terminal versus edge-weighted exact fee identity')
    need(ar.sub(reward,law['parent_root_value'])==sum_A,'full trajectory mean versus saved parent-advantage identity')
    return dict(loss_pmf=losses,fee_pmf=fees,call_pmf=calls,reward_mean=reward,
        cvar95=cvar95(losses,ar),hinge_at_common_eta=hinge(losses,eta,ar),
        expected_decisions=expected_calls,expected_fallback=expected_fallback,expected_task_fee=expected_fee,
        expected_action_counts=action_mass,weighted_A=sum_A,weighted_B_upper=sum_B,
        nodes=nodes,edges=edges,terminal_paths=leaves,loss_atoms=len(losses),
        max_depth=maximum_depth,max_branch_depth=maximum_branch_depth)


def verify_hinge_bound(candidate,parent,ar,*,filtered):
    delta=ar.sub(candidate['hinge_at_common_eta'],parent['hinge_at_common_eta'])
    need(delta<=candidate['weighted_B_upper'],'actual root hinge difference below summed saved B')
    if filtered:
        need(candidate['reward_mean']>=parent['reward_mean'] and delta<=0 and
             candidate['weighted_A']>=0 and candidate['weighted_B_upper']<=0,
             'fixed all-state filter exact mean/common-eta acceptance')
    return dict(mean_delta=ar.sub(candidate['reward_mean'],parent['reward_mean']),
        cvar95_delta=ar.sub(candidate['cvar95'],parent['cvar95']),common_eta_hinge_delta=delta,
        weighted_B_upper=candidate['weighted_B_upper'],filtered_contract_verified=filtered)


def payoff_atoms(loss_pmf):
    return [dict(payoff=str(-loss),mass=str(loss_pmf[loss])) for loss in sorted(loss_pmf)]
