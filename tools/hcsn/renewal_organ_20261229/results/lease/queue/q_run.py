"""CPU verification, deterministic replay and admission gate receipts."""
from fractions import Fraction as F
from pathlib import Path
import sys,os,tempfile,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from q_core import FEATURES,SPEC,W,PINS,load,sha,need
from q_math import Analytic,expbox,P,S
from q_cert import verify,small
from q_guard import interactive
from q_sched import pricebook,GUARD
from q_box import box

def coefficients(m,rad):
    # Compare the actual library coefficients to exact real-time controls.
    ticks={F(1)}|{1+d*r for d in (-1,1)for r in rad}
    worst=F()
    for h in ticks:
        x=-float(h)*m.rates
        for scale,e,b in zip(m.rates,np.exp(x),-np.expm1(x)):
            lo,hi=expbox(F(float(scale))*h)
            for v in (F(float(e)),1-F(float(b))):
                worst=max(worst,abs(v-F(lo,P)),abs(v-F(hi,P)))
    need(worst<F(1,1<<48),'coefficient precision')
    return dict(dt=len(ticks),values=len(ticks)*30,worst=float(worst))
def main(base,tmp):
    m=load(base,tmp)
    identity=m.history()
    need(identity==(FEATURES,SPEC),'event identity')
    need(np.max(abs(W).sum(1))<1.01 and np.max(abs(W[:,64:68]).sum(1))<.01,'readout norm')
    table=Analytic(m)
    radii=[F('.02'),F('.0202092'),F('.0202095'),F('.03'),F('.05')]
    clocks={str(r):box(table,r)for r in radii}
    need(all(v['ok']for v in clocks[str(radii[1])])and clocks[str(radii[2])][1]['native']<0,'radius')
    short=small(table,F('.05'),2,pricebook(table,F('.05'),2))
    case={};roll={}
    for C in (1,2):
        for periodic in (False,True):
            r=F(1,20)
            label=f'{C}x{14 if periodic else 16}'
            cert=verify(table,r,C,periodic)
            case[label]=cert
            if periodic:roll[label]=interactive(m,cert['raw'],C,cert['ban'],r)
    case['2x16_three_percent']=verify(table,F(3,100),2)
    return dict(pins=PINS,features=FEATURES,spec=SPEC,readout_f32=sha(W.astype('<f4').tobytes()),
            package=[sys.version.split()[0],np.__version__],arithmetic_scale=S,implementation_guard=GUARD/S,
            exp_checks=coefficients(m,radii),reference_scores=(m.Y*(m.F@W.T)).min(axis=0).tolist(),
            continuous=clocks,small_exhaustive=short,edits=case,feedback=roll,hia_calls=m.k.calls)
if __name__=='__main__':
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        report=main(Path(sys.argv[1]),Path(tmp))
        print(json.dumps(report,sort_keys=True,allow_nan=False,separators=(',',':')))
