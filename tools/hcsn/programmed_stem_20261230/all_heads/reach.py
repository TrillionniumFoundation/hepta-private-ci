"""Reconstruct reachability without following symlinks or unpacking archives."""
import gzip,json,hashlib
from index import consume,unpack
from collections import defaultdict,Counter,deque

def mark(values):
    b=''.join(k+'\n' for k in sorted(values)).encode()
    return {'objects':len(values),'sha256':hashlib.sha256(b).hexdigest()}

def inspect_forest(git,root,heads,old,ensure):
    folder=root/'scan-graph'
    meta=[json.loads(p.read_bytes()) for p in sorted(folder.glob('*.json'))]
    seen=set()
    todo={t for _,_,t in heads}
    edges=defaultdict(list)
    tags=defaultdict(set)
    named_files=set()
    strict_trees=set()
    everything=Counter()
    frontier=[]
    for n,data in enumerate(meta):
        assert n==data['level'] and data['trees']==len(todo)
        assert hashlib.sha256('\n'.join(sorted(todo)).encode()).hexdigest()==data['frontier']
        frontier.extend(sorted(todo))
        everything.update(data['edges'])
        seen.update(todo)
        target=set();count=0
        with gzip.open(folder/('%03d.tree.gz'%n),'rb') as f:
            for row in f:
                parent,child,name=row.decode().split()
                assert parent in todo
                target.add(child)
                edges[parent].append(child)
                count+=1
        assert count==data['edges'].get('t',0) and len(target)==data['children']
        with gzip.open(folder/('%03d.hits.gz'%n),'rb') as f:
            for row in f:
                parent,k,child,key=row.decode().split()
                assert parent in todo
                tags[parent].add('broad')
                if b'hcsn' in bytes.fromhex(key).lower():
                    tags[parent].add('strict')
                    if k=='t':strict_trees.add(child)
                    elif k=='b':named_files.add(child)
        todo=target-seen
    assert not todo,'incomplete'
    # Traverse descendants, preserving component identity even in the presence of shared objects.
    def closure(rs):
        q=deque(rs);got=set(rs)
        while q:
            u=q.popleft()
            for v in edges.get(u,()):
                if v not in got:got.add(v);q.append(v)
        return got
    inbound=Counter(v for children in edges.values() for v in children)
    q=deque(t for t in seen if not inbound[t])
    ordered=[]
    while q:
        u=q.popleft()
        ordered.append(u)
        for v in edges.get(u,()):
            inbound[v]-=1
            if not inbound[v]:q.append(v)
    assert len(ordered)==len(seen)
    for t in reversed(ordered):
        for v in edges.get(t,()):
            tags[t].update(tags[v])
    classes=Counter()
    for name,commit,t in heads:
        k=('named' if 'hcsn' in name.lower() else 'other')+('_strict' if 'strict' in tags[t] else '_broad' if 'broad' in tags[t] else '_negative')
        classes[k]+=1
    strict=closure(strict_trees)
    # A frozen older ref may no longer have its original root in the new graph.
    extra=old-seen
    unknown=set()
    while extra:
        ensure(sorted(extra),32)
        waiting=set()
        for u,raw in consume(git,sorted(extra)):
            unknown.add(u)
            for k,n,v in unpack(raw):
                if k=='t':
                    edges[u].append(v)
                    waiting.add(v)
        extra=waiting-unknown-seen
    older=closure(old)
    assert len(older)>0
    def objects(trees):
        out=set()
        for k,raw in consume(git,sorted(trees)):
            for kind,name,oid in unpack(raw):
                if kind=='b':out.add(oid)
        return out
    old_files=objects(older)
    new_files=objects(strict-older)
    pre=old_files if older<=strict else objects(older&strict)
    union=named_files|new_files|pre
    for f,values in [('strict',union),('new',union-old_files),('old',old_files)]:
        (folder/(f+'.txt')).write_text(''.join(k+'\n' for k in sorted(values)))
    out=dict(branches=len(heads),directories=mark(seen),totals=dict(everything),depth=len(meta)-1,classification=dict(classes),
             matchingTrees=mark(strict_trees),matchingFiles=mark(named_files),treeClosure=mark(strict),previous=mark(older),
             files=mark(union),extraHistoricalTrees=mark(unknown),earlierFiles=mark(old_files),added=mark(union-old_files),notInStrict=mark(old_files-union),
             perLevel=meta)
    (folder/'forest.txt').write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
    return out
