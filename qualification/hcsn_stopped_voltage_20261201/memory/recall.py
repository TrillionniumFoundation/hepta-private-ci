"""Adversarial delayed-coordinate recall for native smooth price cells."""
import json
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import least_squares, brentq
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'contract-edit'))
from contract_edit import smooth_contract, prices

cell,_=smooth_contract(.6)
rng=np.random.default_rng(96417)
n,d=12,3
Q,_=np.linalg.qr(rng.normal(size=(d,d)))
v=np.array([.9,-.7,.4])
M=np.array([[.7,.3,-.2],[.4,-.3,.9],[-.2,.6,.4]])
def run(vec):
    prev=np.zeros(d)
    for number in vec:
        margin=.30+.19*np.tanh(.82*Q@prev+v*number)
        pair=np.stack([prices(cell,float(x)) for x in margin])
        prev=.32*prev+M@(pair[:,0]-.8*pair[:,1])
    return prev

def collision(a):
    v=np.concatenate([[1.],a]);return run(v)-run(-v)
start=np.zeros(n-1)
sol=least_squares(collision,start,bounds=(-1,1),ftol=1e-14,xtol=1e-14,gtol=1e-14,max_nfev=80)
x=np.concatenate([[1.],sol.x])
res=collision(sol.x)
if np.linalg.norm(res,np.inf)>1e-9: raise ArithmeticError("No approximate antipodal witness")
test=rng.uniform(-1.,1.,size=(32,n))
def enc(val):return prices(cell,.30+.15*val)[1]
def inv(loss):return (brentq(lambda a:prices(cell,a)[1]-loss,.1,.5,xtol=1e-14)-.30)/.15
bank=np.array([[inv(enc(q)) for q in row] for row in test])
eps=.01
gamma=np.log((n-1)*(2/eps-1))
weight=(np.exp(gamma)-1)/(np.exp(gamma)+n-1)
attention=weight*test+(1-weight)*test.mean(1,keepdims=True)
print(json.dumps(dict(keys=n,state_coordinates=d,history=x.tolist(),terminal=run(x).tolist(),
        negative_terminal=run(-x).tolist(),terminal_max_abs_gap=np.linalg.norm(res,np.inf),
        requested_coordinate=0,correct_values=[1,-1],
        guarded_margin_range=[.11,.49],independently_stored_margins=n,
        bank_max_reconstruction_error=float(np.max(abs(bank-test))),
        attention_logit_gap=gamma,attention_universal_max_error=eps,
        attention_panel_max_error=float(np.max(abs(attention-test)))),indent=2))
