"""Development is restricted to the old, default voice and two + item.
Select only on this known development grid. Future fixtures require a sealed choice."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from av_patch_common import native,organ,ref,observers,hear,code,opaque,digest
import json,time
def run(root,elf):
    start=time.perf_counter()
    engine,g,lib=native(root,elf)
    old=organ.isolated('old')
    bank=[old.pcm(engine,i,0) for i in range(20)]
    out={}
    for name in organ.RULES:
        candidate=organ.isolated(name)
        x=candidate.pcm(engine,2,0)
        words=(bank[:2]+[x]+bank[3:])
        pred=[]
        for k in range(10):
            blob,signal=ref.wav_readback(organ.stream(x,words[10+k],3600))
            pred.append(hear(signal))
        isolated=hear(x,'all')
        out[name]=dict(pair_exact=sum(p==(2,i)for i,p in enumerate(pred)),
            digit_exact=sum(p[0]==2 for p in pred),two_as_zero=sum(p[0]==0 for p in pred),
            item_exact=sum(p[1]==i for i,p in enumerate(pred)),isolated=opaque.WORDS[isolated]if isolated!=20 else '?',
            frozen=observers(g,lib,root,words[:10]),duration_ms=len(x)/16,pcm_sha256=digest(x))
        if digest(bank[2])!=digest(old.pcm(engine,2,0)):raise ValueError('parent changed')
    ranked=sorted(out,key=lambda k:(out[k]['pair_exact'],out[k]['item_exact'],out[k]['digit_exact'],out[k]['isolated']=='two'),reverse=True)
    pick=ranked[0]if out[ranked[0]]['pair_exact']>out['old']['pair_exact'] else 'old'
    return dict(old_voice_only=True,pick=pick,records=out,code=code(),seconds=time.perf_counter()-start)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
