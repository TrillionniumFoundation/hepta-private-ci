#!/usr/bin/env python3
"""Terminal-utility adjoint with fixed policy, chance law, posterior, eta and fees.

The returned weights are dV/dU. A separate VJP through true generated quality
is required for dV/dtheta. These weights are not a BSDE Z or an actor gradient.
"""
import math
from numbers import Integral
from risk_reference import ce, ce_value_gradient

def _integer(x,name,minimum=0):
    if isinstance(x,bool) or not isinstance(x,Integral) or x<minimum:
        raise ValueError("invalid "+name)
    return int(x)

def _distribution(values):
    p=tuple(float(x) for x in values)
    ce((0.,)*len(p),0.,p)
    total=math.fsum(p)
    return tuple(x/total for x in p)

def fixed_policy_adjoint(utilities,posterior,policy,children,depths,eta_by_depth,
                         action_macs,*,budget,initial_mac,price,
                         coin_probabilities=(.5,.5),terminal_eta=None):
    p=_distribution(posterior); coins=_distribution(coin_probabilities)
    u=tuple(tuple(float(x) for x in row) for row in utilities)
    if not u or any(len(row)!=len(p) for row in u):
        raise ValueError("utility/support shape")
    if any(not math.isfinite(x) for row in u for x in row):
        raise ValueError("nonfinite utility")
    count=len(u)
    depth=tuple(_integer(x,"depth") for x in depths)
    if len(depth)!=count or depth[0]!=0: raise ValueError("root/depth shape")
    eta=tuple(float(x) for x in eta_by_depth)
    if not eta or any(not math.isfinite(x) or x<0 for x in eta) or max(depth)>=len(eta):
        raise ValueError("eta/depth profile")
    terminal_eta=eta[-1] if terminal_eta is None else float(terminal_eta)
    if not math.isfinite(terminal_eta) or terminal_eta<0: raise ValueError("terminal eta")
    costs=tuple(_integer(x,"action MAC") for x in action_macs)
    if not costs: raise ValueError("empty actions")
    budget=_integer(budget,"budget"); initial=_integer(initial_mac,"initial MAC")
    price=float(price)
    if initial>budget or not math.isfinite(price) or price<0: raise ValueError("budget/price")
    actions=tuple(_integer(x,"policy",-2) for x in policy)
    if len(actions)!=count or any(a>=len(costs) for a in actions): raise ValueError("policy shape/domain")
    graph=tuple(tuple(tuple(_integer(j,"child",-1) for j in branch) for branch in row) for row in children)
    if len(graph)!=count or any(len(row)!=len(costs) for row in graph): raise ValueError("graph shape")
    parents=[0]*count
    for i,row in enumerate(graph):
        for branch in row:
            if len(branch)!=len(coins): raise ValueError("chance graph shape")
            if any(j<0 for j in branch):
                if any(j!=-1 for j in branch): raise ValueError("partial missing branch")
                continue
            for j in branch:
                if not i<j<count or depth[j]!=depth[i]+1: raise ValueError("noncausal edge")
                parents[j]+=1
    if parents!=[0]+[1]*(count-1): raise ValueError("graph is not a rooted unmerged tree")
    reached=[False]*count; reached[0]=True
    spent=[None]*count; spent[0]=initial
    physical_mass=[0.]*count; physical_mass[0]=1.
    terminals=[]; visited=[]
    for i in range(count):
        if not reached[i]: continue
        visited.append(i); a=actions[i]
        if a==-2: raise ValueError("reachable infeasible policy sentinel")
        if a==-1:
            terminals.append(i); continue
        after=spent[i]+costs[a]
        if after>budget: raise ValueError("selected policy exceeds budget")
        if any(j<0 for j in graph[i][a]): raise ValueError("selected missing action")
        for j,q in zip(graph[i][a],coins):
            if q:
                reached[j]=True; spent[j]=after
                physical_mass[j]=physical_mass[i]*q
    values=[None]*count; local_coin=[None]*count; local_hidden=[None]*count
    for i in reversed(visited):
        a=actions[i]
        if a==-1:
            values[i]=ce(u[i],terminal_eta,p)
            local_hidden[i]=ce_value_gradient(u[i],terminal_eta,p)
        else:
            child_values=tuple(values[j] if reached[j] else 0. for j in graph[i][a])
            values[i]=ce(child_values,eta[depth[i]],coins)-price*costs[a]
            local_coin[i]=ce_value_gradient(child_values,eta[depth[i]],coins)
    adj=[0.]*count; adj[0]=1.
    weights=[[0.]*len(p) for _ in range(count)]
    for i in visited:
        a=actions[i]
        if a==-1:
            weights[i]=[adj[i]*w for w in local_hidden[i]]
        else:
            for j,w in zip(graph[i][a],local_coin[i]):
                if w: adj[j]+=adj[i]*w
    expected=initial+math.fsum(physical_mass[i]*costs[actions[i]]
                              for i in visited if actions[i]>=0)
    return dict(root_value=values[0]-price*initial,node_values=tuple(values),
                utility_weights=tuple(tuple(row) for row in weights),
                node_adjoint=tuple(adj),local_coin_weights=tuple(local_coin),
                local_hidden_weights=tuple(local_hidden),visited_nodes=tuple(visited),
                terminal_nodes=tuple(terminals),physical_reach_probability=tuple(physical_mass),
                spent_by_node=tuple(spent),expected_generation_mac=expected,
                maximum_generation_mac=max(spent[i] for i in terminals),
                action_mac_derivatives=tuple(-price*adj[i] if reached[i] and actions[i]>=0 else 0.
                                             for i in range(count)),
                initial_mac_derivative=-price,
                weights_sum=math.fsum(v for row in weights for v in row))

