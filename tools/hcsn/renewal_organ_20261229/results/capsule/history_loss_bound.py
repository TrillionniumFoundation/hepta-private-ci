"""Aggregate checks on Git objects only. Never unpack into files or import historical code."""
import argparse,base64,csv,hashlib,io,json,lzma,math,re,struct,tarfile,zipfile,zlib
from pathlib import Path,PurePosixPath
from collections import Counter
def check(ok,message="verification"):
    if not ok:raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
CAP=96<<20
def decode(x):
    if x.startswith(b"\x1f\x8b"):
        d=zlib.decompressobj(31)
        out=d.decompress(x,CAP)
        check(d.eof and not d.unused_data and not d.unconsumed_tail)
        return out
    if x.startswith(b"\xfd7zXZ\0"):
        d=lzma.LZMADecompressor(memlimit=CAP)
        out=d.decompress(x,max_length=CAP)
        check(d.eof and not d.unused_data)
        return out
    raise ValueError("unknown frame")
def members(x):
    consumed=n=0
    seen=set()
    def take(name,size):
        nonlocal consumed,n
        n+=1
        consumed+=size
        check(0<=size<=CAP and consumed<=CAP and n<=12000)
        p=PurePosixPath(name)
        check(not p.is_absolute() and ".."not in p.parts and "\\" not in name and len(name)<4096 and name not in seen)
        seen.add(name)
    if x.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(x))as z:
            for row in z.infolist():
                if row.is_dir():continue
                take(row.filename,row.file_size)
                check(row.compress_type in (0,8) and not row.flag_bits & 1)
                with z.open(row) as f:y=f.read(row.file_size+1)
                check(len(y)==row.file_size and row.CRC==zlib.crc32(y))
                yield row.filename,y
    else:
        with tarfile.open(fileobj=io.BytesIO(x),mode="r:")as t:
            for row in t:
                if row.isdir():continue
                check(row.isfile()and not row.sparse)
                take(row.name,row.size)
                y=t.extractfile(row).read(row.size+1)
                check(len(y)==row.size)
                yield row.name,y
def content(root,ref):
    code,oid,n,digest=ref
    b=(root/oid).read_bytes()
    check(len(b)==n and sha(b)==digest and hashlib.sha1(("blob %d\0"%n).encode()+b).hexdigest()==oid,code)
    return b

REFS=[["R16651","17affd5912caaef6ed1691b3f3c9f2d6b9196d25",9796,"bd890a18a414f61612f144ea8c2fa20dadb0aa8437fd305aa7f53e3209260e49"],["P9602","184d6862b5fd20f25955965fb3aa1b252844cb8f",34960,"bfba8c4a99d5fa2e3b3f957d70e29651d6a8497e8202897f05467a30a728d909"],["R16455","26bb4c95514a739f293b80f3e75c98e52c2c01ca",97927,"b8b6d5b6c0070f91e86b90064957235df064fa2d85e8e0cb55f804902cf5ed40"],["P9794","33a335a644cfc726e94d02f8c223993262218a1e",4194304,"5f412c046d4e82687a09ebb67d04ae12aa89f342c97ec47548c65dba8b838e04"],["P9795","7c57a31a31d4fac43d97ff8ea012fa74e3f3594f",1620749,"67e3a1123c2cf0c687d5cb417a467a2554f5d0e39594acc75e2dede7803adb71"],["R16458","b0f3d5c194d95d35d8a0a4adb269cb01fcd1ade6",96888,"5f95f89e2f9d3573b754a3cabeb606d5c245ac415f25c45316176f476121f760"],["R16699","f090fdb277ea10dccc465f19d3c922691014f4c2",402,"b827340cabcb9f52b2d0c31e5bad1ba06060784c0201f98e52a6da559e9b29ba"],["P9796","7791e6d850a60e67a767513ff0fbeb0523e52096",4194304,"cc0d883cf8c7bab7079d34a2426943f2e2cae6cd312333bf98e567c2402328d9"],["P9797","0b9e6529413bc7d5db21afc41bd91856b4f56f78",4194304,"6ab71a40b6ff43d6f0f2f8aaa02f1e0a7839d1461b095ede8b21a7b69299d71b"],["P9798","ad589485a1de421e3094d2417d657c978d1efc78",4194304,"b08b272e81b3e823f340bd2c8b9abc030cfb66a80ae4ad15e72708fc09357163"],["P9799","8318e5a787fc3e2ed3ab2b919ed5a77d23278141",4194304,"a5a0a4305876644e7a4c0c5485fc2393f87afd85b3493d5c0e7b2d98ebc7b03d"],["P9800","6cb580a4fcfe38ce1e2c21d1e8d9a0992666310c",4194304,"c9718ea818d596feee37f2cfec11edcf4e3d803b92dadf074548b3d2419a5fdc"],["P9801","ba5aeab708f0aa2077664723b1f84075373603cb",1903511,"92793af4dbe1fe60bb5ba129a0112aba1cd89035875ed04fa4ea647a7784f81e"],["P3959","041b044dca6933212cd51567f7ce9b819a5645e7",11438,"5927fa532b6af9fe395e55440bd91b6eeddf8a904dd56dc57f41ee849dd84bf2"],["P3957","0db474c549fd3664c6969ca39d753b1113cfa56a",115173,"8ca033fda138d70ded7cf524b7035408960d5dfdce297d8e1522f08180d4eca5"],["P8184","20187f6cad1353b5ea26d977f565e82b4f4c45e4",308465,"6aa00c9272f798772d76ab8857d26dc2ccfc7ea0b9e618c5ee74225c1769647b"],["P4728","20a53c09414e87ad5634cab1415b892853b8c52d",166070,"f13efe22242409b062ed1157eea1694fc321d023dd02d39fe565b67628acf7b7"],["P8904","2308ad1d355091541253bb0e9cdaf1792caef326",72798,"c86ce3068c75bb124d351d9aca6c01374085c5385f53fcd38700221f3fb84f49"],["P4884","239c321c98e756d53bff72977f5b0e5b801f1791",24370,"ef6854b69e5e639d1159711bc014b327d00a95c983c8fab832b19d09fb17c466"],["P9121","2e600f0a68fa5a11435c7ed15fcd642f9bc7949d",244253,"d203994dc221fa975affc03ed91066f1433bded134bfcc27ad1f5124fee9eae1"],["P4838","328528f60b1f0bb84b761e2d1e1e0eef51442248",457316,"75db1a1499969b89395804f61d417023c30d5c6ccd5bda62c1493601503a8f7a"],["P4837","33c47bfd2b13c6e24f60c2b5fb3991217ba050ea",209485,"b2fa90124835a0c8a1d5275284b6d4a4dff9e3894aa91f97d98d621e15f55625"],["P5175","3464ed77bfe663b4dcf163f8b216cc39bc1ebb57",89663,"548c764f007d1f5d78b592bf9a6c09166b8aee1b853f96cf68d3a45a87905e28"],["P9592","3527c59451daaf9cc693c0e88d79cb3219971bb4",139193,"a9d5d39155b0d93a89c246c69cb82960b5b9308b6150dd1809486e10791791f5"],["P9612","386a85db989e3d06ed61e6795592f1074d029dc0",332897,"84da2cbd5fbc25b39b2c8c6b612ddb43516e4da8f96a3febc0c011247bceb187"],["P3847","3bc62bb9ca220b8c9dbc0d85283ef2aa7dee4ebf",126859,"87f57ad2d58977d5c9847a0d5419586a285b0ac68b5955ba926b2aaea73931da"],["P5174","3e7e80319438f793e795d5f29bf132eb85bc68e2",24680,"cd1169239f27e7340c6065a9172c6c90709bdffc66bff19c4f12fad1d1bc6606"],["P8170","51296f2998f6b8c16499d0c802a06e01a57762ca",83006,"a14aa34f73fb9b05f3563c0a0674df765d03d281444d47eb12e697c352c8613f"],["P7711","52716bb7eba34ccab1078d221b75e0c6e634b0ab",136047,"8e274d67dc45ec4fa147565cbb2b62433b7226a8b887de947f250d8f8d62f52e"],["P9120","8357312fccda42a2275b84849c2ae35f2113d24e",368683,"c145cd011aeb52393772b84b28e9df64a4617bd1f6d15d80cba4dec86482817c"],["P9122","84ebb7e35f72c3e568cf95579103730f9144680c",10334,"12add7d4b71a90c1f5021795879717344475616f89b6ffd29017c468b08ba4c3"],["H39","003f26c732f36130447810725d9e5ec24c0011e8",28557,"1cb6fec94e35d04d0f43a4f95ab21603cdd9ca514813fd518c862115dbd5b9b8"],["H8560","30dca70979cf2f37fc005fb5bad4b2f985d9d8f9",24124,"4cb1caa2a363645012d8aa6ba16140278b0209b40d37369fd517bae23c40f499"],["H11664","42cc3b22c3734fc16ede58e70128e5e941b76ab3",28645,"f874acfd75ffd0f85d96899b26fca6af5a12b7e97025fb18930e0b2ec9992d1a"],["H12607","4822781cf47120f9238d21434ba909ce94a8aab5",24003,"b12984c41d390eb8ef09431f113b8c2ca5b7b086681e695ede98064f64027b12"],["H13263","4be4698cf632613f062db1cebcb4fbaf64ccf457",24249,"bb7a5fa157681942155e0f094696749d44068959fd60ab19a9baabb7b4ddfea5"],["H21101","7922a9baff2f982343f5240f9a634c58d51359a7",29124,"a02ebf09608c80ac348bf47002a0ab0f53bb5e992ab1f23ceaf170020f90fa12"],["H24641","8cc56c5cb2564a4b27691136b840fa704e634ebc",24022,"b25cc22b52a7f8d48932ded041d567b946b15ee4afd763bb193cc1dadb8f952b"],["H26914","9a0914db789afb35dac7bdc419962322f91d11b6",24499,"91b089694aab7b6b9aaa04251d543f6bb0b15cbfd54da1d316a4209557b662f9"],["H27437","9ceceec6f91bdee9c61fbec0cb2ce6244c9e2a6f",29130,"66714d003e699be2109d57ff85b808b19e76668732f03a0a8e7794e2e625d657"],["H31797","b5cdb80e57636dbd8027d1261d5b70687a806f29",24085,"568c53323cb47f53901735c02bf5cb116dba4450f5248482d06aadf4b82ed9af"],["H34704","c66aa251576842b6595f0dad9a1d95a001bb2eac",9829,"624de400fcd1e75dff44614fc95acba3dafacd8041c22595fa5226e16064ec43"],["H34778","c6d6567ffbb530e1200266a1bbe8788a23fa58be",28726,"1eaea3879f332d1f994cc2a0a05ecc7446187405d862dd1af0f52c3cb3b41067"],["H35956","cda4bb617793d12597ba77c6c413fa45c955d02c",24619,"f283c95d660ec890b4bf957f94c675dda4e8fc147a44b9ba89e8ff742b3c7c4d"],["H39701","e299df9cc41494e45ce55cc3e456550cbd506030",28451,"17c4f04a66e6b790d4500960af630b996775a264b3213092105f324b42116262"],["H40398","e6a67b2d674fe3784da89ecdfe0a43eebae19ce7",23943,"fd7107af42b219fed0113aecfc454b819153a5463aecb65bacd0c8a2b315d53d"],["H42055","f037d1c2efe25b3180f5bc60a04280e3f56ced52",28473,"9788718a9c29732bf484bc38846dd91dbfe1af6a48ad592114972847394cfc84"],["H42275","f176a744b48bddd27fec7b44d27759ff633c1c7d",28547,"435581266fff1b3d755d6abd0f16ae9f509dd32d7b2b5dba66dcc020334ef032"],["x22a7","23cf128ff8181bda57b68de439c8c7cf898424f3",5501,"7c6ecab6e15892cbb591ff6489fd1b5471b93fc7e23ac5d62026d0ce3c6ef57c"],["x22a8","4fb5c346f5692ea9cae5b81d216350d93a7da071",23129,"9669cb6cb1be061202ac5370a75c8c0bea65a36ddf26434305cb3619b816bc65"],["x26e8","c0dc0390f0929ef384566ef6699fcd52055ed084",6629,"20f2c6cbab4654ed4382cef943e957f390475d29c5c47f3b49398d56d8fa6a93"],["x26e9","5794db61317f9533fcf61d38d9a5b7e7be6826f7",4932,"cd803f96c832181b35f4c0dda70e33e7401c315114fe47d1ed6f7f889ac70c8d"]]
COUNT=48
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
    check(bits.bit_length()<=len(ordered) and previous["covered"]==42184)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))



from statistics import mean
from pathlib import PurePosixPath
from fractions import Fraction as F
from collections import defaultdict
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np

def read_archive(d,key):
    offset=9794 if key=='x22a7'else 9796
    m=parse(d[key])
    parts=[]
    for i,v in enumerate(m['parts']):
        b=d[f'P{offset+i}']
        check(sha(b)==v['sha256'] and len(b)==v['bytes'])
        parts.append(b)
    raw=b''.join(parts)
    check(sha(raw)==m['archive_sha256'])
    files=dict(members(decode(raw)))
    check({k:dict(bytes=len(v),sha256=sha(v))for k,v in files.items()}==m['files'])
    return files

def named(files,base):
    results=[b for n,b in files.items()if PurePosixPath(n).name==base]
    check(len(results)==1)
    return results[0]

def stream(raw):
    cap=336000000
    check(int.from_bytes(raw[-4:],'little')==335145393)
    consumed=0
    trail=b''
    z=zlib.decompressobj(31)
    for i in range(0,len(raw),32768):
        chunk=raw[i:i+32768]
        while chunk:
            page=z.decompress(chunk,1<<20)
            consumed+=len(page)
            check(consumed<=cap and not z.unused_data)
            chunk=z.unconsumed_tail
            lines=(trail+page).split(b'\n')
            trail=lines.pop()
            check(len(trail)<65536)
            for line in lines:
                check(len(line)<65536)
                yield parse(line)
    check(z.eof and not trail and consumed==335145393)

def state_task(d):
    files=read_archive(d,'x22a7')
    raw=named(files,'confirmation.json')
    x=parse(raw)
    gates=parse(named(files,'cost_and_gates.json'))
    check(sha(raw)==gates['upstream_confirmation_sha256'])
    s=gates['cpu_cost_summary']
    oc=s['fixed_ordinary_filter']
    ac=s['analytic_filter']
    g=gates['quality_cost_gates']['fixed_ordinary_filter']
    check(g['all_regimes_noninferior'])
    ratios={k:oc[k]/ac[k]for k in ('batch','scalar')}
    check(all(g['empirical_counterexample_by_workload'][k]==(v<=1) for k,v in ratios.items()))
    gaps=[]
    for regime,r in x['regimes'].items():
        m=r['metrics_by_checkpoint']
        baseline=m['fixed_ordinary_filter']
        for i in (17,29,43):
            one=m['analytic_filter_'+str(i)]
            check(baseline['regret']==one['regret']==0)
            gaps.append(abs(one['brier']-baseline['brier']))
    return dict(compared=len(gaps),max_brier_gap=max(gaps),ordinary_over_analytic_seconds=ratios,
               members=len(files),upstream_claim_of_necessity=x['verdict']['analytic_state_irreplaceable'])

def stats(x):
    v=np.asarray(x,dtype=float)
    check(v.shape==(5,))
    avg=float(v.mean())
    gap=3.960786482770184*float(v.std(ddof=1))/math.sqrt(5)
    return dict(mean=avg,interval=[avg-gap,avg+gap])

def agree(x,y):
    check(abs(x['mean']-y['mean'])<1e-9 and max(abs(a-b)for a,b in zip(x['interval'],y['interval']))<1e-9)

def threshold(a,b):
    # Lower endpoint as a function of inverse volume is concave.
    def lower(n):return stats(a-b/n)['interval'][0]
    check(min(b)>0)
    if stats(a)['interval'][0]<=0:
        return dict(high_volume_positive=False,nonpositive_at_all_volumes_proven=bool(np.mean(a)<=0))
    lo=0
    hi=1
    while lower(hi)<=0:
        lo=hi
        hi*=2
        check(hi<2**48)
    while lo+1<hi:
        v=(lo+hi)//2
        if lower(v)>0:hi=v
        else:lo=v
    return dict(high_volume_positive=True,first_positive=hi,lower=lower(hi),prior_lower=lower(lo)if lo else None)

def value_task(d):
    files=read_archive(d,'x22a8')
    e=parse(named(files,'SUMMARY.json'))
    g=parse(named(files,'GATES.json'))
    raw=named(files,'RAW.jsonl.gz')
    check(sha(raw)==g['raw_sha256']==e['raw_sha256'])
    all_rows={}
    keys=('utility','correct','decisions','events','cpu_seconds','task_return')
    trials=set()
    for x in stream(raw):
        item=x['mode'],x['regime'],x['seed']
        key=item+(x['contract'],x['episode_seed'])
        check(key not in trials)
        trials.add(key)
        p=x['runs']
        check(set(p)=={'new','old'})
        r=all_rows.setdefault(item,Counter())
        for k in keys:
            v=p['new'][k]-p['old'][k]
            check(math.isfinite(v))
            r[k]+=v
        r['pairs']+=1
    check(len(all_rows)==60 and len(trials)==61440)
    rows=defaultdict(dict)
    for j in e['fits']:
        item=j['mode'],j['regime'],j['seed']
        r=all_rows.pop(item)
        check(j['pairs']==r['pairs']==1024)
        y={k:r[k]/1024 for k in keys}
        y['preparation']=j['new_preparation_cpu_seconds']
        y['net_utility']=y['utility']-y['cpu_seconds']-y['preparation']/10000
        for k,z in j['differences'].items():check(abs(y[k]-z)<1e-10,k)
        rows[item[:2]][item[2]]=y
    check(not all_rows)
    results={}
    protected={}
    for j in e['summaries']:
        mode,regime=j['mode'],j['regime']
        fits=rows[mode,regime]
        def read(k):return np.array([fits[s][k]for s in sorted(fits)])
        for k,v in j['paired_effects'].items():agree(stats(read(k)),v)
        a=read('utility')
        cpu=read('cpu_seconds')
        b=read('preparation')
        for v in j['cost_sensitivity']:
            agree(stats(a-v['cpu_price']*(cpu+b/v['deployment_sessions'])),v)
        protected[mode,regime]=read('net_utility')
        results.setdefault(mode,{})[regime]=dict(net=stats(read('net_utility')),task=stats(a),
            accuracy_delta=stats(read('correct')),mean_preparation=float(b.mean()),threshold=threshold(a-cpu,b))
    check(len(e['summaries'])==12)
    for row in g['nominal']:
        check(row['priced_net_positive_lower_bound']==(results[row['mode']]['nominal']['net']['interval'][0]>0))
    h='first_passage'
    start=protected[h,'nominal']
    edges={}
    for row in g['first_passage_shifted_regimes']:
        label=row['regime']
        alt=protected[h,label]
        check(row['priced_net_positive_lower_bound']==(stats(alt)['interval'][0]>0))
        check(stats(start)['interval'][0]>0>stats(alt)['interval'][0])
        def limit(u):return stats((1-u)*start+u*alt)['interval'][0]
        low,high=0,1
        for _ in range(42):
            mid=(low+high)/2
            if limit(mid)>0:low=mid
            else:high=mid
        check(limit(low)>0>=limit(high))
        edges[label]=dict(positive=low,nonpositive=high)
    return dict(pairs=len(trials),fits=len(e['fits']),modes=results,members=len(files),
                sensitivity_cells=sum(len(v['cost_sensitivity'])for v in e['summaries']),
                shifted_lower_endpoint_crossings=edges,
                all_matched_ordinary_positive=all(r['priced_net_positive_lower_bound']for r in g['matched_ordinary_superiority']))
# These are aggregate success totals and archived prediction vectors only.
# No per-example references are used or produced.
def records(d):
    models={}
    source=set()
    sz=0;floating=0
    for key,b in d.items():
        if not key.startswith('H') and key!='R16651':continue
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
        for k,s in shape.items():
            a=np.array(x['params'][k],dtype='<f8')
            check(a.shape==s and np.all(np.isfinite(a)))
            sz+=a.size
            floating+=int(np.sum(a.astype('<f4').astype('<f8')!=a))
        models[j]=(key,x)
    check(len(models)==18 and len(source)==1)
    panel=[];votes=[]
    for (arm,metric,depth),(key,x)in sorted(models.items()):
        panel.append(dict(code=key,arm=arm,depth=depth,metric=metric,correct=x['right'],validation=x['validation']))
        votes.append(x['guesses'])
    return dict(panel=panel,source_id=source.pop(),scalars=sz,nonbinary32=floating),votes

def vote_poly(panel,votes,pre=None):
    from itertools import combinations
    n=len(votes[0]);m=len(votes)
    def pattern(row):
        return tuple(sorted(set(sum(1<<j for j,x in enumerate(row)if x==c)for c in "012345")))
    counts=Counter(map(pattern,zip(*votes,strict=True)))
    groups=sorted(counts)
    rhs=[x['correct']for x in panel]
    if pre is None:
        from scipy.optimize import linprog
        from scipy.sparse import csr_matrix
        opt=[]
        for j,g in enumerate(groups):
            for mask in g:
                opt.append(([k for k in range(m)if mask>>k&1]+[m+j],mask))
        r=[];c=[]
        for i,(terms,_)in enumerate(opt):
            for j in terms:r.append(j);c.append(i)
        E=csr_matrix((np.ones(len(r)),(r,c)),shape=(m+len(groups),len(opt)))
        tot=rhs+[counts[k]for k in groups]
    masks=sorted(set(v for g in groups for v in g))
    cols={v:tuple(k for k in range(m)if v>>k&1)for v in masks}
    den=10**6
    lower=[];risk=0;stronger=0
    for ell,(i,j)in enumerate(combinations(range(m),2)):
        a,b=(i,j)if rhs[i]>=rhs[j]else(j,i)
        score=lambda v:int(v>>b&1 and not(v>>a&1))
        if pre is None:
            obj=np.array([score(mask)for terms,mask in opt])
            sol=linprog(obj,A_eq=E,b_eq=tot,method='highs')
            check(sol.success)
            y=[int(round(den*w))for w in sol.eqlin.marginals[:m]]
        else:
            y=pre['bounds'][ell]['multipliers']
        check(len(y)==m and all(type(k)is int for k in y))
        adj={v:den*score(v)-sum(y[k]for k in cols[v])for v in masks}
        total=sum(s*t for s,t in zip(y,rhs))
        total+=sum(t*min(adj[v]for v in g)for g,t in counts.items())
        gap=sum(x!=y for x,y in zip(votes[a],votes[b]))
        naive=max(0,rhs[b]-(n-gap))
        loss=max(naive,-(-total//den))
        hi=min(rhs[b],(gap+rhs[b]-rhs[a])//2)
        check(0<=loss<=hi)
        risk+=loss>0;stronger+=loss>naive
        lower.append(dict(challenger=a,base=b,multipliers=y,changed=gap,
                          lower=loss,upper=hi,two_only=naive,net=rhs[a]-rhs[b]))
    return dict(groups=len(counts),denominator=den,risks=risk,improved=stronger,bounds=lower)

def direction(d):
    results={}
    for key in ['R16455','R16458']:
        x=parse(d[key]);check(set(x)=={'1','64'})
        for depth,z in x.items():
            check(set(z)=={'V_to_A','A_to_V'})
            for way,t in z.items():
                before=np.array(t['immediate'])
                check(len(before)==151 and all(len(y)==151 for y in t.values()))
                base=key+'_'+depth+'_'+way
                results[base]={}
                for k in (64,512,4096):
                    name='strong_'+str(k)
                    y=np.array(t[name])
                    gained=np.array(t[name+'_rescued'])
                    lost=np.array(t[name+'_lost'])
                    check(np.array_equal(y-before,gained-lost))
                    check(min(lost.min(),gained.min())>=0)
                    check(min(y)>=0 and max(y)<=6)
                    results[base][str(k)]=dict(before=int(before.sum()),after=int(y.sum()),
                     lost=int(lost.sum()),rescued=int(gained.sum()),positive=int((y>before).sum()),negative=int((y<before).sum()),
                     above_assignment=int((y>t['assignment']).sum()),changed=sum(t[name+'_changed']),stale=sum(t[name+'_stale']))
    r=parse(d['R16699'])
    check(r['groups']==151 and r['width']==1/64 and r['least']>0 and r['largest']<1 and len(r['directional'])==7)
    return results

def supplemental(d):
    report={}
    for key,*_ in REFS[13:31]:
        src=d[key];raw=decode(src)if src.startswith(b'\x1f\x8b')else src
        if key=='P8184':
            text=raw.decode('utf8')
            report[key]=dict(bytes=len(raw),lines=len(text.splitlines()),sha256=sha(raw))
        elif key=='P5174':
            obj=parse(raw)
            report[key]=dict(bytes=len(raw),fields=len(obj),sha256=sha(raw))
        else:
            cnt=Counter();lens=0
            for name,b in members(raw):
                ext=PurePosixPath(name).suffix.lower()
                cnt[ext if ext in('.py','.json','.hepta','.md','.npz','.cpp','.toml','.rs')else 'other']+=1
                lens+=len(b)
            report[key]=dict(bytes=lens,members=sum(cnt.values()),suffixes=cnt)
    return report

def run():
    a=argparse.ArgumentParser()
    for key in ('data','ledger','previous'):a.add_argument(key,type=Path)
    a.add_argument('--proof',type=Path)
    u=a.parse_args()
    report=roll(parse(u.previous.read_bytes()),parse(u.ledger.read_bytes()))
    d={r[0]:content(u.data,r)for r in REFS}
    meta,votes=records(d)
    prior=parse(u.proof.read_bytes())['vote_poly']if u.proof else None
    report.update(refs=REFS,bytes_new=sum(v[2]for v in REFS[:COUNT]),storage=supplemental(d),
                  direction=direction(d),models=meta,vote_poly=vote_poly(meta['panel'],votes,prior),
                  state=state_task(d),value=value_task(d))
    print(json.dumps(report,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False))
if __name__=='__main__':run()
