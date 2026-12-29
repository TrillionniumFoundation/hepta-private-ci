"""Compact positive Git tree witness for the two registry roots and test addition."""
from pathlib import Path
import json,sys,os,hashlib,zlib,base64
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from pair import tree,meta,index,sha,dump,need,CHANGED,CASE,NODE,TREES,B8,D0
def get(k):return json.loads((D/k).read_bytes())
def paths(files):
    keep={''}
    for k in files:
        parts=k.split('/')
        for n in range(1,len(parts)):keep.add('/'.join(parts[:n]))
    return keep
def proof(rows,keep):
    dirs={k:{}for k in keep}
    full={}
    for k,(mode,oid)in rows.items():
        d=full;parts=k.split('/')
        for name in parts[:-1]:d=d.setdefault(os.fsencode(name),{})
        d[os.fsencode(parts[-1])]=(mode,bytes.fromhex(oid))
    def reduce(d,here):
        for name,row in d.items():
            name=os.fsdecode(name);key=(here+'/'if here else '')+name
            if isinstance(row,dict):
                if key in keep:reduce(row,key)
                else:dirs[here][name]=['40000',tree(row).hex()]
            else:dirs[here][name]=[row[0],row[1].hex()]
    reduce(full,'')
    return dirs
def root(dirs,overrides):
    def rebuild(here):
        out={}
        for name,(mode,oid)in dirs[here].items():
            key=(here+'/'if here else '')+name
            need('/'not in name and name not in ('','.','..'),'name')
            if key in overrides:
                if overrides[key]is None:continue
                mode,oid=overrides[key]
            need(mode in ('100644','100755','120000','40000')and len(oid)==40,'row')
            out[os.fsencode(name)]=(mode,bytes.fromhex(oid))
        for key in dirs:
            if not key or key.rpartition('/')[0]!=here:continue
            name=os.fsencode(key.rsplit('/',1)[-1])
            need(name not in out,'duplicate')
            out[name]=('40000',rebuild(key))
        payload=b''.join(mode.encode()+b' '+name+b'\0'+oid for name,(mode,oid)in sorted(out.items(),key=lambda kv:kv[0]+(b'/'if kv[1][0]=='40000'else b'')))
        return hashlib.sha1(b'tree '+str(len(payload)).encode()+b'\0'+payload).digest()
    return rebuild('').hex()
def check(w):
    d=w['dirs'];source=get('pair.json')['sources'][1];m=get('v1-tree.json')
    need(w['script']==sha(Path(__file__).read_bytes()),'collector')
    need(set(d)==paths(set(source['files'])|set(CHANGED)),'visited directories')
    def at(k):
        p,_,name=k.rpartition('/');return d[p][name]
    need(all(at(k)[1]==v['blob']for k,v in source['files'].items()),'forty leaf IDs')
    need(all(at(k)[1]==v for k,v in CHANGED.items())and set(w['before'])==set(CHANGED),'data availability delta')
    need(root(d,{})==TREES[D0]and root(d,w['before'])==TREES[B8],'both trees')
    new={CASE:[at(CASE)[0],m['source']['blob']]}
    need(root(d,new)==m['summary']['tree'],'candidate tree')
    return dict(parent=TREES[D0],previous=TREES[B8],candidate=m['summary']['tree'],blobs=40,directories=len(d))
def capture(r):
    s1=r/'step104/archive-recover-publish/source';s2=r/'step118-tcx/source'
    a,b=index(s1),index(s2)
    need(a[0]['tree']==TREES[B8] and b[0]['tree']==TREES[D0],'bases')
    keep=paths(set(get('pair.json')['sources'][1]['files'])|set(CHANGED))
    v=dict(dirs=proof(b[1],keep),before={k:a[1].get(k)for k in CHANGED},script=sha(Path(__file__).read_bytes()))
    check(v)
    b=dump(v);print('WITNESS',sha(b),base64.b64encode(zlib.compress(b,9)).decode())
if __name__=='__main__':
    if len(sys.argv)==2:capture(Path(sys.argv[1]))
    else:print(check(get('witness.json')))
