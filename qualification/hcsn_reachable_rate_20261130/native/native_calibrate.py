"""Independent temperature calibration on 400 equally budgeted additional training labels."""
import argparse
import hashlib
import json
from pathlib import Path
import time

from native_compare import EncoderAndHead,evaluate,metrics,split,study,torch,np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp


def fit_scale(a,y):
    def nll(mult):
        x=mult*a
        return float(np.mean(logsumexp(x,axis=1)-x[np.arange(len(y)),y]))
    fitted=minimize_scalar(nll,bounds=(.001,100.),method='bounded',options={'xatol':1e-10})
    if not fitted.success:
        raise ValueError(fitted.message)
    return min((.001,1.,float(fitted.x),100.),key=nll)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    x,y,held,target,_=study.read_inputs(args.data)
    record={}
    for seed in (71,137,263):
        ids,dev=split(seed,x,y)
        unused=np.setdiff1d(np.arange(len(y)),np.concatenate((ids.reshape(-1),dev)))
        gen=np.random.default_rng(seed+91000)
        calib=np.concatenate([gen.choice(unused[y[unused].numpy()==i],40,replace=False) for i in range(10)])
        assert len(set(calib))==400 and not np.intersect1d(calib,np.concatenate((ids.reshape(-1),dev))).size
        analysis={}
        choices=json.loads((args.out/str(seed)/'selection.json').read_text())
        for family in ('direct','bp','hybrid'):
            chosen=choices[family+'_selected']
            start=time.perf_counter()
            checkpoint=Path(chosen['path'])
            assert hashlib.sha256(checkpoint.read_bytes()).hexdigest()==chosen['sha256']
            net=EncoderAndHead()
            net.load_state_dict(torch.load(checkpoint,weights_only=True))
            logits,_=evaluate(net,x[calib],y[calib])
            scaled=fit_scale(logits.numpy(),y[calib].numpy())
            fit_seconds=time.perf_counter()-start
            held_logits,raw=evaluate(net,held,target)
            calibrated=metrics(held_logits*scaled,target)
            assert calibrated['correct']==raw['correct']
            analysis[family]={'scale':scaled,'raw':raw,'calibrated':calibrated,'restore_capture_and_temperature_seconds':fit_seconds}
        record[str(seed)]={'calibration_ids_sha256':hashlib.sha256(calib.astype('<i8').tobytes()).hexdigest(),'results':analysis}
    (args.out/'calibration.json').write_text(json.dumps(record,indent=2)+'\n')


if __name__=='__main__':
    main()
