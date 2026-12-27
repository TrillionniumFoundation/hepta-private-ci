"""Two-step analytic price qualification; no checkpoint, encoder or random worlds."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import time
import numpy as np
import price_teacher
import worlds as w


def main(output):
    start=time.process_time();eta=F(1)
    keys=[(0,F(0)),(1,F(1,20))];edges=[[None,None,[(F(1),1,F(1,20))],None,None,None],[None]*6]
    law={'n':2,'masks':[[True,False,True,False,True,True],[True,False,False,False,True,True]],'edges':edges}
    aug={'keys':keys,'index':{k:i for i,k in enumerate(keys)},'edges':edges}
    phi=np.zeros((2,53))
    for i,(_,fee) in enumerate(keys):phi[i,51]=float(w.risk.terms(fee,eta)[1])
    world={'law':law,'posterior':[F(1,2),F(3,5)],'augmented':aug,'phi':phi}
    expected=[(F(0),3*F(1,100),2),(F(1,64),-F(1,800),2),(F(1,16),-F(29,400),1),(F(1,4),-F(13,50),1)]
    rows=[]
    for price,value,calls in expected:
        acts,targets,root,pmf=price_teacher.verified_teacher(world,eta,price,Counter())
        assert root==value and pmf['calls']==calls
        assert acts[0]==(2 if calls==2 else 0) and acts[1]==5
        assert targets[0][1]==F(1,20)-(F(1,100)+price)
        rows.append({'lambda':str(price),'root':str(root),'calls':str(pmf['calls']),'actions':list(acts)})
    result={'completed':True,'fixture':'two step exact deterministic read to noisy terminal','rows':rows,'new_world_samples':0,'encoder_calls':0,'gradient_calls':0,'CPU_seconds':time.process_time()-start}
    output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':
    main(Path(__file__).resolve().parent/'QUALIFICATION.json')
