"""Factor the exhaustive gain field without changing any published tick."""
import argparse
from pathlib import Path
import numpy as np
from clock import WIDTH,B,H,HALF,TOTAL,encode,decode,start,pack
from enumerate_clock import sha,save
from bindings import Q,Kernel,guard

def exact_ticks(states,kernel):
    # Sixteenth-tick floor of the unclipped dot with exact binary64 coefficients.
    rationals=[float(w).as_integer_ratio() for w in kernel.W]
    common=max(q for p,q in rationals)
    nums=[p*(common//q) for p,q in rationals]
    guard(sum(nums)<2*common)
    return np.asarray([sum(int(a)*w for a,w in zip(row,nums,strict=True))//(8*common)
            for row in states],dtype='<u4')

def generate(source,root):
    bank=decode((source/'GAINS.z.base64').read_bytes(),(source/'TABLE.sha256').read_text('ascii').strip())
    k=Kernel()
    levels=bank.levels()
    T=k.T.astype('i8')
    pref=[]
    suffix=[]
    states=np.zeros((1,27),dtype='i8')
    for age in range(HALF+1):
        if age:
            x=np.tile(np.arange(3),len(states))[:,None]*(Q//2)
            states=(np.repeat(states,3,axis=0)*(Q-T)+T*x)//Q
        suffix.append(exact_ticks(states,k))
        y=states.copy()
        for _ in range(HALF):y=y*(Q-T)//Q
        pref.append(exact_ticks(y,k))
    p=np.concatenate(pref)
    s=np.concatenate(suffix)
    masks=[]
    correction_count=[]
    for age,y in enumerate(levels):
        i=np.arange(len(y),dtype='u4')
        a=p[start(max(age-HALF,0))+i//B]
        b=s[start(min(age,HALF))+i%B]
        lower=np.minimum(((a+b+7)>>4),65536)
        delta=y.astype('i8')-lower
        guard(delta.min()>=0 and delta.max()<=1)
        masks.append(delta.astype('u1'))
        correction_count.append(int(delta.sum()))
    mask=np.packbits(np.concatenate(masks),bitorder='little')
    payload=p.tobytes()+s.tobytes()+mask.tobytes()
    encoded=encode(payload)
    small=decode(encoded,sha(payload),True)
    guard(pack(small.levels())==bank.raw)
    (root/'SPLIT.z.base64').write_bytes(encoded)
    (root/'SPLIT.sha256').write_text(sha(payload)+'\n')
    save(root/'FACTOR.json',dict(total_checked=TOTAL,half=HALF,bank_entries=2*WIDTH,
         prefix_bytes=p.nbytes,suffix_bytes=s.nbytes,mask_bytes=mask.nbytes,shared_bytes=len(payload),
         nonzero_corrections=sum(correction_count),by_age=correction_count,
         raw_sha256=sha(payload),exact_reconstruction_sha256=sha(bank.raw)))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('source',type=Path)
    ap.add_argument('out',type=Path)
    args=ap.parse_args()
    generate(args.source,args.out)
