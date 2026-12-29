"""Verify all primitive forecasts with the previous C++ scalar kernel and a lag substitution."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess
from bike import ETT, N, EXPERTS, WINDOW, STRIDE, check, source, np, sha
from assess import unpack
from independent import FLAGS

KERNEL='9006eb41a2f2f826de58bdb0460c01378daff3e6a9ae23e55f23c9524612fba8'


def validate(inputs,private,receipt):
    meta,z,_,_,_=unpack(inputs,private,receipt)
    records=source(inputs)[:meta['receipt']['count']]
    visible=np.asarray([[float(v) for v in r.split(b',')[-7:]] for r in records],dtype='<f8')
    code=(ETT/'independent.cpp').read_bytes()
    old=b'x[671+h-24][k]'
    check(sha(code)==KERNEL and code.count(old)==1,'fixed evaluator')
    revised=code.replace(old,b'x[671+h-(h==24?48:24)][k]')
    absolute=np.zeros(10)
    scaled=np.zeros(10)
    location=spread=0.
    count=0
    with TemporaryDirectory() as d:
        src=Path(d)/'bike.cpp'
        exe=Path(d)/'bike'
        src.write_bytes(revised)
        subprocess.run(['g++',*FLAGS,str(src),'-o',str(exe)],check=True)
        for i in range(0,N,20):
            ids=np.arange(i,min(i+20,N))
            series=visible[ids[:,None]*STRIDE+np.arange(WINDOW)]
            run=subprocess.run([str(exe)],input=series.tobytes(),stdout=subprocess.PIPE,check=True,timeout=60)
            result=np.frombuffer(run.stdout,dtype='<f8').reshape(len(ids),32,7)
            check(np.isfinite(result).all(),'output')
            location=max(location,float(np.max(abs(result[:,0:1]-z[ids,...,0]))))
            spread=max(spread,float(np.max(abs(result[:,1:2]-z[ids,...,1]))))
            predictions=result[:,2:].reshape(len(ids),3,10,7).swapaxes(-2,-1)
            expected=z[ids,...,2:12]
            gap=abs(predictions-expected)
            absolute=np.maximum(absolute,gap.max(axis=(0,1,2)))
            scaled=np.maximum(scaled,(gap/(1+abs(expected))).max(axis=(0,1,2)))
            count+=expected.size
    return dict(issued=sha(receipt.read_bytes()),source=KERNEL,variant=sha(revised),flags=FLAGS,
                estimates=count,location_max=location,spread_max=spread,
                abs_max=dict(zip(EXPERTS[:10],absolute.tolist())),
                scaled_max=dict(zip(EXPERTS[:10],scaled.tolist())),
                passed=bool(max(location,spread,max(scaled))<1e-9),reran_network=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt'):
        cli.add_argument(name,type=Path)
    x=cli.parse_args()
    print(json.dumps(validate(x.inputs,x.private,x.receipt),indent=2,sort_keys=True,allow_nan=False))
