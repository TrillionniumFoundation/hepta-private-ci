"""Price every six-step internal history and return only its last endogenous log wall."""
import hashlib
import itertools
import json
from pathlib import Path
import numpy as np
from scipy.special import ndtr

ROOT=Path(__file__).resolve().parent
quote_file=ROOT.parent/'coco_pairs/quotes.json'
quotes=np.asarray(json.loads(quote_file.read_text()))
grid=np.array([.075,.225,.375,.525]);edges=np.array([0.,.15,.30,.45,np.inf]);reset=np.array([0.,.5,.5,0.])
dt=.25;sigma=.23;mu=.08-.02-.5*sigma**2;gain=.2935240822179327;force=np.logaddexp(0,-1.5)

def transition(velocity):
    s=sigma*np.sqrt(dt);a=grid+velocity*dt;b=-grid+velocity*dt
    k=np.exp(-2*velocity*grid/sigma**2)
    fired=ndtr(-a/s)+k*ndtr(b/s)
    def interval(center):
        left=(edges[:-1,None]-center)/s;right=(edges[1:,None]-center)/s
        return np.where(left>0,ndtr(-left)-ndtr(-right),ndtr(right)-ndtr(left)).T
    t=np.column_stack((fired,interval(a)-k[:,None]*interval(b)))
    if t.min()<-1e-11 or np.max(abs(t.sum(1)-1))>1e-11:raise ArithmeticError('invalid killed transition')
    return np.maximum(t,0)/np.maximum(t,0).sum(1,keepdims=True)

def path(bits,put):
    live=reset.copy();refrac=0.;wall=0.;equity,option=reset@quotes.mean(0)
    for b in bits:
        s=np.tanh((2*b-1)+.7*wall+.25*refrac);w=np.log1p(gain*s)
        center=(live@grid)/max(live.sum(),1e-15)
        drift=mu-.7*s+force*np.tanh(equity/20)*(.30-center)-put*force*np.tanh(option/20)+(wall-w)/dt
        points=live@transition(drift)
        live=points[1:]+refrac*reset;refrac=points[0];wall=w
        assert abs(live.sum()+refrac-1)<1e-12
        mark=quotes[0]+(s+1)/2*(quotes[1]-quotes[0]);equity,option=live@mark
    return wall

def main():
    combos=list(itertools.product((0,1),repeat=6))
    full=np.asarray([path(bits,1.) for bits in combos]);off=np.asarray([path(bits,0.) for bits in combos])
    doc=dict(quote_sha256=hashlib.sha256(quote_file.read_bytes()).hexdigest(),full=full.tolist(),off=off.tolist(),center=float(full.mean()),scale=float(full.std()),raw_cut_difference_linf=float(np.max(abs(off-full))))
    (ROOT/'tables.json').write_text(json.dumps(doc,indent=1)+'\n')
if __name__=='__main__':main()
