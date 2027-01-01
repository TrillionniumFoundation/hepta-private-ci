"""Independent synthetic complete-path reference; never reads actual inputs."""
from fractions import Fraction as F
from itertools import product


def path_atoms(law,policy,start=0,old=None):
    rows=[]
    def visit(state,mass,fee,history,fallback):
        action=policy[state];history=history+(action,)
        fallback+=int(old is not None and old[state]!=action)
        if action==0:
            rows.append((fee,mass,fee,history,fallback));return
        if action in (4,5):
            p=law['posterior'][state];correct=p if action==5 else 1-p
            for loss,weight in ((fee-1,correct),(fee+1,1-correct)):
                if weight:rows.append((loss,mass*weight,fee,history,fallback))
            return
        for probability,child,charge in law['edges'][state][action]:
            if probability:visit(child,mass*probability,fee+charge,history,fallback)
    visit(start,F(1),F(0),(),0)
    return rows


def measure(rows,field):
    result={}
    for row in rows:
        key=row[field] if field!=3 else F(len(row[3]))
        result[key]=result.get(key,F(0))+row[1]
    return result


def mean(pmf):
    return sum((loss*mass for loss,mass in pmf.items()),F(0))


def h(pmf,eta,cost=F(0)):
    return sum((mass*max(F(0),loss+cost-eta) for loss,mass in pmf.items()),F(0))


def reference(law,policy,eta,old=None):
    rows=path_atoms(law,policy,old=old);pmf=measure(rows,0)
    return dict(loss_pmf=pmf,fee_pmf=measure(rows,2),call_pmf=measure(rows,3),reward_mean=-mean(pmf),
        cvar95=min(point+20*h(pmf,point) for point in pmf),hinge_at_common_eta=h(pmf,eta),
        expected_decisions=sum((mass*len(hist) for _,mass,_,hist,_ in rows),F(0)),
        expected_fallback=sum((mass*fallback for _,mass,_,_,fallback in rows),F(0)),
        expected_task_fee=sum((mass*fee for _,mass,fee,_,_ in rows),F(0)),
        expected_action_counts=[sum((mass*hist.count(a) for _,mass,_,hist,_ in rows),F(0)) for a in range(6)])


def build(edges,posterior,parent,eta):
    n=len(edges);masks=[];table=[]
    for row in edges:
        masks.append([True,row is not None,False,False,True,True])
        table.append([None,row,None,None,None,None])
    law=dict(n=n,masks=masks,edges=table,posterior=posterior)
    tails=[measure(path_atoms(law,parent,start=i),0) for i in range(n)]
    costs=[set() for _ in range(n)];costs[0].add(F(0))
    for i,row in enumerate(edges):
        if row:
            for _,child,charge in row:
                for fee in costs[i]:costs[child].add(fee+charge)
    assert all(costs)
    intervals=[(min(xs),max(xs)) for xs in costs];aa=[];bb=[];gates=[]
    for state,mask in enumerate(masks):
        arow=[];brow=[];bits=0;lo,hi=intervals[state]
        for action,legal in enumerate(mask):
            if not legal:arow.append(None);brow.append(None);continue
            changed=bytearray(parent);changed[state]=action
            edited=measure(path_atoms(law,bytes(changed),start=state),0)
            a=mean(tails[state])-mean(edited)
            points={lo,hi}|{eta-loss for loss in set(tails[state])|set(edited) if lo<=eta-loss<=hi}
            b=max(h(edited,eta,cost)-h(tails[state],eta,cost) for cost in points)
            arow.append(a);brow.append(b)
            if a>=0 and b<=0:bits|=1<<action
        aa.append(arow);bb.append(brow);gates.append(dict(joint_safe_bits=bits))
    law.update(A=aa,B=bb,intervals=intervals,parent_root_value=-mean(tails[0]))
    return law,gates


def all_policies(law):
    return [bytes(row) for row in product(*[[a for a,legal in enumerate(m) if legal] for m in law['masks']])]


def fixtures():
    result=[]
    small=[
        ('chain2',[[(F(1),1,F(1,10))],None],[F(1,2),F(3,4)],bytes([1,4]),F(1)),
        ('merged-fees',[[(F(1,2),1,F(1,10)),(F(1,2),2,F(1,5))],
                        [(F(1),3,F(1,10))],[(F(1),3,F(3,10))],None],
                       [F(2,3),F(1,4),F(3,4),F(1)],bytes([1,1,1,4]),F(1)),
        ('ternary',[[(F(1,3),1,F(0)),(F(1,3),2,F(1,10)),(F(1,3),3,F(1,5))],None,None,None],
                   [F(1,2),F(0),F(1,2),F(1)],bytes([1,4,5,4]),F(5,4)),
        ('zero-support',[[(F(1,2),1,F(1,10)),(F(0),2,F(3,5)),(F(1,2),3,F(1,5))],None,None,None],
                   [F(3,4),F(1,3),F(2,3),F(3,4)],bytes([1,4,4,4]),F(0))]
    for name,edges,p,parent,eta in small:
        law,gates=build(edges,p,parent,eta)
        result.append(dict(name=name,law=law,gates=gates,parent=parent,eta=eta,policies=all_policies(law)))
    edges=[[(F(1),i+1,F(1,100))] for i in range(6)]+[None]
    parent=bytes([1]*6+[4]);law,gates=build(edges,[F(1,2)]*6+[F(3,4)],parent,F(1))
    result.append(dict(name='deadline6',law=law,gates=gates,parent=parent,eta=F(1),
        policies=[parent,bytes(7),bytes([5]*7),bytes([1,1,1,0,5,5,5])]))
    levels=[];cursor=0
    for width in (1,3,9,27,27,27,27):
        levels.append(list(range(cursor,cursor+width)));cursor+=width
    edges=[None]*cursor
    for depth in range(6):
        for offset,state in enumerate(levels[depth]):
            children=levels[depth+1][offset*3:offset*3+3] if depth<3 else [levels[depth+1][offset]]
            edges[state]=[(F(1,len(children)),child,F(1,100)) for child in children]
    parent=bytes(1 if row else 4 for row in edges)
    law,gates=build(edges,[F(2,3)]*cursor,parent,F(21,20))
    upgraded=bytes(1 if row else 5 for row in edges)
    result.append(dict(name='max-prefix-tree',law=law,gates=gates,parent=parent,eta=F(21,20),policies=[parent,upgraded]))
    return result
