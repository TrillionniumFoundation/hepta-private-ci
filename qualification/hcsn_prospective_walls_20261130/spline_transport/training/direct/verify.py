"""Cross-check normal-equation writes with an augmented least-squares SVD."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
import scipy.linalg
import torch
import direct

def main():
    p = argparse.ArgumentParser()
    for key in ('stage','train','test','out','long','report'):
        p.add_argument('--'+key,type=Path,required=True)
    a = p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    sys.path.insert(0,str(a.stage))
    xy = direct.prev.get_data(a.train,a.test)
    rows = []
    for seed in (41,83,127):
        for arm in ('random','trained'):
            a.seed,a.arm = seed,arm
            original,*_ = direct.prepare(a)
            written = torch.load(a.out/f'{seed}-{arm}.pt',weights_only=True)
            hidden = [k for k in written if not k.startswith('head.')]
            assert all(torch.equal(written[k],original.state_dict()[k]) for k in hidden)
            f,d,h = [direct.get_features(original,x) for x,y in xy]
            target = np.eye(4)[xy[0][1].numpy()]
            mean,sd = f.mean(0),np.maximum(f.std(0),1e-10)
            x = (f-mean)/sd; avg = target.mean(0)
            rows_aug = np.vstack((target-avg,np.zeros((16,4))))
            values = []
            for lam in (.1,1,10,100):
                xa = np.vstack((x,np.sqrt(lam)*np.eye(16)))
                w = scipy.linalg.lstsq(xa,rows_aug,lapack_driver='gelsd')[0]
                z = 4*((d-mean)/sd@w+avg)
                dev_nll = np.mean(np.logaddexp.reduce(z,axis=1)-z[np.arange(len(z)),xy[1][1].numpy()])
                values.append((dev_nll,lam,w))
            _,lam,w = min(values,key=lambda v:v[:2])
            old = json.loads((a.out/f'{seed}-{arm}-fit.json').read_text())
            test = json.loads((a.out/f'{seed}-{arm}-held.json').read_text())
            assert old['selected']==lam
            a_new = 4*w.T/sd
            b_new = 4*avg-a_new@mean
            a_old,b_old = written['head.weight'].numpy(),written['head.bias'].numpy()
            err_w = np.max(np.abs(a_old-a_new))/max(np.max(np.abs(a_new)),1)
            err_b = np.max(np.abs(b_old-b_new))/max(np.max(np.abs(b_new)),1)
            err_h = np.max(np.abs(4*((h-mean)/sd@w+avg)-np.array(test['logits'])))
            assert max(err_w,err_b)<1e-8 and err_h<1e-9
            rows.append(dict(seed=seed,arm=arm,bitwise_equal_hidden_tensors=len(hidden),
                             augmented_svd_penalty=lam,relative_weight_error=err_w,
                             relative_bias_error=err_b,max_abs_held_logit_error=err_h))
    a.report.write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':main()
