"""Check simplex optimality, low-cost readouts and every reported cell with a separate scalar code path."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from assess import unpack
from bike import METHODS,N,check,np,sha
from independent import FLAGS


def certify(inputs,private,receipt,report):
    meta,z,raw,_,_=unpack(inputs,private,receipt)
    doc=json.loads(report.read_bytes())
    check(doc['issue']==sha(receipt.read_bytes()),'score link')
    payload=np.concatenate([z,raw[...,None]],axis=-1).astype('<f8')
    source=Path(__file__).with_suffix('.cpp')
    with TemporaryDirectory() as d:
        output=Path(d)/'certificate'
        subprocess.run(['g++',*FLAGS,str(source),'-o',str(output)],check=True)
        result=subprocess.run([str(output)],input=payload.tobytes(),stdout=subprocess.PIPE,check=True,timeout=60)
    values=np.frombuffer(result.stdout,dtype='<f8')
    errors=values[:7]
    cells=values[7:].reshape(3,7,26)
    stated=np.stack([doc['scores'][m]['cell'] for m in METHODS],axis=-1)
    gap=float(np.max(abs(cells-stated)))
    labels=['mass','kkt','analytical','native','instant','smooth','hidden']
    return dict(receipt=doc['issue'],report=sha(report.read_bytes()),cpp=sha(source.read_bytes()),
                flags=FLAGS,peak=dict(zip(labels,errors.tolist())),cell_max=gap,
                scores=cells.size,kkt_rows=N*21,kkt_coordinates=N*21*12,
                passed=bool(np.isfinite(values).all() and np.max(errors)<1e-10 and gap<1e-12),
                reran_backbone=False,recomputed_hia=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt','report'):
        cli.add_argument(name,type=Path)
    x=cli.parse_args()
    print(json.dumps(certify(x.inputs,x.private,x.receipt,x.report),indent=2,sort_keys=True,allow_nan=False))
