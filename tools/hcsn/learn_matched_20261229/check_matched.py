"""Independent scalar candidate, credit, calibration and score reconstruction."""
import argparse
from pathlib import Path
import json
import subprocess
from tempfile import TemporaryDirectory
from energy import HERE,METHODS,LEADS,WINDOW,STRIDE,check,sha,np
from evaluate_matched import recover
from independent import FLAGS

COLUMNS=('mass','kkt','analytic','diag','native','old','frames','base_unclipped','combined',
         'alpha','innovation','same_hidden','five_slot','feature_norm_excess','physical_minus_hidden')


def scalar(z,actual,scores):
    n=len(z)
    data=np.concatenate([z,actual[...,None]],axis=2).astype('<f8')
    check(data.shape==(n,3,118),'C++ record')
    code=HERE/'scalar.cpp'
    with TemporaryDirectory() as d:
        binary=Path(d)/'scalar'
        subprocess.run(['g++',*FLAGS,str(code),'-o',str(binary)],check=True)
        out=subprocess.run([str(binary)],input=data.tobytes(),stdout=subprocess.PIPE,timeout=90,check=True)
    numbers=np.frombuffer(out.stdout,dtype='<f8')
    check(numbers[0]==n and np.isfinite(numbers).all(),'scalar')
    data=numbers[1:].reshape(3,52)
    check(np.all(data[:,0]==n-n//32),'supervised')
    errors=data[:,1:16].max(axis=0)
    discrepancy=float(np.max(abs(data[:,16:]-scores)))
    check(max(errors[:-1])<1e-9 and errors[-1]<1e-5 and discrepancy<1e-12,'coefficients')
    return dict(source=sha(code.read_bytes()),steps=n,coordinates=36*n,scores=int(scores.size),
                score_gap=discrepancy,peaks=dict(zip(COLUMNS,errors.tolist())),passed=True)


def primitives(values,z):
    n=len(z)
    peak=np.zeros(10)
    relative=np.zeros(10)
    center=spread=0.
    code=HERE/'candidate.cpp'
    with TemporaryDirectory() as d:
        binary=Path(d)/'candidate'
        subprocess.run(['g++',*FLAGS,str(code),'-o',str(binary)],check=True)
        for start in range(0,n,16):
            ids=np.arange(start,min(start+16,n))
            batches=values[STRIDE*ids[:,None]+np.arange(WINDOW)].astype('<f8')
            out=subprocess.run([str(binary)],input=batches.tobytes(),stdout=subprocess.PIPE,timeout=90,check=True)
            predicted=np.frombuffer(out.stdout,dtype='<f8').reshape(len(ids),32,7)
            check(np.isfinite(predicted).all(),'candidates')
            center=max(center,float(abs(predicted[:,0:1,0]-z[ids,:,0]).max()))
            spread=max(spread,float(abs(predicted[:,1:2,0]-z[ids,:,1]).max()))
            expected=z[ids,:,2:12]
            error=abs(predicted[:,2:,0].reshape(len(ids),3,10)-expected)
            peak=np.maximum(peak,error.max(axis=(0,1)))
            relative=np.maximum(relative,(error/(1+abs(expected))).max(axis=(0,1)))
    check(max(max(relative),center,spread)<1e-9,'base estimates')
    return dict(source=sha(code.read_bytes()),values=n*30,center=center,spread=spread,
                absolute=dict(zip(METHODS[:10],peak.tolist())),scaled=dict(zip(METHODS[:10],relative.tolist())),
                passed=True)


def run(inputs,private,receipt,results):
    _,values,z,actual,_,_=recover(inputs,private,receipt)
    summary=json.loads(results.read_bytes())
    check(summary['issued']==sha(receipt.read_bytes()),'results')
    scores=np.column_stack([summary['scores'][k]['leads'] for k in METHODS])
    return dict(issued=summary['issued'],scores=sha(results.read_bytes()),flags=FLAGS,leads=LEADS,
                coefficients=scalar(z,actual,scores),candidates=primitives(values,z),reran_backbone=False,
                reran_hia=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt','results'):cli.add_argument(name,type=Path)
    args=cli.parse_args()
    print(json.dumps(run(args.inputs,args.private,args.receipt,args.results),indent=2,sort_keys=True,allow_nan=False))
