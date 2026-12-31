"""Verify the seven-reader split-region edition using the full sequence of 38 blocks."""
from pathlib import Path
import sys,json
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from remap import frozen,pattern,signal,decode,project,require,K,freeze
def check(out=None):
    obj,_=frozen.load('linked')
    b=obj[1]
    previous=b[34].copy()
    loc,payload,_,_=pattern('both',signal())
    b[34].ravel()[loc]=payload
    require(K.sha(b)=='ee6d9cd30b60d26449790a22c0b79b4c96afc97a4ba8b35852438d9f291b4944','target')
    w,v=project(obj,None,34)
    require(K.sha(w)=='5bcd4001b4911eede2428be3aa70d913eaa529b4d1c369419cd7f061fc9eb9cc','M')
    grid=np.arange(64*20)
    t=grid//20
    extra=128*grid+(t*37+73*(grid%20)+63)%128
    ids=np.r_[34*2560+np.arange(2560),extra[t!=34]]
    require(len(np.unique(ids))==3820,'count')
    z=frozen.dense(obj,None,ids)
    valid=ids<38*2560
    low=float(abs(z[valid]).min());peak=float(abs(z[~valid]).max())
    mistakes=int(((z[valid]>0)!=b.reshape(-1,28)[ids[valid]]).sum())
    require(low>.9 and peak<.01 and mistakes==0,'execution')
    field=(z[:2560]>0).astype('u1')
    direct=decode(previous,field,'both',loc)
    require(K.sha(field)=='b98aff20ab898c65a422640bd03bd3e55d4149a65f21caaab703017ae65cc042' and K.sha(direct)=='d05f15bd0f93b0ea19a321ecb17556e65ba4070beb86c8e19f1267a1ad5369bd','read')
    if out is not None:
        out.mkdir(parents=True,exist_ok=True)
        freeze(out/'dense_channel.u8',field.tobytes())
        freeze(out/'dense_view.u8',direct.tobytes())
    return dict(low=low,peak=peak,errors=mistakes,target=K.sha(b),matrix=K.sha(w),
                physical=K.sha(field),canonical=K.sha(direct),comparison=float(abs(v-z[:2560]).max()),
                valid=int(valid.sum()),invalid=int((~valid).sum()),scores=K.sha(z),requests=K.sha(ids.astype('<i8')))
if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1]) if len(sys.argv)>1 else None),indent=1,sort_keys=True))
