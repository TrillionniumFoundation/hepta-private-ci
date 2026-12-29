"""Independent feature reconstruction after the archive is closed."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from issue import HERE, N, WINDOW, STRIDE, PROTOCOL, sha, check, np, streams, EXPERTS
from evaluate import material

FLAGS=['-std=c++17','-Wall','-Wextra','-Werror','-O3','-ffp-contract=off']


def cross(repo,archive,receipt):
    report=json.loads(receipt.read_bytes())
    values,y,truth,p=material(repo,archive,report)
    source=streams(repo)
    # Never convert the unused suffix to numerical values.
    n=report['receipt']['parsed']
    x=np.array([[[float(k) for k in r.split(b',')[1:]] for r in station[:n]] for station in source],dtype='<f8')
    c=HERE/'independent.cpp'
    peaks=np.zeros(10)
    norm=np.zeros(10)
    m=s=0.
    total=0
    with TemporaryDirectory() as scratch:
        binary=Path(scratch)/'verify'
        subprocess.run(['g++',*FLAGS,str(c),'-o',str(binary)],check=True)
        for start in range(0,N,24):
            index=np.arange(start,min(start+24,N))
            t=STRIDE*index[:,None]+np.arange(WINDOW)
            h=x[:,t].transpose(1,0,2,3)
            raw=subprocess.run([str(binary)],input=h.tobytes(),stdout=subprocess.PIPE,check=True,timeout=60)
            z=np.frombuffer(raw.stdout,dtype='<f8').reshape(len(index),2,32,7)
            check(np.isfinite(z).all(),'output')
            m=max(m,float(np.max(abs(z[:,:,0:1]-values[index,...,0]))))
            s=max(s,float(np.max(abs(z[:,:,1:2]-values[index,...,1]))))
            candidates=z[:,:,2:].reshape(len(index),2,3,10,7).swapaxes(-2,-1)
            expect=values[index,...,2:12]
            error=abs(candidates-expect)
            peaks=np.maximum(peaks,error.max(axis=(0,1,2,3)))
            norm=np.maximum(norm,(error/(1+abs(expect))).max(axis=(0,1,2,3)))
            total+=candidates.size
    transformed=(values[...,2:12]-values[...,0:1])/values[...,1:2]
    forecast=np.clip(.5+.5*transformed/(1+abs(transformed)),1/16,15/16)
    gap=float(np.max(abs(forecast-p[...,:10])))
    return dict(plan=PROTOCOL,flags=FLAGS,cpp=sha(c.read_bytes()),issue=sha(receipt.read_bytes()),
                raw_values=total,mean_peak=m,sd_peak=s,transform_peak=gap,
                abs_peak=dict(zip(EXPERTS[:10],peaks.tolist())),
                scaled_peak=dict(zip(EXPERTS[:10],norm.tolist())),
                verified=bool(max(m,s,gap,max(norm))<1e-9),neural_replay_in_cpp=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt'):
        cli.add_argument(name,type=Path)
    a=cli.parse_args()
    print(json.dumps(cross(a.inputs,a.private,a.receipt),indent=2,sort_keys=True,allow_nan=False))
