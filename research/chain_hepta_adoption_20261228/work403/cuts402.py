"""Synthetic integer deadline reference for heterogeneous shard retrieval."""
import base64,hashlib,json,zlib
def compact(x):
    return json.dumps(x,separators=(',',':'),sort_keys=True).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def sample(n,k,style):
    size=[65536,262144,1048576][(n+k)%3]
    links=[(2800000+(i*1234567+style*88888+n*10047)%7900000,
            8000000+((i*13+style*7+n)%31)*1000000) for i in range(n)]
    rows=[]
    for j in range(k):
        word=int(sha(compact([n,k,style,j]))[:12],16)
        all_roles=(1<<n)-1
        mask=all_roles if style<2 else word & all_roles
        if style in (2,3):
            mask |= 1<<(j%n) | 1<<((j+1)%n)
        need=2 if style in (0,2,4) else (word>>16)%3
        if style==5:need=0
        rows.append([mask,need])
    return [size,78,links,rows]
def solve(d):
    size,control,links,rows=d
    n=len(links)
    full=(1<<n)-1
    count=len(rows)
    required=[sum(max(0,r-(a&(full^u)).bit_count()) for a,r in rows) for u in range(1<<n)]
    if required[0]:return [None,0,required[0]]
    if not required[-1]:return [0,0,0]
    def certificate(t):
        caps=[max(0,min(count,((t-delay)*rate//1000000000-control)//size)) for rate,delay in links]
        sums=[0]
        for x in caps:sums+= [v+x for v in sums]
        for u,r in enumerate(required):
            if r>sums[u]:return [u,r-sums[u]]
    lo=-1
    hi=max(lat+((count*size+control)*1000000000+speed-1)//speed for speed,lat in links)
    while hi>lo+1:
        mid=(lo+hi)//2
        if certificate(mid):lo=mid
        else:hi=mid
    return [hi]+certificate(lo)
def sweep():
    cases=[sample(n,k,s) for n in range(3,9) for k in (1,6,64,257,1024) for s in range(6)]
    rows=[solve(d) for d in cases]
    return dict(inputs=sha(compact(cases)),answers=rows,source='integer subset demand inequality')
if __name__=='__main__':
    with open('cuts402.b64','xb') as f:
        f.write(base64.b64encode(zlib.compress(compact(sweep()),9)))
