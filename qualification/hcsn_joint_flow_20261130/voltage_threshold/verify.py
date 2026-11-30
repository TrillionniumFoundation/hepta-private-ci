"""Independent augmented-design least squares and voltage-onset fixture."""
import argparse,json
from pathlib import Path
from scipy.linalg import lstsq
import numpy as np
from voltage import read_archive,spike_inventory

def check(raw,result_file):
    with result_file.open() as f: stored=json.load(f)
    errors=[]
    for key,cond in stored["conditions"].items():
        anchor,cut=[int(z.split('=')[1]) for z in key.split(',')]
        rows,_=read_archive(raw,cut,anchor)
        for target in ("slope","threshold"):
            for rec in cond[target]["held_levels"]:
                if rec["status"]!="scored": continue
                sample=[r for r in rows if r["cell"]==rec["cell"] and r[target] is not None]
                ids=np.array([r["trace"] for r in sample]);keep=ids!=rec["trace"]
                X=np.array([r['x'] for r in sample]);Y=np.array([r[target] for r in sample])
                groups=np.unique(ids[keep])
                weights=np.array([1/(len(groups)*np.sum(ids[keep]==g)) for g in ids[keep]])
                for d,name in [(4,'history'),(5,'history_and_current')]:
                    tr=X[keep,:d];rs=X[~keep,:d]
                    mu=np.sum(tr*weights[:,None],0)
                    sd=np.sqrt(np.sum(np.square(tr-mu)*weights[:,None],0))
                    sd[sd<1e-9]=1.
                    design=np.column_stack((np.ones(len(tr)),(tr-mu)/sd))
                    reg=np.column_stack((np.zeros(d),np.sqrt(.01)*np.eye(d)))
                    A=np.vstack((design*np.sqrt(weights[:,None]),reg))
                    b=np.concatenate((Y[keep]*np.sqrt(weights),np.zeros(d)))
                    coeff=lstsq(A,b,lapack_driver='gelsd')[0]
                    yhat=np.column_stack((np.ones(len(rs)),(rs-mu)/sd))@coeff
                    errors.append(abs(rec['mse'][name]-float(np.mean((yhat-Y[~keep])**2))))
    # Rising quadratic has derivative 20 mV/ms at 2.5 ms and V=-30 mV.
    ms=np.arange(-1.,5.,.025)
    v=-55.+4*np.maximum(ms,0.)**2
    spikes=spike_inventory(ms/1000.,v,0,len(ms),.025/1000.,20)
    assert len(spikes)==1 and abs(spikes[0][2]*1000.-2.5)<1e-8
    assert abs(spikes[0][3]+30)<1e-8 and max(errors)<1e-8
    return {"independent_svd_matches":len(errors),"maximum_absolute_per_trace_mse_error":max(errors),
            "parabolic_fixture_onset_ms":spikes[0][2]*1000.,"parabolic_fixture_onset_mV":spikes[0][3]}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("raw",type=Path);p.add_argument("results",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args()
    data=check(a.raw,a.results)
    a.out.write_text(json.dumps(data,indent=2)+"\n")
    print(data)
