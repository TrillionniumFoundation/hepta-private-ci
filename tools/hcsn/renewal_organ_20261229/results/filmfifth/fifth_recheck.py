"""Independent fifth-panel position and numerical identity review.
Loads no question, relationship, annotation or candidate. No sampling.
"""
from pathlib import Path
from math import comb
from collections import Counter
from hashlib import sha256
import sys,os,json,io,zipfile,zlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import fifth_frame
from fifth_frame import pin,need,sha
from fifth_draw import encode
PROTOCOL='4e393fcb79e39bb46931469dd51ccdf97c59616da6c10c980e0d58201c5e306b'
def rank(sorted_indices,n):
    # Lex rank via reversed colexicographic binomial expansion.
    k=len(sorted_indices)
    need(sorted_indices==sorted(set(sorted_indices)))
    return comb(n,k)-1-sum(comb(n-i-1,k-j)for j,i in enumerate(sorted_indices))
def review(meta,previous,third,fourth,owner,public):
    cfg=json.loads(pin(HERE/'fifth_protocol.json',PROTOCOL))
    for name,digest in cfg['scripts'].items():pin(HERE/name,digest)
    position=json.loads((owner/'physical_rank.json').read_bytes())
    projection=json.loads((owner/'projection.json').read_bytes())
    need(projection['protocol']==PROTOCOL and projection['count']==1536)
    banks,_=fifth_frame.banks(meta,previous,third,fourth)
    bounds=fifth_frame.bounds(banks)
    need(position['commitment']==sha(encode([['MetaQA-fifth-schedule-v1',PROTOCOL,fifth_frame.CATS],bounds])))
    numbers=position['tape']
    need(len(numbers)==len(bounds)and all(0<=u<v for u,v in zip(numbers,bounds,strict=True)))
    unshuffled=list(range(1536))
    for i,at in enumerate(reversed(numbers[6:]),1):
        unshuffled[i],unshuffled[at]=unshuffled[at],unshuffled[i]
    order=[None]*1536
    required=[]
    for h in (1,2,3):
        offset=numbers[2*(h-1)]
        r=numbers[2*(h-1)+1]
        bank=banks[h]
        n=len(bank)//16
        # Independently unrank via descending colex positions and a binary search.
        complement=comb(n,32)-1-r
        picked=[];ceiling=n
        for j in range(32,0,-1):
            lo=j-1;hi=ceiling
            while hi-lo>1:
                mid=(lo+hi)//2
                if comb(mid,j)<=complement:lo=mid
                else:hi=mid
            picked.append(n-1-lo)
            complement-=comb(lo,j);ceiling=lo
        need(complement==0 and rank(picked,n)==r)
        for m in picked:
            for k in range(m*16,m*16+16):
                ix=(k+offset)%len(bank)
                j,start,end,entry=bank[ix]
                slot=unshuffled[len(required)]
                order[slot]=(h,j)
                required.append((slot,entry[2],entry[3]))
    need(len(set(order))==1536 and sha(encode(order))==projection['order'])
    need(Counter(h for h,_ in order)==Counter({1:512,2:512,3:512}))
    raw=pin(public/'test.npz',projection['test'])
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        need(z.namelist()==['row_%06d.npy'%i for i in range(1536)])
        for index,n,crc in required:
            b=z.read(f'row_{index:06d}.npy');need(len(b)==n and zlib.crc32(b)==crc)
    return dict(code=sha(Path(__file__).read_bytes()),protocol=PROTOCOL,
       test=projection['test'],order=projection['order'],reconstructed_order=True,
       verified_source_lengths_and_crc=1536,per_hop=512,excluded_prior_indices=1824)
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==7)
    print(json.dumps(review(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
