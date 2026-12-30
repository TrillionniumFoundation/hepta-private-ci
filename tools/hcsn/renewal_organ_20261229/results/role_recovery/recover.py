"""Replay formula weights in a fresh output directory from a pinned source checkout.
Run with python -I -B. Requires NumPy. No downloaded code, training data or GPU.
"""
import argparse,hashlib,json,os,shutil,sys
from pathlib import Path
BASE=Path(__file__).resolve().parent
SNAPSHOT='f6b3ec880ee28d03f1cff548384720665043e366'
CLOCK='66050d0bc42bd019cb1f23266daa206cce4e6750feee5b3f98044f727c57d8bc'
ORIGINAL='78665453829defb9a959235524dd8cccd77cbfe1d54ab11475225af31833af72'
CANDIDATE='8e407eb2259710a3c5ce102b1e8af8a17a70ed15f299a29052e8a6d788c83dde'
def require(ok,reason):
    if not ok:raise ValueError(reason)

def main(source,out,flat=False):
    require(not sys.flags.optimize,'run without -O')
    index=json.loads((BASE/'git_blobs.json').read_text())
    require(len(index)==44,'inventory')
    out.mkdir(parents=True,exist_ok=False)
    for key,oid in index.items():
        require('..' not in key and not key.startswith('/'),'path')
        if not flat and key.startswith('direct/'):
            path=source.parent/'direct_stem_20261227'/key[7:]
        else:
            path=source/key
        body=path.read_bytes()
        require(hashlib.sha1(b'blob %d\0'%len(body)+body).hexdigest()==oid,'source mismatch '+key)
        dst=out/'src'/key
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(body)
    for k in ('git_blobs.json','rebuild.py','clock_core.py','rounding.py','pack_role.py','compare_role.py'):
        shutil.copyfile(BASE/k,out/k)
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
                'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
        os.environ[key]='1'
    os.environ['CUDA_VISIBLE_DEVICES']=''
    os.environ['TMPDIR']=str(out)
    os.chdir(out)
    sys.path.insert(0,str(out))
    import rebuild as r
    r.parent()
    r.intent()
    import rounding as rnd
    data=rnd.experiment('round_384',384)
    require(data['proof']['split_time_sha256']==CLOCK,'different split time array')
    require(data['proof']['original_time_sha256']=='d8f68a60cdc7fdaab1d9c90ab322fae10614eb1ab102ae5c38196b70fa1d6e5d',
            'different original time array')
    import pack_role
    import compare_role
    pack_role.assemble('role_time_exact','round_384')
    compare_role.compare('role_time_exact')
    check=json.loads((out/'role_time_exact_compare.json').read_text())
    archive=out/'role_time_exact.zip'
    actual=r.sha(archive)
    print(json.dumps(dict(frozen_snapshot=SNAPSHOT,source_files=len(index),kit_sha256=actual,
        matches_original=actual==ORIGINAL,matches_candidate=actual==CANDIDATE,
        example_equal=check['all_equal']),sort_keys=True,indent=1))
    require(check['all_equal'],'published synthetic example differs')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path,help='renewal_organ_20261229 at the required snapshot')
    p.add_argument('output',type=Path,help='new directory')
    p.add_argument('--flat',action='store_true',help='offline input tree keyed directly by git_blobs.json')
    a=p.parse_args()
    main(a.source.resolve(),a.output.resolve(),a.flat)
