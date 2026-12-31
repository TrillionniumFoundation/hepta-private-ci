"""Replay saved bit identities and, optionally, rerun the historical STY1 full network."""
from pathlib import Path
import hashlib,json,sys
D=Path(__file__).resolve().parent
E=D.parent
sys.path.insert(0,str(E/'joint_story'))
import radix as u
import numpy as np
from arithmetic import dense
from model import K

def check(v):
    if not v:raise ValueError('legacy validation')
def sha(b):return hashlib.sha256(b).hexdigest()
def ids(tag,story=False):
    rows=np.arange(64*20)
    group=rows//20
    sample=128*rows+(53*group+31*(rows%20)+97)%128
    add=(group!=34)
    if not story:add&=(group!=37)&(rows%2==int(tag==37))
    return np.r_[tag*2560+np.arange(2560),sample[add]].astype('<i8')
def story_forward():
    (obj,hashes),out,raw,info=u.child()
    blocks=obj[1]
    q=ids(34,True)
    y=dense(obj,None,q)
    seen=(y[:2560]>0).astype('u1')
    ok=q<38*2560
    err=int(((y[ok]>0)!=blocks.reshape(-1,28)[q[ok]]).sum())
    lo,hi=float(abs(y[ok]).min()),float(abs(y[~ok]).max())
    check(err==0 and lo>.9 and hi<.01 and K.sha(seen)=='b838132491b5ba60361cb81b444497a60bc9e56626b490ff1aa9e8aca8b0a2dc')
    return dict(matrix=K.sha(out),target=obj[0]['target'],ids=K.sha(q),read=K.sha(seen),scores=K.sha(y),
                valid=int(ok.sum()),invalid=int((~ok).sum()),errors=err,minimum=lo,peak=hi)
def verify(story,epc):
    content=(E/'joint_emit/RESULTS.json').read_bytes().replace(b'"projection"',b'"sequential"')
    check(len(content)==6426 and sha(content)=='7ac385e683b12abf9668f166e5f0c48bc2083a8720db404e54eff3328a1bdb1c')
    (_,hashes),out,raw,info=u.child()
    result=[]
    for tag,path,ref in [
        (34,story/'dense.u8','b838132491b5ba60361cb81b444497a60bc9e56626b490ff1aa9e8aca8b0a2dc'),
        (34,epc/'34.dense','f5b476019f3254f47e0ab951c0fb54ce4c5a3d378b6f50625ff529301cd38b4f'),
        (37,epc/'37.dense','9bd5259387c3d5203ec834ed5bcaa7963c305371f3ef4f6be5b1cdcfff387591')]:
        data=path.read_bytes()
        q=ids(tag,path.parent==story)
        check(len(data)==71680 and sha(data)==ref)
        valid=int((q<38*2560).sum())
        result.append(dict(tag=tag,page=ref,inputs=K.sha(q),valid=valid,invalid=len(q)-valid,
          matrix=K.sha(out) if path.parent==story else sha((epc/('34.f32' if tag==34 else '6.f32')).read_bytes())))
    return dict(recovered=result,legacy_sequential_receipt=sha(content))
if __name__=='__main__':
    if len(sys.argv)==1:r=story_forward()
    else:r=verify(*map(Path,sys.argv[1:]))
    print(json.dumps(r,sort_keys=True,indent=1))
