"""Same-weight interventions on the two prescribed physical feedback terms."""
import argparse
import json
from pathlib import Path
import sys

import torch
import curve

def main():
    ap=argparse.ArgumentParser()
    for x in ['stage','train','test','out']:ap.add_argument('--'+x,type=Path,required=True)
    a=ap.parse_args();sys.path.insert(0,str(a.stage));torch.set_num_threads(1);torch.set_num_interop_threads(1)
    sets=curve.previous.get_data(a.train,a.test)
    choices=json.loads((a.out/'selections.json').read_text())
    results=[]
    for trial in choices:
        if trial['arm']!='banded':continue
        seed,step=trial['seed'],trial['selected']
        weights=torch.load(a.out/f'{seed}-banded-{step}.pt',weights_only=True)
        model=curve.previous.make_model(seed,None)
        original=None
        for label,gains,remove_flow in [('intact',(),False),('no_equity',(0,),False),('no_put',(1,),False),('no_price',(0,1),False),('no_fire_feedback',(),True)]:
            model.load_state_dict(weights)
            with torch.no_grad():
                for cell in model.cells:
                    for j in gains:
                        cell.force_logits[:,j].fill_(-1000)
                        assert (torch.nn.functional.softplus(cell.force_logits[:,j])==0).all()
                    if remove_flow:cell.flow_feedback.zero_()
            m=curve.previous.evaluate(model,sets[2]);cf=curve.confusion(m)
            z=torch.tensor(m['logits'],dtype=torch.float64);target=sets[2][1]
            pred=z.argmax(-1);ell=torch.nn.functional.cross_entropy(z,target,reduction='none')
            if original is None:original=(pred,ell,z)
            results.append({'seed':seed,'step':step,'intervention':label,'confusion':cf,'correct':m['correct'],'nll':m['nll'],
                            'changed_decisions':int((pred!=original[0]).sum()),'max_logit_change':float((z-original[2]).abs().max()),
                            'per_record_nll_change':(ell-original[1]).tolist(),'predictions':pred.tolist()})
    print(json.dumps(results,indent=2))
if __name__=='__main__':main()
