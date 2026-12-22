"""Contact identifiability at two widths and under finite precision."""
from pathlib import Path
import sys,json,numpy as np
from .cell import Cell,norm,star
from ..check import sha
here=Path(__file__).resolve().parent
def derive():
    c=Cell(48)
    alpha=1.5
    output=dict(script=sha(Path(__file__)),cells=sha(here/'cell.py'),cases=[],tails=[])
    for kind in ('individual','common'):
        fn=c.individual if kind=='individual' else c.solve
        for beta in (1.5,6.):
            exp=c.expansion(beta)
            C=exp['money_curvature']*exp['money_shape_coefficient']*norm(0)/4
            for eps in [.02,.005,.001,.0002,.00004]:
                x=np.array([star])
                a=fn(x,beta,eps)
                b=fn(x,beta,2*eps)
                grad=lambda z:[z['xgrad'][0],z['beta_grad'][0]]
                J=np.array([grad(a),grad(b)])
                G=np.array([grad(a),[a['stop_x'][0],a['stop_beta'][0]]])
                z=0. if kind=='individual' else (a['contact'][0]-star)/eps
                event_det=a['beta_grad'][0]*norm(z)/eps
                assert np.linalg.det(J)>0
                assert abs(np.linalg.det(G)-event_det)<1.e-12
                q=np.array([a['delta'][0],b['delta'][0]])
                output['cases'].append(dict(kind=kind,beta=beta,epsilon=eps,
                    actual_det=float(np.linalg.det(J)),scaled=float(np.linalg.det(J)/(2*C*eps**3)),
                    smallest_sigma=float(np.linalg.svd(J,compute_uv=False)[-1]),
                    condition=float(np.linalg.cond(J)),event_pair_det=float(event_det),
                    event_pair_condition=float(np.linalg.cond(G)),
                    direct32_displays_same=bool(np.float32(c.base+q[0])==np.float32(c.base+q[1])),
                    centered32_displays_same=bool(np.float32(q[0])==np.float32(q[1]))))
    for n in (8,16,32,64):
        x,w=np.polynomial.hermite.hermgauss(n)
        grid=np.sqrt(2.)*x
        w=w/np.sqrt(np.pi)
        for k in (2,4,8,12,20):
            width=.02/k
            direct=c.solve(star-.02+width*grid,6.)
            true=c.individual(np.array([star-.02]),6.,width)
            output['tails'].append(dict(nodes=n,depth=k,last_node=float(grid.max()),
                slope_by_fixed_nodes=float(w@direct['xgrad']),exact_slope=float(true['xgrad'][0]),
                no_active_node=bool(np.max(grid)<=k)))
    return output
if __name__=='__main__':
    result=derive()
    out=Path(sys.argv[1]) if len(sys.argv)>1 else here/'RANK.json'
    with out.open('x') as f:json.dump(result,f,indent=2,allow_nan=False)

