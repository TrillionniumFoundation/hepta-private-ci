"""Verify whole-sweep latent evidence and absence of within-sweep feedback."""
import json
from pathlib import Path
import numpy as np
from scipy.special import expit,logsumexp
from sweep_calibration import PRIOR,scoring


def main():
    # All windows have the same public inputs; reverse all first-sweep outcomes
    # while withholding them from every prediction in that particular sweep.
    blocks=np.repeat([10,20,30],4);P=np.ones((len(blocks),1));zero=np.zeros(len(blocks))
    law=dict(offset=zero,cf2=zero,cmean=np.ones(len(blocks)),clog=zero)
    n=np.array([1,1,0,1,0,1,0,0,1,1,0,1]);v=dict(P=P,sweep=blocks,c=n)
    theta=np.array([-1.2]);s=2.;q=expit(-1.2+s*np.array([-1.,0.,1.]))
    r=scoring(v,law,theta,s,'adaptive')
    L=n.sum()*np.log(q)+(len(n)-n.sum())*np.log1p(-q);expected=-logsumexp(PRIOR+L)/len(n)
    assert abs(expected-r['sweep_joint_binary_per_window'])<2e-14
    vals=[]
    for yy in [np.ones(4,dtype=int),np.zeros(4,dtype=int)]:
        v0=dict(P=P[:4],sweep=blocks[:4],c=yy)
        z=scoring(v0,{k:a[:4] for k,a in law.items()},theta,s,'adaptive')
        vals.append(z['first_pred']);assert abs(z['first_pred']-4*(np.exp(PRIOR)@q))<1e-13
    assert vals[0]==vals[1]
    reversed_score=scoring(dict(v,sweep=40-blocks),law,theta,s,'adaptive')
    assert abs(expected-reversed_score['sweep_joint_binary_per_window'])<2e-14
    output=dict(all_sweep_joint_direct=expected,online=r['sweep_joint_binary_per_window'],
       reversed_sweep_joint=reversed_score['sweep_joint_binary_per_window'],first_sweep_predicted_with_reversed_labels=vals,
       mean_online_window_nll=r['binary'],mean_reverse_window_nll=reversed_score['binary'])
    Path('sweep_causality_check.json').write_text(json.dumps(output,indent=2)+'\n')


if __name__=='__main__':main()
