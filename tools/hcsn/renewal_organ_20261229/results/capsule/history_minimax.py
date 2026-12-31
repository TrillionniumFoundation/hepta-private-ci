"""Aggregate checks on Git objects only. Never unpack into files or import historical code."""
import argparse,base64,csv,hashlib,io,json,lzma,math,re,struct,tarfile,zipfile,zlib
from pathlib import Path,PurePosixPath
from collections import Counter
def check(ok,message="verification"):
    if not ok:raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
def content(root,ref):
    code,oid,n,digest=ref
    b=(root/oid).read_bytes()
    check(len(b)==n and sha(b)==digest and hashlib.sha1(("blob %d\0"%n).encode()+b).hexdigest()==oid,code)
    return b

REFS=[["K22654","81b86745bb640f38031a12991ebe37c8fb1bb037",3969,"76faab102e1a32547068cd13e86060f25353483b8d07be44436fee881a83ce26"],["K10493","3be3df3d1f41628709f6a07e5f41ae1c45a73044",3969,"37f321c2d4aceb9e55094c5b4b4121fb7dca9cc354912526f3103b88f700c14f"],["K9301","3505af125759ceff4a0125cd34f2c55769789e05",3973,"4bf13b9745c8c81138b12ad3ca89c04e32d83b165c3a74360645ad6a4b457b4f"],["K17415","63c325bd12115d259ba7484ed5e0eb86349e31fb",3977,"ce44e50b04a73a61d2dc37a4f0f577a2c31e29dea9dda4e506ecd336d90072e3"],["K8904","32b64f6ab292c4ffe31e679a1f70f860253a0d72",3957,"605f319399e23e355b0b3e735cb6a8fd1f69cdacf40f3fc3030124c5647c2901"],["K41103","ead8ca8681694485a73135e652cc7a2185ef7443",2452,"dadc624bb1610890552a31d3ec72a0923eb39437f4f227bb7650b2405a6b2f8f"],["H39","003f26c732f36130447810725d9e5ec24c0011e8",28557,"1cb6fec94e35d04d0f43a4f95ab21603cdd9ca514813fd518c862115dbd5b9b8"],["H4170","17affd5912caaef6ed1691b3f3c9f2d6b9196d25",9796,"bd890a18a414f61612f144ea8c2fa20dadb0aa8437fd305aa7f53e3209260e49"],["H8560","30dca70979cf2f37fc005fb5bad4b2f985d9d8f9",24124,"4cb1caa2a363645012d8aa6ba16140278b0209b40d37369fd517bae23c40f499"],["H11664","42cc3b22c3734fc16ede58e70128e5e941b76ab3",28645,"f874acfd75ffd0f85d96899b26fca6af5a12b7e97025fb18930e0b2ec9992d1a"],["H12607","4822781cf47120f9238d21434ba909ce94a8aab5",24003,"b12984c41d390eb8ef09431f113b8c2ca5b7b086681e695ede98064f64027b12"],["H13263","4be4698cf632613f062db1cebcb4fbaf64ccf457",24249,"bb7a5fa157681942155e0f094696749d44068959fd60ab19a9baabb7b4ddfea5"],["H16868","60ad634d9618b78d2fc5170a32100e8f59f83a63",28393,"1f765985b95d8bb14560b5767eabe0c6303c310e00e7001c865e6ead05014521"],["H17708","657b63bc4faa389700c76b46b02978171adf838a",29004,"6f9098cea7feb950a964294efbb77518bbca48ebe430ef34bd89b685a5923b04"],["H20663","76a1d003b2e08a0ecd902cb2365ccb615cb0c262",28495,"941b56ca8334f545dce85dedddbfd6c86caacb18d23cea100793ed17105c77b7"],["H21101","7922a9baff2f982343f5240f9a634c58d51359a7",29124,"a02ebf09608c80ac348bf47002a0ab0f53bb5e992ab1f23ceaf170020f90fa12"],["H23000","83bff8be70c6b9fa56a9a9f36dba5593045d12ef",28618,"59276fab20e586bcf9df4e2bef09284314d34aac50d61672bc66899e363f095a"],["H24641","8cc56c5cb2564a4b27691136b840fa704e634ebc",24022,"b25cc22b52a7f8d48932ded041d567b946b15ee4afd763bb193cc1dadb8f952b"],["H26914","9a0914db789afb35dac7bdc419962322f91d11b6",24499,"91b089694aab7b6b9aaa04251d543f6bb0b15cbfd54da1d316a4209557b662f9"],["H27437","9ceceec6f91bdee9c61fbec0cb2ce6244c9e2a6f",29130,"66714d003e699be2109d57ff85b808b19e76668732f03a0a8e7794e2e625d657"],["H31797","b5cdb80e57636dbd8027d1261d5b70687a806f29",24085,"568c53323cb47f53901735c02bf5cb116dba4450f5248482d06aadf4b82ed9af"],["H32470","b9ca76ded2468089c95896ec4a5189bc84e0fc1b",28376,"88e8fcbdd27ff2174a4369b67891a0538ce181cbe10a6a37cd93e295e7d3c92c"],["H34704","c66aa251576842b6595f0dad9a1d95a001bb2eac",9829,"624de400fcd1e75dff44614fc95acba3dafacd8041c22595fa5226e16064ec43"],["H34778","c6d6567ffbb530e1200266a1bbe8788a23fa58be",28726,"1eaea3879f332d1f994cc2a0a05ecc7446187405d862dd1af0f52c3cb3b41067"],["H35956","cda4bb617793d12597ba77c6c413fa45c955d02c",24619,"f283c95d660ec890b4bf957f94c675dda4e8fc147a44b9ba89e8ff742b3c7c4d"],["H39701","e299df9cc41494e45ce55cc3e456550cbd506030",28451,"17c4f04a66e6b790d4500960af630b996775a264b3213092105f324b42116262"],["H40398","e6a67b2d674fe3784da89ecdfe0a43eebae19ce7",23943,"fd7107af42b219fed0113aecfc454b819153a5463aecb65bacd0c8a2b315d53d"],["H41230","eb9a2fa14230087e37eb382b57318d19207f7d22",28559,"12a00593590149143deef87f948cfb85a3e778fa666bf92c0445c750315eea72"],["H41828","eef4e3d94d28325b8ff12f89d1563833787b86b3",28331,"5517b058d93a3e8a51f69f6382e7829f54a6621dc827bd4aa47180054629e77f"],["H42055","f037d1c2efe25b3180f5bc60a04280e3f56ced52",28473,"9788718a9c29732bf484bc38846dd91dbfe1af6a48ad592114972847394cfc84"],["H42275","f176a744b48bddd27fec7b44d27759ff633c1c7d",28547,"435581266fff1b3d755d6abd0f16ae9f509dd32d7b2b5dba66dcc020334ef032"],["H42868","f4f9baf84daf9e75a797d6d959bc942a1defc52e",28413,"4851188491651651bbc853bcce8bc6e81ef58a302ba1994579a68bbdafd89f86"]]
COUNT=6
def canonical(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True,allow_nan=False).encode()
def unique(pairs):
    out={}
    for k,v in pairs:
        check(k not in out,"duplicate")
        out[k]=v
    return out
def parse(s):
    return json.loads(s,object_pairs_hook=unique,parse_constant=lambda v:check(False,"nonfinite"))
def roll(previous,ordered):
    check(ordered==sorted(set(ordered))and len(ordered)==44762)
    def pair(mask):
        old=[x for k,x in enumerate(ordered)if not (mask>>k&1)]
        rem=[x for k,x in enumerate(ordered)if (mask>>k&1)]
        return dict(covered=len(old),remaining=len(rem),covered_ids_sha256=sha(canonical(old)),
                    remaining_ids_sha256=sha(canonical(rem)),remaining_zero_based_ledger_hex=format(mask,"x"))
    bits=int(previous["remaining_zero_based_ledger_hex"],16)
    check(bits.bit_length()<=len(ordered) and previous["covered"]==42232)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))



import numpy as np
def records(d):
    models={}
    source=set()
    sz=0;floating=0
    for key,b in d.items():
        if not key.startswith('H'):continue
        x=parse(b)
        source.add(x['source'])
        j=(x['arm'],x['metric'],x['depth'])
        check(j not in models)
        check(0<=x['right']<=2947 and re.fullmatch('[0-5]{2947}',x['guesses']))
        m=x['selection']
        check(len(m)==6 and x['selected']==x['validation']==max(m))
        check(x['ridge']==[1e-5,.0001,.001,.01,.1,1.][m.index(max(m))])
        check(len(x['phases'])==2*int(x['depth']>0) and min([x['seconds']]+x['phases'])>=0)
        check(max(x['residual'])<1e-11)
        shape=({'weight':(6,48),'bias':(6,)} if not x['depth']else
          {'embed.weight':(16,6),'embed.bias':(16,),'out.weight':(16,16),'out.bias':(16,),'head.weight':(6,128),'head.bias':(6,)})
        check(set(x['params'])==set(shape))
        if x['depth']==1:
            check(np.array_equal(x['params']['out.weight'],np.eye(16)))
            check(np.array_equal(x['params']['out.bias'],np.zeros(16)))
        for k,s in shape.items():
            a=np.array(x['params'][k],dtype='<f8')
            check(a.shape==s and np.all(np.isfinite(a)))
            sz+=a.size
            floating+=int(np.sum(a.astype('<f4').astype('<f8')!=a))
        models[j]=(key,x)
    check(len(models)==26 and len(source)==1)
    check(sum(1 for a,m,d in models if d==1)==8 and floating==0)
    panel=[];votes=[]
    for (arm,metric,depth),(key,x)in sorted(models.items()):
        panel.append(dict(code=key,arm=arm,depth=depth,metric=metric,correct=x['right'],validation=x['validation']))
        votes.append(x['guesses'])
    return dict(panel=panel,source_id=source.pop(),scalars=sz,nonbinary32=floating),votes


def keys(d):
    rows=[parse(x)for k,x in d.items()if k.startswith("K")]
    check([q["index"]for q in rows]==list(range(6)))
    check(len(set(q["seed"]for q in rows))==6)
    for k in ("group","actor","inputs"):
        check(all(q[k]==rows[0][k]for q in rows))
    check(all(len(rows[0][k])==175 for k in ("group","actor")))
    check(len(rows[0]["inputs"])==2)
    n_parameters={"roll":9056,"attention":9094,"tanh":9056,"lif":9056,"raw":8736,"write_tanh":9056,"write_roll":9056}
    for i,r in enumerate(rows):
        check(set(r["models"])==(set(list(n_parameters)[:4]) if i<5 else set(list(n_parameters)[4:])))
        for k,x in r["models"].items():
            check(x["weights"]==n_parameters[k]and re.fullmatch("[0-9a-f]{64}",x["sha"]))
            check(all(math.isfinite(x[t]) and x[t]>=0 for t in ("fit","query")))
            if i==5:check(0<=x["residual"]<1e-10)
            else:check(len(x["loss"])==18 and all(math.isfinite(v) for v in x["loss"]))
    summary={}
    for k in list(n_parameters)[:4]:
        curves=[r["models"][k]["loss"]for r in rows[:5]]
        summary[k]=dict(mean_last=math.fsum(v[-1]for v in curves)/5,parameters=n_parameters[k])
    all_wins=[sum(r["models"]["attention"]["loss"][j]<r["models"]["roll"]["loss"][j]for r in rows[:5])for j in range(18)]
    return dict(seeds=6,records=23,same_input_digests=True,curves=summary,
        attention_below_roll_by_step=all_wins,write_and_raw_residual_bound=1e-10)

def notation(panel,votes):
    m=len(panel)
    def mask(row):
        return tuple(sorted(sum(1<<j for j,c in enumerate(row)if c==a)for a in "012345"))
    groups=Counter(mask(row)for row in zip(*votes,strict=True))
    target=[v["correct"]for v in panel]
    best=target.index(max(target))
    check(target[best]==2641 and target.count(2641)==1 and len(groups)==650)
    initial=[0]*m
    choices=[]
    for i,(ms,n)in enumerate(groups.items()):
        k=next(x for x in ms if x>>best & 1)
        for j in range(m):initial[j]+=n*((k>>j)&1)
        choices.extend((i,u,k)for u in sorted(set(ms))if u!=k)
    check(len(choices)==1633)
    return groups,choices,initial,best,target

def pack(choices,worlds):
    lookup={(i,u):k for k,(i,u,_)in enumerate(choices)}
    data=bytearray()
    for world in worlds:
        counts=[0]*len(choices)
        for i,u,n in world:
            check(type(n)is int and 0<n<=306)
            counts[lookup[(i,u)]]+=n
        data.extend(struct.pack("<%dH"%len(counts),*counts))
    return base64.b64encode(zlib.compress(bytes(data),9)).decode("ascii")

def verify(panel,votes,proof,weights):
    groups,choices,initial,best,target=notation(panel,votes)
    if isinstance(proof,list):proof=pack(choices,proof)
    x=zlib.decompressobj()
    b=x.decompress(base64.b64decode(proof,validate=True),2**22)
    check(x.eof and not (x.unused_data or x.unconsumed_tail))
    n=len(choices)
    check(len(b)>0 and len(b)%(2*n)==0)
    cnt=len(b)//(2*n)
    check(len(weights)==cnt and all(type(q)is int and 0<q<=10**7 for q in weights))
    mass=sum(weights)
    full=[0]*len(groups)
    uniform=[0]*len(groups)
    sizes=list(groups.values())
    unique=set()
    for w,row in enumerate(struct.iter_unpack("<%dH"%n,b)):
        used=[0]*len(groups)
        y=initial.copy()
        check(sum(row)==306)
        for (i,u,k),q in zip(choices,row,strict=True):
            if q:
                used[i]+=q
                full[i]+=q*weights[w]
                uniform[i]+=q
                for j in range(len(panel)):y[j]+=q*(((u>>j)&1)-((k>>j)&1))
        check(y==target,"empirical scores")
        unique.add(row)
        check(all(n<=size for n,size in zip(used,sizes)),"size")
    gaps=[mass*n-2*e for e,n in zip(full,sizes)]
    check(min(gaps)>0)
    from fractions import Fraction as F
    margin=min(F(g,mass*n)for g,n in zip(gaps,sizes))
    plain=min(F(cnt*n-2*e,cnt*n)for n,e in zip(sizes,uniform))
    check(margin>=F(1,81) and plain>0)
    return dict(weights=weights,weight_sum=mass,uniform_gap=str(plain),patterns=len(groups),singletons=sizes.count(1),unique_world_histograms=len(unique),worlds=cnt,
                strict_positions=sum(n for g,n in zip(gaps,sizes)if g>0),min_gap_fraction=str(margin),
                champion=panel[best]["code"],fixed_total_minimax=target[best],items=sum(sizes),
                witness_base64_zlib_u16le=proof)

def run():
    parser=argparse.ArgumentParser()
    for key in ("data","ledger","previous"):parser.add_argument(key,type=Path)
    p=parser.add_mutually_exclusive_group(required=True)
    p.add_argument("--proof",type=Path)
    p.add_argument("--worlds",type=Path)
    parser.add_argument("--mixture",type=Path)
    a=parser.parse_args()
    report=roll(parse(a.previous.read_bytes()),parse(a.ledger.read_bytes()))
    d={r[0]:content(a.data,r)for r in REFS}
    meta,votes=records(d)
    witness=parse(a.proof.read_bytes())["theorem"]["witness_base64_zlib_u16le"]if a.proof else parse(a.worlds.read_bytes())
    weights=parse(a.proof.read_bytes())["theorem"]["weights"]if a.proof else parse(a.mixture.read_bytes())
    report.update(refs=REFS,bytes_new=sum(v[2]for v in REFS[:COUNT]),independent_task=keys(d),
                  models=meta,theorem=verify(meta["panel"],votes,witness,weights))
    print(canonical(report).decode("utf8"))
if __name__=="__main__":run()
