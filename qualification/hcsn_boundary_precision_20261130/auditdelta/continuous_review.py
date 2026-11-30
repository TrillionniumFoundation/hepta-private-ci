"""Independently verify wall readout at complete six-frame histories and inside the cube."""
from itertools import product
import json
from pathlib import Path
import numpy as np
from scipy.special import expit,logit

def main():
    target=Path(__file__).resolve().parents[1]/'margin_spectrum'
    table=json.loads((target/'tables.json').read_text())
    g=(np.array(table['full'])-table['center'])/table['scale']
    endpoints=json.loads((target/'conditioning.json').read_text())
    lo=np.array(endpoints['low']);hi=np.array(endpoints['high'])
    grid=np.array(list(product(range(2),repeat=6)))
    n=len(grid); mask=grid.astype(bool)
    def evalraw(u,coordinate,want_deriv=False):
        left=np.where(mask,1-u,u)
        sign=np.where(mask,-1,1)
        if coordinate=='raw_logit':
            p=expit(logit(lo)+(logit(hi)-logit(lo))*left)
            dp=p*(1-p)*(logit(hi)-logit(lo))*sign
        else:p=lo+(hi-lo)*left;dp=(hi-lo)*sign
        weights=np.where(mask[None],p[:,None],1-p[:,None])
        wall=weights.prod(-1)@g
        if not want_deriv:return wall
        jac=np.einsum('mc,c,mcj,jc->mj',weights.prod(-1),g,1/weights,(2*grid-1).T)*dp
        return wall,jac
    bank=np.array([evalraw(x,'probability') for x in grid])
    # Solve using the direct well-posed zero-sum least squares, independently of Walsh.
    mean=np.ones((n,n))/n
    coeff=np.linalg.pinv(bank-bank.mean(0),rcond=1e-13)@(np.eye(n)-mean)
    bias=np.ones(n)/n
    test=np.random.default_rng(37117).uniform(0.02,.98,(64,6))
    result={}
    for coord in ('probability','raw_logit'):
        worst_value=worst_d=0.
        lowest=float("inf"); highest=-lowest; negatives=0
        for u in test:
            wall,jac=evalraw(u,coord,True)
            emitted=wall@coeff+bias
            shape=np.where(mask,u,1-u)
            reference=shape.prod(-1);gref=reference[:,None]*(2*grid-1)/shape
            lowest=min(lowest,float(emitted.min()));highest=max(highest,float(emitted.max()))
            negatives += int((emitted < -1e-10).sum())
            worst_value=max(worst_value,np.max(abs(emitted-reference)))
            worst_d=max(worst_d,np.max(abs(coeff.T@jac-gref)))
        result[coord]=dict(max_logits=worst_value,max_input_jacobian=worst_d,min_interior_score=lowest,max_interior_score=highest,negative_interior_scores=negatives,
                           vertex_error=max(np.max(abs(evalraw(u,coord)@coeff+bias-np.eye(n)[j])) for j,u in enumerate(grid)))
    # Fold the 4 by 4 one-dimensional moment operators into a 4^6 coefficient tensor.
    index=(2*grid[:,None,:]+grid[None,:,:]).dot(4**np.arange(5,-1,-1))
    c=np.empty(4**6)
    c[index]=coeff[:,0,None]*g[None,:]
    c=c.reshape([4]*6)
    for coord in ('probability','raw_logit'):
        integrals=[]
        for order in (16,32,64):
            nodes,weights=np.polynomial.legendre.leggauss(order)
            nodes=(nodes+1)/2;weights=weights/2
            folded=c.copy();prod=np.ones([1]*6)
            for j in range(6):
                transmitted=np.stack([nodes,1-nodes],axis=1)
                if coord=='raw_logit':p=expit(logit(lo[j])+(logit(hi[j])-logit(lo[j]))*transmitted)
                else:p=lo[j]+(hi[j]-lo[j])*transmitted
                local=np.stack([1-p[:,0],p[:,0],1-p[:,1],p[:,1]],axis=1)
                moments=local.T@(weights[:,None]*local)
                shape=[1]*6;shape[j]=4
                prod=prod*(weights@local).reshape(shape)
                folded=np.moveaxis(np.tensordot(moments,folded,axes=(1,j)),0,j)
            em=float((prod*c).sum())
            second=float((folded*c).sum()+2*bias[0]*em+bias[0]**2)
            integrals.append(dict(order=order,mean=bias[0]+em,second=second))
        result[coord]['cubature']=integrals
    result['uniform_first_moment']='1/64 for either sender by bit-reflection symmetry and a zero-sum readout'
    (Path(__file__).resolve().parent/'continuous-review.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
if __name__=='__main__':main()
