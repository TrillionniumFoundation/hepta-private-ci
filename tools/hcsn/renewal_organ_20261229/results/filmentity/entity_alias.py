"""Exact catalogue collisions and uniform-prior limits.
No train/test questions, labels, routes or model outputs are read."""
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
import sys,math,hashlib,json,os,re,io,zipfile
TABLE='9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661'
BANK='c8d5cd7924ed80208be621d8b27f8c1c90d01ec43525c2a5dea3d22f3a16f0fc'
KB='9b4d3b3066266075ad1577b4beed68e6e112e76e1a29ed2cb00a2896d2b792af'
def check(z):
    if not z:raise ValueError('catalogue mismatch')
def digest(path):
    x=hashlib.sha256()
    with path.open('rb')as f:
        for b in iter(lambda:f.read(1024*1024),b''):x.update(b)
    return x.hexdigest()
def summarize(groups):
    freq=Counter(groups)
    n=sum(k*v for k,v in freq.items())
    check(n==43234)
    return dict(n=n,unique_observations=sum(freq.values()),
        ambiguous_classes=sum(v for k,v in freq.items()if k>1),
        ambiguous_labels=n-freq[1],largest=max(freq),size_histogram=dict(freq),
        same_observation_pairs=sum((k*(k-1)//2)*v for k,v in freq.items()),
        remaining_bits=sum(k*math.log2(k)*v for k,v in freq.items())/n,
        max_correct={j:sum(min(j,k)*v for k,v in freq.items())for j in (1,3,5,10)})
def run(root,kb):
    table=root/'kb_entity_dict.txt';bank=root/'kb_entity.npz'
    check(digest(table)==TABLE and digest(bank)==BANK and digest(kb)==KB)
    names={}
    for line in table.read_text().splitlines():
        i,t=line.split('\t')
        names[int(i)]=t
    check(len(names)==len(set(names.values()))==43234)
    incident=defaultdict(set)
    for row in kb.read_text().splitlines():
        a,r,b=row.split('|')
        incident[a].add((r,1));incident[b].add((r,-1))
    equal=defaultdict(list)
    with zipfile.ZipFile(bank,'r')as z:
        def read(k):
            raw=z.read(k)
            a=np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=1024)
            check(a.ndim==2 and a.shape[1]==20 and a.dtype.str=='<f8'and np.isfinite(a).all())
            return a.tobytes()
        for key in z.namelist():
            m=re.fullmatch(r'entity-(\d+)\.npy',key);check(m)
            idx=int(m[1]);raw=read(key);d=hashlib.sha256(raw).digest()
            if equal[d]:check(raw==read(equal[d][0][0]))
            equal[d].append((key,idx))
    missing=0;side=Counter();samecase=0
    for d,group in equal.items():
        norm=set()
        for _,i in group:
            s=names[i]
            if not incident[s]:missing+=1
            side[d,frozenset(incident[s])]+=1
            norm.add(' '.join(s.casefold().split()))
        samecase+=len(group)>1 and len(norm)==1
    return dict(program=digest(Path(__file__)),archive=BANK,table=TABLE,kb=KB,
        comparison='direct payload bytes, all float64 little-endian with 20 columns',
        only_audio=summarize(map(len,equal.values())),
        oracle_with_entire_incident_direction_profile=summarize(side.values()),
        labels_without_incident_edges=missing,ambiguous_groups_equal_after_case_whitespace=samecase)
if __name__=='__main__':
    os.umask(0o077);check(len(sys.argv)==3)
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
