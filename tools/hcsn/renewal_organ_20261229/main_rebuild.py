"""Independently rebuild exactly the official current compiler's parameters on CPU."""
import os,sys,gc,time,json,shutil
from pathlib import Path
from hashlib import sha256
os.environ['CUDA_VISIBLE_DEVICES']=''
os.environ['OPENBLAS_NUM_THREADS']='1'
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
from version_stage import check
from version_build import catalog
import version_probe as vp
import torch
vp.torch=torch
torch.set_num_threads(4)
VERSION='2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b'
def replay(root,here,research,out,size):
    from tools.hcsn.direct_stem_20261227 import program as p,consumer as c
    from tools.hcsn.foundation_20261227.artifacts import ArtifactError
    check(Path(p.__file__).resolve().is_relative_to(root),'source root')
    check(p.compiler_source_hash()=='5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081','compiler')
    t=time.monotonic()
    old=catalog(research)
    try:c.inspect_direct_stem_manifest(research)
    except ArtifactError:refused=True
    else:refused=False
    target=out/size
    p.build(size,target)
    data=catalog(target)
    fields=('counts','chunks','tensor_count','ordered_payload')
    same={k:data[k]==old[k] for k in fields}
    # No call with a modified source declaration or a redirected manifest.
    info=c.inspect_direct_stem_manifest(target)
    model,ticket=c.load_direct_stem(target)
    state=json.loads((target/'manifest.json').read_bytes())
    identity=vp.payload(model,state)
    check(data['ordered_payload']==identity and ticket['cpu_rng_unchanged'],'payload')
    node=vp.probe(model,c,out,size,False)
    pristine=vp.payload(model,state)==identity
    check(pristine,'probe changed weights')
    original=json.loads(here.read_bytes())['profiles']['v2']['profiles'][size]
    equality={k:original['output_sha'][k]==v for k,v in node['output_sha'].items()}
    return dict(seconds=time.monotonic()-t,research_refused=refused,
        research_manifest=old['manifest'],official_manifest=data['manifest'],
        research_compiler=old['compiler'],official_compiler=data['compiler'],matches=same,
        profile=ticket['source_profile_id'],counts=data['counts'],ordered_assignment=identity,
        original_assignment=original['assigned_payload']==identity,parameters_static=pristine,
        chunk_count=len(data['chunks']),tensor_count=data['tensor_count'],probe=node,
        prior_output_match=equality,research_receipt=sha256(here.read_bytes()).hexdigest(),
        passes=bool(all(same.values()) and original['assigned_payload']==identity and
                     all(equality.values()) and refused))

def main(root,out,old):
    sys.path.insert(0,str(root))
    out.mkdir(mode=0o700)
    check(len(old)==3 and shutil.disk_usage(out).free>9200000000,'required inputs or space')
    records={}
    for size,file,archive in zip(('0.1B','0.5B','1B'),('01','05','1'),old):
        z=replay(root,BASE/'results'/('version_probe_'+file+'.json'),archive,out,size)
        records[size]=z
        gc.collect()
    return dict(source=VERSION,torch=torch.__version__,backward=0,gradient_steps=0,
           results=records,passes=all(a['passes'] for a in records.values()))
if __name__=='__main__':
    args=[Path(p).resolve() for p in sys.argv[1:]]
    print(json.dumps(main(args[0],args[1],args[2:]),indent=2,sort_keys=True,allow_nan=False))
