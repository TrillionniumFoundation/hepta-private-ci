"""Recompute six Git tree paths and a matched physical source subset using only Python."""
from pathlib import Path
import json,hashlib,sys
d=Path(__file__).resolve().parent
def ck(ok,label):
    if not ok:raise ValueError(label)
def tree(rows):
    def entry(row):
        m,n,h=row
        ck(m in ('100644','100755','040000','120000','160000') and '/'not in n and n and len(h)==40,'git entry')
        return m.lstrip('0').encode()+b' '+n.encode()+bytes(1)+bytes.fromhex(h)
    ck(len(rows)==len({r[1]for r in rows}),'tree names')
    data=b''.join(entry(row)for row in sorted(rows,key=lambda x:(x[1]+('/'if x[0]=='040000'else '')).encode()))
    return hashlib.sha1(b'tree '+str(len(data)).encode()+bytes(1)+data).hexdigest()
def reduce_tree(files):
    dirs={};rows=[]
    for path,v in files.items():
        k,sep,tail=path.partition('/')
        if sep:dirs.setdefault(k,{})[tail]=v
        else:rows.append((v[0],k,v[1]))
    return tree(rows+[('040000',k,reduce_tree(m))for k,m in dirs.items()])
expected={"878b8f9bbdd03b642ff9745283126232fa83210e":"e8c27b7b1dc739044b3caece4ee346994e826513","00c9be7e1f92415f6c8d7b52ccc6c1e1252b4f5c":"e75409a79b55acffb4a25b89f5b3a9bf3a248f97","23df6c2f4dd36052c767390dbe6e566ee7005c36":"c9545dcf488403f5c1b5177703973a0a122046d8","4596a61b45f5d7939eceb409ac22701455bed3dc":"15ace45f64b5473bf3adcfa4fadc426062ee2c63","660e56ddb933c9a30740599d86ea932d07dc6f5e":"2cf04cbc100c84c59eb8c834532816dcbf116673","b1caebb1cd19d7fc6e841bff9b1c29571df25829":"29e7c65a8af73df2c650b40e7e0eba790b6f8b39"}
a=json.loads((d/'git.json').read_bytes())
nodes=a['nodes']
for root,rows in nodes.items():ck(tree(rows)==root,root)
def at(sha,name,m='040000'):
    t=[h for mode,n,h in nodes[sha]if n==name and mode==m]
    ck(len(t)==1,name)
    return t[0]
ck(set(expected)==set(a['meta']),'commits')
b=(d/'physical.json').read_bytes()
ck(hashlib.sha256(b).hexdigest()=='b6090033a3cdb2861b67776f9a7e3ed8362a67827b687ab611026cfa813aaab8','physical')
files=json.loads(b)
ck(len(files)==153 and sum(t[2]for t in files.values())==3728394,'totals')
names=['trnm-crypto-primitives','trnm-protocol','trnm-release-bundle']
seen=set()
ids={}
for k in names:
    prefix='trillionnium/crates/'+k+'/'
    group={n[len(prefix):]:row for n,row in files.items() if n.startswith(prefix)}
    ids[k]=reduce_tree(group)
    seen.update(prefix+n for n in group)
outside={'trillionnium/Cargo.toml','trillionnium/Cargo.lock','config/pon/work-profile-v1.json'}
ck(seen|outside==set(files),'scope')
verdict={}
for commit,root in expected.items():
    m=a['meta'][commit]
    tr=at(root,'trillionnium')
    cr=at(tr,'crates')
    cfg=at(root,'config')
    pon=at(cfg,'pon')
    ck(all(m[k]==v for k,v in dict(commit=commit,root=root,trillionnium=tr,crates=cr,config=cfg,pon=pon).items()),'ancestor')
    ck(m['manifests']==[[f,at(tr,f,'100644')]for f in ('Cargo.lock','Cargo.toml')],'manifest')
    ck(m['deps']==[[n,'040000',at(cr,n)]for n in names],'crate')
    for path in outside:
        h=at(pon if path.startswith('config/')else tr,path.split('/')[-1],'100644')
        ck(h==files[path][1],path)
        if path.startswith('config/'):ck(h==m['work-profile-v1.json'],'profile')
    diff=[k for k in names if ids[k]!=at(cr,k)]
    ck(diff==(['trnm-crypto-primitives'] if commit.startswith('660e56dd')else []),'version')
    verdict[commit]=diff
print(json.dumps(dict(commits=verdict,trees=len(nodes),files=len(files),bytes=sum(t[2]for t in files.values()),crates=ids),sort_keys=True))
