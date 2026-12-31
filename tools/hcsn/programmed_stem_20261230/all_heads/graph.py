"""Tree closure in rounds. No blobs downloaded, symlinks and submodules never followed."""
from index import consume,unpack
from collections import Counter
import hashlib,json,gzip
import re
from pathlib import Path
TOPIC=re.compile(br'hcsn|hepta[-_ ]?(?:neuron|cell)|theta[-_ ]?(?:theory|memory)|parameter[-_ ]?field|weight[-_ ]?edit|direct[-_ ]?stem|continuous[-_ ]?spik',re.I)
def graph_round(git,root,want,number):
    import time
    folder=root/'scan-graph'
    folder.mkdir(exist_ok=True)
    prefix=folder/('%03d'%number)
    meta=prefix.with_suffix('.json')
    def suffix(s):return prefix.with_suffix(s)
    mark=hashlib.sha256()
    input_id=hashlib.sha256('\n'.join(want).encode()).hexdigest()
    if meta.is_file():
        old=json.loads(meta.read_bytes())
        assert old['frontier']==input_id
        return set(suffix('.children').read_text().splitlines()),old
    children=set()
    counts=Counter()
    total=0
    hits=Counter()
    with gzip.open(suffix('.tree.gz'),'wb',compresslevel=1) as tr,gzip.open(suffix('.hits.gz'),'wb',compresslevel=1) as fo:
        for parent,raw in consume(git,want,step=32):
            mark.update(bytes.fromhex(parent)+hashlib.sha256(raw).digest())
            total+=len(raw)
            for k,name,oid in unpack(raw):
                counts[k]+=1
                if k=='t':
                    children.add(oid)
                    tr.write((parent+' '+oid+' '+name.hex()+'\n').encode())
                if TOPIC.search(name):
                    hits[k]+=1
                    fo.write((parent+' '+k+' '+oid+' '+name.hex()+'\n').encode())
                    if b'hcsn' in name.lower():hits['strict_'+k]+=1
    summary=dict(level=number,trees=len(want),frontier=input_id,rootBytes=total,
                 digest=mark.hexdigest(),edges=dict(counts),matches=dict(hits),children=len(children))
    suffix('.children').write_text(''.join(k+'\n' for k in sorted(children)))
    meta.write_text(json.dumps(summary,sort_keys=True))
    return children,summary
def sweep(git,root,roots,ensure,limit=100000):
    frontier=set(roots)
    seen=set()
    level=0
    while frontier:
        keys=sorted(frontier)
        print('level',level,len(keys),flush=True)
        if len(keys)>limit:break
        if not (root/'scan-graph'/('%03d.json'%level)).exists():
            ensure(keys,700)
        children,stats=graph_round(git,root,keys,level)
        print(json.dumps(stats,separators=(',',':')),flush=True)
        seen.update(keys)
        frontier=children-seen
        level+=1
    print('seen',len(seen),'pending',len(frontier),flush=True)
