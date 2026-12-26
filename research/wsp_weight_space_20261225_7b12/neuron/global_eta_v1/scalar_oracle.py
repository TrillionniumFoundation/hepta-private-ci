"""Context-specific exact probability closure and fixed-eta policy pricing."""
from fractions import Fraction as F


def build_closure(machine, circuit, prior, counts):
    """Preserve every complete control/fee identity; check merged posteriors."""
    assert circuit.ordered[0] == (0,F(0))
    assert len(prior)==33 and all(x>=0 for x in prior) and sum(prior,F(0))==1
    posterior=[None]*len(circuit.ordered);posterior[0]=tuple(prior)
    predictions={};terminal_probabilities={};nodes=[]
    for index,token in enumerate(circuit.ordered):
        source=circuit.nodes[token];mass=posterior[index]
        record=dict(state=token[0],fee=token[1],tick=source['tick'],reachable=mass is not None,
                    positive=None,edges={},legal=tuple(sorted({0,4,5}|set(source['branches']))))
        if mass is None:
            counts['closure_zero_reach_nodes']+=1
            nodes.append(record)
            continue
        identity=(source['tick'],tuple((x.numerator,x.denominator) for x in mass))
        if identity not in terminal_probabilities:
            terminal_probabilities[identity]=machine.dot(mass,machine.deadline[source['tick']])
            counts['closure_terminal_probability_evaluations']+=1
        record['positive']=terminal_probabilities[identity]
        assert 0<=record['positive']<=1
        if source['branches']:
            if identity not in predictions:
                predictions[identity]=machine.advance(mass,source['tick'])
                counts['closure_predictive_vectors']+=1
            predicted=predictions[identity]
            assert sum(predicted,F(0))==1
            for action,branches in source['branches'].items():
                edges=[]
                for child_key,emission in branches:
                    child=circuit.ids[child_key];assert child>index
                    q=tuple(machine.checked(x*y) for x,y in zip(predicted,emission))
                    counts['closure_emission_scalar_products']+=33
                    probability=machine.checked(sum(q,F(0)))
                    assert 0<=probability<=1
                    if probability:
                        normalized=tuple(machine.checked(x/probability) for x in q)
                        assert sum(normalized,F(0))==1
                        if posterior[child] is None:
                            posterior[child]=normalized
                        else:
                            assert posterior[child]==normalized,'same complete control state has different posterior'
                            counts['closure_merged_posterior_equalities']+=1
                    else:
                        counts['closure_zero_probability_edges']+=1
                    edges.append((probability,child));counts['closure_conditioned_edges']+=1
                assert sum(p for p,_ in edges)==1
                record['edges'][action]=tuple(edges)
        nodes.append(record);counts['closure_reachable_nodes']+=1
    assert len(nodes)==len(circuit.ordered)
    return nodes


def solve_eta(nodes, eta, *, mean_weight=F(1), hinge_weight=F(5), call_weight=F(1,100),
              resource_weight=F(0), resource_costs=None, counts):
    """Exact deterministic pricing oracle; this function does not solve budget LPs."""
    assert all(type(x) is F for x in (eta,mean_weight,hinge_weight,call_weight,resource_weight))
    assert mean_weight>0 and min(hinge_weight,call_weight,resource_weight)>=0
    assert resource_weight==0 or resource_costs is not None
    values=[None]*len(nodes);policy=[0]*len(nodes);root_values=None
    def utility(reward):
        return mean_weight*reward-hinge_weight*max(-reward-eta,F(0))
    for index in range(len(nodes)-1,-1,-1):
        node=nodes[index]
        if not node['reachable']:
            values[index]=F(0)
            counts['pricing_unreachable_zero_nodes']+=1
            continue
        fee=node['fee'];p=node['positive']
        high,low=utility(1-fee),utility(-1-fee)
        rows={0:utility(-fee)-call_weight,
              4:(1-p)*high+p*low-call_weight,
              5:p*high+(1-p)*low-call_weight}
        for action,edges in node['edges'].items():
            rows[action]=-call_weight+sum((prob*values[child] for prob,child in edges if prob),F(0))
            counts['pricing_probability_value_products']+=sum(bool(prob) for prob,_ in edges)
        assert set(rows)==set(node['legal'])
        if resource_costs is not None:
            for action in rows:
                cost=resource_costs[index][action]
                assert type(cost) is F and cost>=0
                rows[action]-=resource_weight*cost
        best=0
        for action in sorted(rows):
            if rows[action]>rows[best]:best=action
        values[index]=rows[best];policy[index]=best
        counts['pricing_reachable_nodes']+=1
        counts['pricing_legal_actions']+=len(rows)
        if index==0:root_values=rows
    assert root_values is not None
    counts['pricing_eta_completions']+=1
    return dict(root=values[0],root_actions=root_values,policy=tuple(policy))


def policy_pmf(nodes, policy, counts):
    """Joint terminal reward and inclusive decision count, exact rational law."""
    assert len(policy)==len(nodes)
    cache={}
    def visit(index):
        if index in cache:return cache[index]
        node=nodes[index];assert node['reachable']
        action=policy[index];assert action in node['legal']
        fee=node['fee'];p=node['positive'];answer={}
        def add(reward,calls,probability):
            if probability:
                assert probability>0 and 1<=calls<=7
                key=(reward,calls);answer[key]=answer.get(key,F(0))+probability
        if action==0:add(-fee,1,F(1))
        elif action in (4,5):
            win=(1-p) if action==4 else p
            add(1-fee,1,win);add(-1-fee,1,1-win)
        else:
            for probability,child in node['edges'][action]:
                if not probability:continue
                for (reward,calls),conditional in visit(child).items():
                    add(reward,calls+1,probability*conditional)
                    counts['policy_pmf_probability_products']+=1
        assert sum(answer.values(),F(0))==1 and len(answer)<=4096
        cache[index]=answer;counts['policy_pmf_completed_nodes']+=1
        return answer
    return visit(0)


def metrics(pmf, gamma=F(1,4), cost=F(1,100), alpha=F(19,20)):
    assert sum(pmf.values(),F(0))==1
    mean=sum((reward*p for (reward,calls),p in pmf.items()),F(0))
    calls=sum((calls*p for (reward,calls),p in pmf.items()),F(0))
    tail=1-alpha;remaining=tail;total=F(0)
    for (reward,_),probability in sorted(pmf.items(),key=lambda row:row[0][0]):
        take=min(remaining,probability)
        total-=take*reward;remaining-=take
        if not remaining:break
    assert remaining==0
    cvar=total/tail
    return dict(mean=mean,calls=calls,CVaR=cvar,J=mean-gamma*cvar-cost*calls)


def policy_resource(nodes, policy, resource_costs, counts):
    """Expected additive cost under an explicitly supplied execution profile."""
    cache={}
    def visit(index):
        if index in cache:return cache[index]
        node=nodes[index];action=policy[index]
        assert node['reachable'] and action in node['legal']
        value=resource_costs[index][action]
        assert type(value) is F and value>=0
        if action in node['edges']:
            value+=sum((p*visit(child) for p,child in node['edges'][action] if p),F(0))
        cache[index]=value;counts['policy_resource_completed_nodes']+=1
        return value
    return visit(0)
