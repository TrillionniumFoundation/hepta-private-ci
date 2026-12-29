"""Compute a local witness with python3 -ISBO wire470.py PG11. Never prints text."""
from hashlib import sha256
from pathlib import Path
from struct import pack
import json
import sys

BOOK='01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e'
CHAPTERS='039a974836abd2f6387d2208bde6730da3bd369993665e9d21c6262bbe91f6af'
CUTS=(1532,13533,25079,34955,49598,62483,77237,91102,105601,119329,131752,142922,155392)
SEEDS=(2963,2965,2967)
DIMS=tuple(b-a for a,b in zip(CUTS,CUTS[1:]))[:8]
BOUND=sum(d-256 for d in DIMS)

def check(ok,why):
    if not ok:
        raise ValueError(why)

def draws(seed,bound=BOUND):
    """Fixed one-word SeedSequence, PCG64, then uint32 bounded draws."""
    u=(1<<32)-1
    counter=0x43b0d7e5
    def smear(n):
        n&=u
        return n^(n>>16)
    def mix(n):
        nonlocal counter
        n^=counter
        counter=counter*0x931e8875 & u
        return smear(n*counter)
    a=[mix(i)for i in (seed+100000,0,0,0)]
    for i in range(4):
        for j in range(4):
            if i!=j:
                a[j]=smear(a[j]*0xca01f9dd-mix(a[i])*0x4973f715)
    words=[]
    counter=0x8b51f9dd
    for v in a+a:
        v^=counter
        counter=counter*0x58f38ded & u
        words.append(smear(v*counter))
    h,l,p,q=(x+(y<<32)for x,y in zip(words[::2],words[1::2]))
    mul=47026247687942121848144207491837523525
    inc=2*((p<<64)+q)+1
    state=(((h<<64)+l+inc)*mul+inc)%(1<<128)
    while True:
        state=(mul*state+inc)%(1<<128)
        n=(state>>64)^(state%(1<<64))
        r=state>>122
        w=(n>>r)+(n%(1<<r)<<(64-r))
        for half in (w&u,w>>32):
            y=half*bound
            if y&u >= (1<<32)%bound:
                yield y>>32

def split(p):
    for j,n in enumerate(DIMS):
        if p<n-256:
            return j,p
        p-=n-256
    raise ValueError('origin')

def paired(chapters,positions):
    """Hash each actual int64 input plane followed by its target plane."""
    common,raw_c=sha256(),sha256()
    for i in range(0,len(positions),8):
        xy=[]
        for shift in (0,1):
            block=b''.join(chapters[j][off+shift:off+shift+256]for j,off in positions[i:i+8])
            check(len(block)==2048,'one plane')
            chunk=pack('<2048q',*block)
            common.update(chunk)
            xy.append(chunk)
        for j in range(4):
            for plane in xy:
                raw_c.update(plane[4096*j:4096*(j+1)])
    return dict(canonical_xy=common.hexdigest(),raw_c=raw_c.hexdigest())

def witness(seed,chapters=None):
    src=draws(seed)
    starts=sha256()
    loc=sha256(b'PG11-position-v1\0'+bytes.fromhex(BOOK))
    points=[]
    prefixes=[]
    for step in range(1,101):
        for lane in range(8):
            p=next(src)
            ch,off=split(p)
            points.append((ch,off))
            starts.update(pack('>I',p))
            loc.update(pack('>IBBII',step,lane,ch+1,off,256))
        if step%25==0:
            prefixes.append(starts.hexdigest())
    row=dict(seed=seed,starts=starts.hexdigest(),starts_prefixes=prefixes,locations=loc.hexdigest())
    if chapters is not None:
        row.update(paired(chapters,points))
    return row

def read_book(path):
    raw=path.read_bytes()
    check(len(raw)==174311 and sha256(raw).hexdigest()==BOOK,'book')
    ch=[raw[a:b]for a,b in zip(CUTS,CUTS[1:])]
    check(sha256(b''.join(sha256(x).digest()for x in ch)).hexdigest()==CHAPTERS,'chapters')
    return ch

if __name__=='__main__':
    check(len(sys.argv)==2,'PG11 path required')
    data=read_book(Path(sys.argv[1]))
    report=dict(schema='P470-v1',program=sha256(Path(__file__).read_bytes()).hexdigest(),
                book=BOOK,chapters=CHAPTERS,rows=[witness(s,data)for s in SEEDS])
    print(json.dumps(report,sort_keys=True,separators=(',',':')))
