"""Independent byte-by-byte evaluator. No input/output contains plaintext samples."""
from collections import Counter,defaultdict
import re
import math,json
import numpy as np
from replica import LAG,need,sha

LAGS=(0,32,128,256)
ARMS=('correct','wrong','absent','unit','frozen','fixed','fixed_wrong')
RATES=(16,8,4,2,1)
BOOKS=LAG.parent/'causal_reserve_20261229'/'SOURCES.json'


def audit_samples(folder):
    manifest=json.loads((LAG/'windows.json').read_bytes())
    source=BOOKS.read_bytes()
    need(sha(source)==manifest['index'],'index')
    books=json.loads(source)['books']
    need(len(books)==len(manifest['windows'])==21,'book count')
    windows=[]
    duplicate=Counter()
    all_blocks=defaultdict(set)
    for entry in books:
        name=entry['id']
        data=(folder/entry['file']).read_bytes()
        need(len(data)==entry['bytes'] and sha(data)==entry['sha256'],'original bytes')
        starts=list(re.finditer(rb'(?im)^\*\*\* *START OF (THE|THIS) PROJECT GUTENBERG.*?\n',data))
        stops=list(re.finditer(rb'(?im)^\*\*\* *END OF (THE|THIS) PROJECT GUTENBERG',data))
        need(len(starts)==len(stops)==1,'marker count')
        lo,hi=starts[0].end(),stops[0].start()
        need((lo,hi)==(entry['body_start'],entry['body_end']),'marker boundary')
        old=[lo+(hi-lo)*pct//100 for pct in (16,25,35,45,55,65,75,85)]
        # Half-open intersection, independent enumeration by number rather than endpoint.
        candidates=[]
        for j in range((hi-lo-2048)//385):
            i=lo+1024+385*j
            if max(min(i+385,k+4610)-max(i,k) for k in old)<=0:
                h=int(sha(('hepta-lag1/%s/%d'%(name,i)).encode('ascii')),16)
                candidates.append((h,i))
        chosen=[i for _,i in sorted(candidates)[:128]]
        v=manifest['windows'][name]
        need(v['positions']==chosen and v['excluded']==old and v['pool']==len(candidates),'selection')
        order=sorted(chosen)
        need(len(chosen)==128 and min(np.diff(order))>=385 and min(order)>=lo+1024
             and max(order)+385<=hi-1024,'distance')
        parts=[data[i:i+385] for i in chosen]
        duplicate['adjoining_identical_prefixes']+=sum(parts[i][:64]==parts[(i-1)%128][:64]
                                                           for i in range(128))
        for r in parts:
            for typ,b in [('window',r),('prefix',r[:64]),('common',r[64:])]+[
                    ('target64_lag%d'%k,r[65+k:129+k]) for k in LAGS]:
                old_count=len(all_blocks[typ])
                all_blocks[typ].add(b)
                duplicate[typ]+=int(old_count==len(all_blocks[typ]))
        windows.append((name,parts))
    return windows,dict(books=len(windows),per_book=128,windows=2688,prior_ranges=168,
             interval_overlap=0,duplicate_after_first=dict(duplicate),marker_pairs=21)


def index_stream(index,raw):
    token=''
    for t,b in enumerate(raw):
        i=b
        if 65<=b<=90 or 97<=b<=122:
            token=(token+chr(b|32))[-32:]
            if ('p',token) in index:
                i=index['p',token]
            else:
                for n in (4,3,2):
                    if len(token)>=n and ('s',token[-n:]) in index:
                        i=index['s',token[-n:]]
                        break
        elif b==39 or (b==153 and t>=2 and raw[t-2:t]==bytes([226,128])):
            token+="'"
        elif b not in (226,128):
            token=''
        yield i


def prefix(raw):
    # Count unit transitions by independent suffix length. No cross-boundary event.
    freq={}
    for k in range(1,6):
        for start in range(64-k):
            key=raw[start:start+k]
            current=freq.setdefault(key,Counter())
            current[raw[start+k]]+=1
    return {k:(sum(v.values()),v) for k,v in freq.items()}


def advance(a,b,wa,wb):
    x,y=a*wa,b*wb
    total=x+y
    return total,x/total,y/total


def scalar(index,table,raw,left,right):
    # One table and one held-out window. Independent online Bayes updates.
    generated=index_stream(index,raw)
    local={}
    cw=aw=ww=bw=.5
    losses=[]
    for t in range(320):
        parent=table[next(generated)]
        state=[]
        end=t+1
        for k in range(1,min(end,5)+1):
            key=raw[end-k:end]
            rec=local.setdefault(key,[0,{}])
            state.append((rec,left.get(key),right.get(key)))
        target=raw[end]
        c=w=a=u=prior=parent[target]
        for d,(rec,g,b) in enumerate(state):
            rate=RATES[d]
            m=rate+rec[0]
            count=rec[1].get(target,0)
            a=(a*rate+count)/m
            if g:
                mass,f=g
                y=f.get(target,0)
                c=((c*rate+count)*rate+y)/(m*rate+mass)
                u=(u*rate+count+y)/(m+mass)
            else:
                c=(c*rate+count)/m
                u=(u*rate+count)/m
            if b:
                mass,f=b
                w=((w*rate+count)*rate+f.get(target,0))/(m*rate+mass)
            else:
                w=(w*rate+count)/m
            rec[0]+=1
            rec[1][target]=count+1
        cc,cw,aw=advance(c,a,cw,aw)
        ww0,ww,bw=advance(w,a,ww,bw)
        losses.append(tuple(-math.log(p) for p in (cc,ww0,a,u,prior,c,w)))
    return np.asarray(losses)


def slices(loss):
    return [[math.fsum(loss[k:k+64,i])/64 for i in range(7)] for k in LAGS]


def all_scalar(index,tables,windows):
    out=np.empty((21,2,128,4,7),np.float64)
    for j,(_,parts) in enumerate(windows):
        edits=[prefix(b[:64]) for b in parts]
        for i,block in enumerate(parts):
            for m,table in enumerate(tables):
                loss=scalar(index,table,block[64:],edits[i],edits[(i+127)%128])
                out[j,m,i]=slices(loss)
    need(np.isfinite(out).all() and (out>0).all(),'score range')
    return out
