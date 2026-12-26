"""Read-only, standard-library audit of already materialized adapters.
Returns only aggregate, coordinate-free drift and one sealed positional index per block.
"""
from array import array
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
import json
import math
import struct
import sys


def effective(data):
    if len(data)!=9988 or int.from_bytes(data[:8],'little')!=464:
        raise ValueError('wrong layout')
    j=json.loads(data[8:472])
    blocks=[]
    for name,n,k,r in (('scorer.1',768,4,2),('scorer.3',768,1,1),('act_head.2',64,2,1)):
        def part(s,shape):
            t=j['model.'+name+'.'+s]
            start,stop=t['data_offsets']
            if t['shape']!=shape or t['dtype']!='F32':
                raise ValueError('bad tensor')
            return struct.unpack('<%df'%math.prod(shape),data[472+start:472+stop])
        a=part('A',[r,n])
        b=part('B',[k,r])
        if not all(map(math.isfinite,a+b)):
            raise ValueError('non-finite input')
        u=array('d')
        for i in range(k):
            u.extend(sum(b[i*r+h]*a[h*n+t] for h in range(r)) for t in range(n))
        blocks.append(u)
    return blocks


def geometry(rows):
    # For each index, squared distance to the mean of the entire group.
    # Ranking also minimizes the sum of all squared distances to peers.
    n=len(rows)
    mean=[math.fsum(v)/n for v in zip(*rows)]
    def sq(x,y):
        return math.fsum((a-b)*(a-b) for a,b in zip(x,y))
    dist=[sq(x,mean) for x in rows]
    medoid=min(range(n),key=dist.__getitem__)
    far=max(range(n),key=dist.__getitem__)
    consecutive=[sq(a,b) for a,b in zip(rows,rows[1:])]
    avg_pair=2*math.fsum(dist)/(n-1)
    return dict(medoid=medoid,farthest=far,last_rank=1+sum(x<dist[-1] for x in dist),
        last_to_center=math.sqrt(dist[-1]),median_to_center=math.sqrt(sorted(dist)[n//2]),
        min_to_center=math.sqrt(dist[medoid]),max_to_center=math.sqrt(dist[far]),
        adjacent_mean_sq_over_permutation=(math.fsum(consecutive)/(n-1))/avg_pair if avg_pair else None,
        mean_pair_squared=avg_pair,unchanged_steps=consecutive.count(0.))


def main(path):
    files=sorted(path.glob('*/artifact/adapter.safetensors'),key=lambda x:x.stat().st_mtime_ns)
    if len(files)<3: raise ValueError('not enough peers')
    rows=[]
    blob=sha256()
    common=set()
    for f in files:
        meta=json.loads(f.with_name('candidate.json').read_bytes())
        v=f.read_bytes()
        if sha256(v).hexdigest()!=meta['adapter_sha256']: raise ValueError('mismatch')
        common.add((meta['parent_id'],meta['base_id']))
        rows.append(effective(v))
        blob.update(v)
    if len(common)!=1: raise ValueError('multiple parents or bases')
    report={'n':len(rows),'family':blob.hexdigest(),'source':sha256(v).hexdigest()}
    for name,block in zip(('first','last','act'),zip(*rows)):
        report[name]=geometry(block)
    report['price']=geometry([a+b for a,b,c in rows])
    # Donor swaps in private memory. Preserve the locked ACT and all earlier layers.
    donor=files[report['last']['medoid']].read_bytes()
    preview=bytearray(v)
    saved=bytes(preview[-3076:])
    try:
        preview[-3076:]=donor[-3076:]
        actual=effective(preview)
        if actual[0]!=rows[-1][0] or actual[2]!=rows[-1][2] or actual[1]!=effective(donor)[1]:
            raise ValueError('transfer failed')
        report['transfer_changed']=sum(x!=y for x,y in zip(struct.unpack('<769I',saved),struct.unpack('<769I',preview[-3076:])))
    finally:
        preview[-3076:]=saved
        if bytes(preview)!=v or files[-1].read_bytes()!=v: raise RuntimeError('inverse mismatch')
    report['inverse']=True
    report['utc']=datetime.now(timezone.utc).isoformat()
    return report


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,allow_nan=False))
