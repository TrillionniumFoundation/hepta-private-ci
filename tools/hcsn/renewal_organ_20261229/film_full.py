"""Full CPU inference on the actual distinct timing masks of the mixed transfer corpus."""
from pathlib import Path
import json,sys,time,base64,zlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_synapse_load as loader
from mq_synapse_model import torch,check,np,digest,fingerprint,syn,Stem,score

@torch.inference_mode()
def run(src,official,size,patch,archive,weights,identity):
    t0=time.monotonic()
    payload=json.loads(archive.read_bytes())
    data=zlib.decompress(base64.b64decode(payload['data'],validate=True))
    token=digest(data)
    check(token==payload['sha256']=='722bb426736a12e80c61ec4a506de0dafb950c6a41a1fdd9b1abe75a4ecde7f1','masks')
    m=np.frombuffer(data,dtype='u1').reshape(-1,4).astype('i8')
    check(len(m)==len(set(map(tuple,m)))==19386,'coverage')
    info=json.loads(identity.read_bytes())
    model=Stem(src,official/size,size,patch)
    model.switch(True)
    base=fingerprint(model.model,model.manifest)
    check(info['size']==size and info['old']==base,'parent')
    retire=loader.apply(model,weights)
    current=fingerprint(model.model,model.manifest)
    check(info['role']==current,'active')
    z=torch.from_numpy(syn.seq(m))
    expected=syn.ideal(m)
    tic=time.monotonic()
    y=score(model,z)
    elapsed=time.monotonic()-tic
    reverted=np.rint(y).astype('<i8')
    errors=int(np.count_nonzero(reverted!=expected))
    delta=np.abs(y-expected)
    retire()
    check(fingerprint(model.model,model.manifest)==base,'rollback')
    model.switch(False)
    return dict(source=digest(Path(__file__).read_bytes()),input=token,size=size,
        parent=base,role=current,weights=digest(weights.read_bytes()),torch=str(torch.__version__),
        n=len(y),gpu=False,distinct_scores=len(set(map(int,reverted))),threads=torch.get_num_threads(),
        integer_sha=digest(reverted.tobytes()),prediction_sha=digest(y.tobytes()),
        restored=True,max_abs=float(np.max(delta)),errors=errors,
        forward_seconds=elapsed,seconds=time.monotonic()-t0)
if __name__=='__main__':
    src,official,size,patch,archive,weights,identity=sys.argv[1:]
    print(json.dumps(run(Path(src),Path(official),size,Path(patch),Path(archive),Path(weights),Path(identity)),sort_keys=True,indent=1))
