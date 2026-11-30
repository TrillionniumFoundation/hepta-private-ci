"""Numerical obstruction to compiling the hard conditional with a fixed interior sender."""
import argparse
import json
from pathlib import Path
import numpy as np
from study import BITS_WEIGHTS, fit_partition, read_data, store_native


def run(root):
    tr,val,test,_,_=read_data(root)
    p,q,bits,_=fit_partition(tr)
    eta=.02
    channel=np.array([[1-eta,eta],[eta,1-eta]])
    t=np.array([[1.]])
    for _ in range(6):t=np.kron(t,channel)
    inverse=np.linalg.solve(t,q)
    prior=(np.bincount(tr[:,6],minlength=27)+.5)/(len(tr)+13.5)
    lam=float(np.max(np.where(inverse<0, -inverse/np.where(inverse<0,prior-inverse,1),0)))
    safe=lam+1.e-9
    adjusted=(1-safe)*inverse+safe*prior
    target=(1-safe)*q+safe*prior
    assert adjusted.min()>0 and np.max(abs(adjusted.sum(1)-1))<1.e-12
    assert np.max(abs(t@adjusted-target))<1.e-12
    def loss(table,rows):
        result=0
        for start in range(0,len(rows),8192):
            batch=rows[start:start+8192]
            word=bits[batch[:,:6]]@BITS_WEIGHTS
            result-=np.log2(table[word,batch[:,6]]).sum()
        return float(result/len(rows))
    return dict(negative_corner_entries=int((inverse<0).sum()),total_corner_entries=inverse.size,
                smallest_required=float(inverse.min()),max_row_mass_error=float(abs(inverse.sum(1)-1).max()),
                hard_target_reconstruction_error=float(abs(t@inverse-q).max()),
                minimum_global_prior_shrinkage=lam,used_for_strict_positivity=safe,
                minimum_feasible_entry=float(adjusted.min()),validation_bits=loss(target,val),
                test_bits=loss(target,test),ordinary_hard_table_loss=loss(q,test),
                directly_smoothed_soft_table_loss=loss(t@q,test),
                physical_validation_error=store_native(p,adjusted,val[:96,:6],"shrunk.pt"))

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--data",type=Path,required=True);ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args();a.out.write_text(json.dumps(run(a.data),indent=2)+"\n")
