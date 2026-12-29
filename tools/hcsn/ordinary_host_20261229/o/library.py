"""Build the pinned prediction_child program and exercise all candidate rows."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import sys,json,argparse,os
from dual import LIB,ASM,here,driver

def digest(b):return sha256(b).hexdigest()

def run(repo,assets,compiler,out=None):
    if not __debug__:raise ValueError('enable assertions')
    repo=repo.resolve()
    sys.path[:0]=[str(repo),str(compiler.resolve())]
    import numpy as np
    from tools.hcsn.owner_tick_20261228.native import Native
    assert digest((repo/'tools/hcsn/owner_tick_20261228/edit.hepta').read_bytes())==ASM
    source=json.loads((repo/'research/hcsn_owner_tick_20261228/native.json').read_bytes())
    supplied={row['size']:row for row in source['results']}
    def require(a,b):
        if not a:raise ValueError(b)
    with TemporaryDirectory() as root:
        native=Native(root)
        path=Path(root)/'child.so'
        assert native.report==source['build'] and digest(path.read_bytes())==LIB
        # Same Python boundary used inside the numerical worker, against a fresh native build.
        values=dict(np=np,require=require,EDIT_LIB=LIB,Path=Path,sha=digest,dig=lambda a:digest(a.tobytes()))
        exec(compile(here('edit.in'),'checked-native-edits','exec'),values)
        os.environ['HIA_LOCAL_ARTIFACT']=str(path.resolve())
        edit=values['edit_natively']
        data={}
        for size,d in [('0.1B',1024),('0.5B',2048),('1B',2560)]:
            half=np.fromfile(assets/'pred'/f'{size}.s3.f32',dtype='<f4')
            assert len(half)==d+1
            parent=np.array(half[:-1]*np.float32(2),dtype='<f4')
            patches=[]
            for s in range(5):
                row=edit(parent,.5,s)
                expected=(assets/'pred'/f'{size}.s{s}.f32').read_bytes()
                assert row.tobytes()==expected==native.apply(parent,.5,s).tobytes()
                assert np.array_equal(row[:-1].view('<u4'),half[:-1].view('<u4'))
                assert row[-1]==np.float32((4+s)/12)
                assert digest(expected)==supplied[size]['rows'][s]['patch']
                patches.append(digest(expected))
            invalid=[(parent[:4],.5,3),(parent,.25,3),(parent,.5,True),
                (parent,.5,-1),(parent,.5,5),(parent.astype('<f8'),.5,3),
                (np.full_like(parent,np.nan),.5,3),(np.full_like(parent,1.e-41),.5,3)]
            for x,b,s in invalid:
                try:edit(x,b,s)
                except ValueError:continue
                raise ValueError('invalid argument accepted')
            data[size]=dict(patches=patches,rejected=len(invalid))
        if out:
            with out.open('xb') as f:f.write(path.read_bytes())
        return dict(source=ASM,artifact=LIB,sizes=data,profile=native.report['profile'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','assets','compiler'):p.add_argument(k,type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.repo,a.assets,a.compiler,a.out),sort_keys=True,indent=2))
