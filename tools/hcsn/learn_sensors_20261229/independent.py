"""Scalar cross-check of the twelve non-physical controls. Never parse a held suffix."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from sensors import HERE, METHODS, catalog, check, np, prefixes, sha
from judge import SPLITS, frozen, ISSUED

FLAGS=['-std=c++17','-ffp-contract=off','-O2','-Wall','-Wextra','-Werror']


def compare(repo,sources,private):
    records=catalog(repo)
    lock,forecasts=frozen(private)
    cpp=HERE/'independent.cpp'
    maximum=np.zeros(len(METHODS))
    counts=0
    with TemporaryDirectory() as folder:
        exe=Path(folder)/'independent'
        subprocess.run(['g++',*FLAGS,str(cpp),'-o',str(exe)],check=True)
        for name,root in zip(SPLITS,sources,strict=True):
            _,_,inputs=prefixes(records,root,name)
            check(sha(inputs.tobytes())==lock['parts'][name]['prefix'],'prefix')
            for j in range(0,len(inputs),96):
                sample=inputs[j:j+96]
                expect=forecasts[name][j:j+96]
                process=subprocess.run([str(exe)],input=sample.tobytes(),stdout=subprocess.PIPE,
                                       check=True,timeout=60)
                result=np.frombuffer(process.stdout,dtype='<f8').reshape(expect.shape)
                check(np.isfinite(result).all(),'output')
                diff=np.max(abs(result-expect),axis=(0,1,2,4))
                maximum=np.maximum(maximum,diff)
                counts+=result[:,:,:,1:].size
    return dict(issued=ISSUED,flags=FLAGS,cpp=sha(cpp.read_bytes()),matched_bound=1e-9,
                verified=bool(np.max(maximum[1:])<=1e-9),compared_scalars=counts,
                peaks=dict(zip(METHODS[1:],maximum[1:].tolist())),
                physical_recomputed_in_cpp=False,target_read=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('repo','train','test','private'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    print(json.dumps(compare(a.repo,[a.train,a.test],a.private),indent=2,sort_keys=True,allow_nan=False))
