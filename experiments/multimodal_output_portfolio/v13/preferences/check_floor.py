"""Independent replay and Taylor bounds, including stops, inactive edges and clipping."""
import json
import numpy as np
from feedback import ROOT, IDX, lattice, evaluate
from joint_floor import tables, tree, adjoint, certificate


def test(seed=47501470, rounds=30):
    graph = lattice()
    data = tables(graph)
    rng = np.random.default_rng(seed)
    r, m = 6, 9
    policies = []
    for j in range(r):
        # Random feasible actions with an explicit no-write choice.
        policy = {k:rng.choice([0]+[a+1 for a,*_ in edges],size=(2,1))
                  for k,edges in graph.items()}
        if j==0:
            policy[ROOT][:] = 0
        policies.append(policy)
    actions = np.array([[p[k][:,0] for k in graph] for p in policies])
    replay_error = derivative_error = 0.
    min_slack = np.inf
    for k in range(rounds):
        s = k%2
        tr = tree(data,actions,s)
        score = rng.uniform(.2,.8,(len(IDX),m))
        val,jac,curv,physical = adjoint(tr,score)
        if k<2:
            ref = np.stack([evaluate(graph,score,{n:np.repeat(a,m,axis=1) for n,a in p.items()})[s]
                            for p in policies])
            phys = np.stack([evaluate(graph,score,{n:np.repeat(a,m,axis=1) for n,a in p.items()},risk=None)[s]
                             for p in policies])
            replay_error = max(replay_error,abs(val-ref).max(),abs(physical@score-phys).max())
        e = rng.uniform(-1.,1.,score.shape)
        h = 1.e-6
        fd = (adjoint(tr,score+h*e)[0]-adjoint(tr,score-h*e)[0])/(2*h)
        grad = np.einsum("jtx,xt->jt",jac,e)
        derivative_error = max(derivative_error,abs(grad-fd).max())
        delta = 10.**rng.uniform(-5,-1)
        alt = adjoint(tr,score+delta*e)[0]
        gap = alt[1:]-alt[0]-certificate(val,jac,curv,delta)
        min_slack = min(min_slack,gap.min())
    assert min_slack >= -1.e-10 and derivative_error<2.e-7 and replay_error<1.e-10
    return dict(seed=seed,rounds=rounds,replay_error=replay_error,
                derivative_error=derivative_error,min_slack=min_slack)


if __name__=="__main__":
    print(json.dumps(test(),indent=2,allow_nan=False))
