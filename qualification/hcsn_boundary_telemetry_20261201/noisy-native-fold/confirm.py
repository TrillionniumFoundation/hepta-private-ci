import json
from pathlib import Path
import sys
import numpy as np
from scipy.interpolate import CubicSpline
from study import HOLD,UC,XMAX,simulations

def confirm(root):
    sys.path.insert(0,str(root/'contract-edit'))
    from contract_edit import prices,smooth_contract
    edits=json.loads(Path(__file__).with_name('edits.json').read_bytes())['edits']
    out=[]
    for k,v in enumerate(edits):
        cell,_=smooth_contract(v['recovery'],premium=.08)
        knots=np.linspace(0,XMAX,6001)
        pr=np.array([prices(cell,q) for q in knots])
        H=CubicSpline(knots,knots+.1*pr[:,0]+.6*pr[:,1]**2/(pr[:,1]**2+.03**2))
        result=simulations(H,UC,1e-6,v['target_ratio'],.01,2400,65200+k)
        mean,se=result['mean_active'],result['se']
        out.append(dict(target_ratio=v['target_ratio'],true_rate=v['verified_rate'],rate=1/(HOLD+mean),
            interval=[1/(HOLD+mean+1.96*se),1/(HOLD+mean-1.96*se)],simulation=result))
    return out

if __name__=='__main__':print(json.dumps(confirm(Path(sys.argv[1])),indent=2,allow_nan=False))
