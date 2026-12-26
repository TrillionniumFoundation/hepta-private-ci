"""A terminal is admissible only if the permitted feedback identifies the reward vector."""
from fractions import Fraction as F

from . import identify as i

z,p,c,check = i.z,i.p,i.c,i.check


def solve(support,mode):
    order,roots = support.dag
    ends = support.admissible[mode]
    values,actions = [],{}
    for node in order:
        s,w = node.state,node.mass
        q,b = s.bought
        choices = {}
        for mask in ends[s]:
            choices[mask] = z.Result(node.labels[mask],s.j*w,q*w,b*w)
        for action,kids in node.outgoing.items():
            choices[action] = z.merge(values,kids)
        check(bool(choices))
        def rank(action):
            result = choices[action]
            return result.score(c.FEE),-2*result.reads-result.bits,-result.bits
        pick = max(choices,key=rank)
        actions[s] = pick
        values.append(choices[pick])
    return z.merge(values,roots),actions


def verify(support,mode,policy):
    order,roots = support.dag
    accum = []
    tested,rejected = 0,0
    for node in order:
        s = node.state
        classes = support.by_state[s]
        values = {}
        for mask in range(1<<s.j):
            # Test the relation by pairs of supported labels, independently of decoder construction.
            impossible = any(len(ids)>1 for ids in classes.values())
            if mode=="binary":
                impossible |= any((mask==x)==(mask==y) and classes[x]!=classes[y]
                                  for x in classes for y in classes)
            check(impossible==(mask not in support.admissible[mode][s]))
            if impossible:
                rejected += 1
            else:
                values[mask] = 100*node.labels[mask]
        for action,kids in node.outgoing.items():
            cost = 2 if action==z.READ else 1
            values[action] = sum(accum[k] for k in kids)-node.mass*cost
        check(policy[s] in values and values[policy[s]]==max(values.values()))
        accum.append(values[policy[s]])
        tested += len(values)
    return F(sum(accum[k] for k in roots),100*p.TOTAL),dict(audited=tested,rejected=rejected)


def interact(device,support,mode,policy):
    s = device.start()
    for _ in range(8):
        action = policy[s]
        if action>=0:
            ok,label,bill = device.finish(action)
            check((label is None)==(mode=="binary"))
            key = label if mode=="label" else ok
            index = support.admissible[mode][s][action][key]
            check(bill==2*s.j+sum(s.bought))
            return support.dictionary[index],(ok,s.j,*s.bought)
        s = s.advance(action,device.call(action))
    raise AssertionError("did not stop")


def evaluate(rows,support,mode,policy):
    values = [0,0,0,0]
    for x,weight in rows.items():
        decoded,result = interact(i.t.s.Device(x,mode=="label"),support,mode,policy)
        check(decoded==support.dictionary[support.vectors[x]])
        values = [n+w*weight for n,w in zip(values,result,strict=True)]
    return z.Result(*values)
