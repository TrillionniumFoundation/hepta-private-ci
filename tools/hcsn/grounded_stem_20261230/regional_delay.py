"""Carry a city ordinal and a real typed triple through the 24-block register."""
from pathlib import Path
import sys,json,itertools,hashlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
import depth_register_dense as dense
from depth_delay import regions,pack,need
from collections import Counter

def digest(b):
    return hashlib.sha256(b).hexdigest()

def body(rows):
    return digest(''.join(','.join(v)+'\n' for v in rows).encode('ascii'))

def encode(rows,countries):
    codes=[]
    for k,(_,country,region,money) in enumerate(rows):
        v=((k*32+countries.index(country))*8+regions.index(region))
        for c in money:
            v=v*32+ord(c)-65
        codes.append(v)
    return 2*((np.array(codes,np.int64)[:,None]>>np.arange(28))&1)-1

def receive(words,names,countries,pin):
    if words.shape!=(26,28) or not np.all(abs(words)==1):
        return None
    raw=(words>0).astype(np.int64)@(1<<np.arange(28))
    rows=[]
    for j,v in enumerate(raw.tolist()):
        idx,ctr,reg=v>>23,(v>>18)&31,(v>>15)&7
        money=[(v>>k)&31 for k in (10,5,0)]
        if idx!=j or ctr>=len(countries) or reg>=6 or max(money)>=26:
            return None
        rows.append([names[idx],countries[ctr],regions[reg],''.join(chr(65+x) for x in money)])
    if body(rows)!=pin:
        return None
    return rows

def run(root,doc):
    ref=json.loads(Path(__file__).with_name('meta_routes.json').read_bytes())
    rows=doc['rows']
    need(doc==dict(queries=26,rejected=[],rows=rows,source=ref['full']),'protocol')
    need(len(rows)==26 and body(rows)==ref['new_digest'],'commitment')
    names=[r[0] for r in rows]
    countries=sorted(set(r[1] for r in rows))
    need(len(countries)==24 and len(set(names))==26,'bindings')
    word=encode(rows,countries)
    old=pack(rows)
    p,w=dense.model(root,gain=340)
    pin=dense.l.m.act.digest(w,p)
    inputs=np.concatenate([np.stack((old,word)),np.ones((2,12,28),int)],axis=1)
    result,stats=dense.run(p,w,inputs)
    need(all(v['wrong']==0 for v in stats),'delay')
    plain,tag=result[:,12:]
    def read(v):
        return receive(v,names,countries,ref['new_digest'])
    recovered=read(tag)
    need(recovered==rows and np.array_equal(plain,old),'failed')
    count=Counter()
    for i,j in itertools.combinations(range(26),2):
        z=plain.copy()
        z[[i,j]]=z[[j,i]]
        count['plain_undetected']+=int(np.array_equal(z,plain))
        z=tag.copy()
        z[[i,j]]=z[[j,i]]
        need(read(z) is None,'pair')
        count['pairs']+=1
    for i,j in itertools.permutations(range(26),2):
        z=tag.copy()
        z[i]=z[j]
        need(read(z) is None,'dup')
        count['copies']+=1
    for i in range(26):
        need(read(np.delete(tag,i,axis=0)) is None,'short')
        count['missing']+=1
        for j in range(28):
            z=tag.copy()
            z[i,j]*=-1
            need(read(z) is None,'bit')
            count['bits']+=1
    for offset in range(12):
        need(read(result[1,offset:offset+26]) is None,'clock')
        count['early']+=1
    need(count['plain_undetected']==3 and count['bits']==728,'counterexample')
    need(dense.l.m.act.digest(w,p)==pin,'read only')
    tallies=Counter(r[2] for r in recovered)
    request=[[k,100,100+10*tallies[k]] for k in regions]
    return dict(source=doc['source'],body=body(recovered),register=pin,lag=12,
        countries=countries,wire=digest((tag>0).astype('u1').tobytes()),gain=340,
        controls=count,request=request,valid=int(tag.size),unique=[len(set(map(tuple,v))) for v in (plain,tag)],
        margin=stats[-1]['min_available'],rows=len(recovered),effects=0)

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),json.load(sys.stdin)),sort_keys=True))
