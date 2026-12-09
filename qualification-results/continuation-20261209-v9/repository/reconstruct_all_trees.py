"""Rebuild every named Git tree from its entries and compare to the commit's root tree."""
import collections,hashlib,json,pathlib
from pathlib import Path
p=Path('/mnt/data/hepta-main-complete-audit-20261209')
rows=[r.split('\t',4) for r in (p/'FULL-TREE.tsv').read_text().splitlines()]
src={r[-1]:r for r in rows};children=collections.defaultdict(list)
for mode,kind,oid,size,path in rows:
    parent,_,name=path.rpartition('/')
    children[parent].append((name.encode(),mode,kind,oid))
def git(typ,b):return hashlib.sha1(typ.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
results={}
for folder,entries in sorted(children.items(),key=lambda r:-r[0].count('/')):
    fields=[]
    for name,mode,kind,oid in sorted(entries,key=lambda r:r[0]+(b'/' if r[2]=='tree' else b'')):
        fields.append(mode.lstrip('0').encode()+b' '+name+b'\0'+bytes.fromhex(oid))
    calculated=git('tree',b''.join(fields));expected=src[folder][2] if folder else '33e293f02f9cceb339ffeb8aea77832d1cd924f5'
    assert calculated==expected,(folder,calculated,expected)
    results[folder]=calculated
blobs=[r for r in rows if r[1]=='blob'];oidnames=collections.defaultdict(list)
for mode,kind,oid,size,path in blobs:oidnames[oid].append(path)
data=dict(commit='494689d10dde0883f9140b9ed6c42f1c97833fac',root_tree=results[''],git_trees_including_root=len(results),files=len(blobs),unique_blobs=len(oidnames),bytes_counting_paths=sum(int(r[3]) for r in blobs),bytes_counting_distinct_blobs=sum(int(src[paths[0]][3]) for paths in oidnames.values()),nonregular=[r for r in blobs if r[0] not in ('100644','100755')],inventory_sha256=hashlib.sha256((p/'FULL-TREE.tsv').read_bytes()).hexdigest())
(p/'TREE-RECONSTRUCTION.json').write_text(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
print(json.dumps({k:v if k!='nonregular' else len(v) for k,v in data.items()}))

