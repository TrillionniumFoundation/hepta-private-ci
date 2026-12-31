"""Offline inventory of pinned public branch trees. Never check out or import Git content."""
import hashlib,os,subprocess,re,sys,json
from pathlib import Path
from collections import Counter

def batches(items,step):
    for i in range(0,len(items),step):
        yield items[i:i+step]

def unpack(raw):
    p=0
    while p<len(raw):
        m=raw.index(b' ',p)
        n=raw.index(b'\0',m)
        q=n+21
        if q>len(raw):raise ValueError('truncated tree')
        mode=raw[p:m]
        kind={b'40000':'t',b'100644':'b',b'100755':'b',b'120000':'s',b'160000':'g'}[mode]
        yield kind,raw[m+1:n],raw[n+1:q].hex()
        p=q

def consume(git,items,kind='tree',step=64):
    for batch in batches(items,step):
        out=git('cat-file','--batch',stdin=('\n'.join(batch)+'\n').encode())
        pos=0
        for sha in batch:
            sep=out.index(b'\n',pos)
            key,k,size=out[pos:sep].decode().split()
            pos=sep+1
            limit=pos+int(size)
            assert out[limit]==10 and k==kind and sha==key
            raw=out[pos:limit]
            got=hashlib.sha1(k.encode()+b' '+size.encode()+b'\0'+raw).hexdigest()
            assert got==key
            yield key,raw
            pos=limit+1
        assert pos==len(out)

def index(git,root,heads):
    commits=sorted({c for _,c,_ in heads})
    known={k:b.split(b'\n')[0][5:].decode() for k,b in consume(git,commits,'commit')}
    assert all(known[c]==t for _,c,t in heads)
    trees=sorted(set(known.values()))
    branch_map={}
    for b,c,t in heads:
        branch_map.setdefault(t,[]).append(b)
    sub=set()
    named={}
    by_name={}
    roots_with=set()
    mark=hashlib.sha256()
    kinds=Counter()
    total=0
    for t,raw in consume(git,trees):
        total+=len(raw)
        mark.update(bytes.fromhex(t)+hashlib.sha256(raw).digest())
        for k,name,oid in unpack(raw):
            kinds[k]+=1
            if k=='t':
                sub.add(oid)
                by_name.setdefault(name,set()).add(oid)
            if b'hcsn' in name.lower():
                roots_with.add(t)
                named.setdefault(name,set()).add(oid)
    (root/'first.txt').write_bytes(b''.join((s+'\n').encode() for s in sorted(sub)))
    names=sorted([len(v) for v in by_name.values()],reverse=True)
    out=dict(branches=len(heads),commits=len(commits),roots=len(trees),rootBytes=total,
      digest=mark.hexdigest(),edges=dict(kinds),uniqueChildren=len(sub),uniqueNames=len(names),
      topByObject=names[:15],matchRootTrees=len(roots_with),
      withRootMatch=sum(len(branch_map[t]) for t in roots_with),
      matchesOutside=sum(1 for t in roots_with for b in branch_map[t] if 'hcsn' not in b.lower()),
      uniqueRootNameMatches=sum(len(s) for s in named.values()))
    return out
