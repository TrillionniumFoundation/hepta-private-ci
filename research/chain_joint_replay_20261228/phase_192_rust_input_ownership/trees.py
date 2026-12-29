"""Offline reconstruction of four Git tree IDs, the overlay directions and the exact Rust overlap."""
from pathlib import Path,PurePosixPath as P
from collections import Counter
import json,base64,zlib,hashlib,re,subprocess,sys,tempfile
D=Path(__file__).resolve().parent
BASE=('6f9c1d5adba582098378573a56cee66a112c15ec','a631a7f6830d77f69c54febe7145b5ed51d3e1d8')
MAIN=('9a3a840ad20dd0a01a04486b4610028d36660c72','f61fc3b553db921124fd7668f30d43896c113a07')
PRIVATE=('56244dc2c8df14c08186163c7ff6854e6d2eaa86','042d1f5d74e785ae20323d7aff9e69cbff641935')
JOINT=('8838165a075d923103098eff8438a61e64bfbfdd','15075b208bc4e39fe034aced83775f62954987c5')
LIB='codex-rs/hepta-agentd/src/lib.rs'
RESOLVED=('100644','a030fbd7eca57d8811893690300a385af9bc251a')
LOCKS={'MODULE.bazel.lock':'8e79248692971fec2e3f1bf04b70110286eaf17cc3a64537361bdae4ac47fd71',
       'codex-rs/Cargo.lock':'73bf08bad9cbc84754a5b67d11fc85128ddb7161a859f33d3148cc4f85df82d0'}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def read(n):return (D/n).read_bytes()
def data(n):return json.loads(read(n+'.json'))
def sha(b):return hashlib.sha256(b).hexdigest()
def oid(s):return isinstance(s,str)and re.fullmatch('[a-f0-9]{40}',s)is not None
def unpack(n,sig):
    raw=read(n+'.zb64');need(raw.endswith(b'\n'),'base64 newline')
    b=zlib.decompress(base64.b64decode(raw[:-1],validate=True));need(sha(b)==sig,n+' payload')
    need(b'/home/'not in b and b'/Users/'not in b,'relative paths')
    return json.loads(b)
def obj(tag,b):
    return hashlib.sha1(tag.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def unit(k):return bool(k)and k not in ('.','..')and '/'not in k and '\0'not in k
def path_ok(k):return type(k)is str and all(unit(p)for p in k.split('/'))
def tree(entries):
    # A directory name sorts as if it had a trailing slash; the slash is not serialized.
    pieces={}
    for k,(mode,h)in entries.items():
        need(unit(k)and mode in ('40000','100644','100755','120000')and oid(h),'tree entry')
        s=k.encode()
        pieces[s+(b'/' if mode=='40000'else b'')]=mode.encode()+b' '+s+b'\0'+bytes.fromhex(h)
    return obj('tree',b''.join(pieces[k]for k in sorted(pieces)))
def lookup(nodes,file):return nodes[str(P(file).parent)].get(P(file).name)
def rewrite(nodes,edits,verify_links=False):
    out={k:v.copy()for k,v in nodes.items()}
    for f,new in edits.items():
        p=P(f);d=out[str(p.parent)]
        need(path_ok(f),'relative edited path')
        if new is None:
            need(d.get(p.name,[None])[0]in ('100644','100755'),'restore absent leaf')
            del d[p.name]
        else:
            need(new[0]in ('100644','100755')and oid(new[1]),'regular blob edit')
            d[p.name]=list(new)
    for folder in sorted(out,key=lambda t:-len(P(t).parts)):
        record=out[folder];h=tree(record)
        if folder=='.':return h,out
        p=P(folder);parent=out[str(p.parent)];before=parent.get(p.name)
        if verify_links:need(before==(['40000',h]if record else None),'subtree link '+folder)
        if record:parent[p.name]=['40000',h]
        else:parent.pop(p.name,None)
    raise RuntimeError('missing top directory')
def front():
    return unpack('frontier','7f1db19522193246c7a2e2cdadfc59417d20cb82d1c57e1b9a25622d8d205e1e')
def direction(i):
    a=data('direction'+str(i));src,dest,n,m,edits=(PRIVATE,MAIN,18,55,(96,12))if i==0 else(MAIN,PRIVATE,55,18,(49,48))
    need((a['u'],a['v'],a['merge'])==(src[0],dest[0],BASE[0])and a['status']=='diverged','endpoints')
    need(a['total']==a['ahead']==n==len(a['tips'])and a['behind']==m and tuple(a['tips'][-1])==dest,'compare orientation')
    need(all(oid(c)and oid(t) for c,t in a['tips'])and len({c for c,t in a['tips']})==n,'commit identifiers')
    files=a['files'];out={q['filename']:['100644',q['sha']]for q in files}
    need(len(out)==len(files)and all(path_ok(k)and oid(h)for k,(_,h)in out.items()),'unique changed paths')
    need(Counter(q['status']for q in files)==dict(zip(('added','modified'),edits)),'file counts')
    prior=data('precursor')
    need(all((q['status']=='modified')==(q['filename']in prior)for q in files),'prior coverage')
    return out
def verify_overlay(nodes,prior,m,p):
    intended={str(d)for f in set(m)|set(p)for d in P(f).parents}
    need(set(nodes)==intended and len(nodes)==47 and sum(map(len,nodes.values()))==1513,'frontier coverage')
    need(len(m)==108 and len(p)==97 and set(m)&set(p)=={LIB},'one overlap')
    need(len(prior)==59 and set(prior)<=set(m)|set(p),'preimages')
    need(all(lookup(nodes,f)==q for f,q in (m|p|{LIB:list(RESOLVED)}).items()),'joined leaves')
    actual,_=rewrite(nodes,{},True);need(actual==JOINT[1],'joint root')
    preimage={name:prior.get(name)for name in m|p}
    root,origin=rewrite(nodes,preimage);need(root==BASE[1],'base root')
    for f in m|p:need(lookup(origin,f)==preimage[f],'base entries')
    left,main=rewrite(origin,m);right,private=rewrite(origin,p)
    need((left,right)==(MAIN[1],PRIVATE[1]),'both reference roots')
    for src,changes in [(main,p),(private,m)]:
        effective=changes|{LIB:list(RESOLVED)}
        need(all(lookup(src,f)!=q for f,q in effective.items()),'all overlay leaves change')
        result,rebuilt=rewrite(src,effective)
        need(result==JOINT[1]and rebuilt==nodes,'same final directory entries')
    for drop,retained,target in [(m,p,private),(p,m,main)]:
        delta={k:preimage[k]for k in drop};delta[LIB]=retained[LIB]
        need(rewrite(nodes,delta)[1]==target,'independent reverse overlay')
    return dict(base=root,main=left,private=right,joint=actual)
def merge_test(m,p):
    rust=unpack('rust','e5ca5bbbe1bbd1964303db5258a0dc870dfa28fd62ce5ef8327dfcfeb1382449')
    base=data('base');meta=data('delta-meta');result=data('merge')
    need([base['commit'],base['root']]==list(BASE) and base['lib']==data('precursor')[LIB][1],'base')
    need(len(meta)==len(m)and {q['path']:[q['mode'],q['sha']]for q in meta}==m,'main delta metadata')
    need(len(rust)==11 and set(rust)=={h for f,(mode,h)in m.items()if f.endswith('.rs')}|{base['lib'],p[LIB][1]},'Rust sources')
    for k,v in rust.items():need(obj('blob',v.encode())==k,'source hash')
    for row in meta:
        if row['path'].endswith('.rs'):need(len(rust[row['sha']].encode())==row['size'],'Rust sizes')
    need(obj('blob',read('combined.rs'))==result['combined']==RESOLVED[1],'resolved blob')
    with tempfile.TemporaryDirectory()as x:
        dest=Path(x);(dest/'blobs').mkdir()
        for n in ['direction0.json','direction1.json','base.json','combined.rs']:(dest/n).write_bytes(read(n))
        for h,body in rust.items():(dest/'blobs'/(h+'.rs')).write_bytes(body.encode())
        cmd=[sys.executable,'-IBO'if sys.flags.optimize else'-IB',str(D/'integrate.py')]
        child=subprocess.run(cmd,cwd=dest,capture_output=True,timeout=20)
        need(child.returncode==0 and child.stdout==read('merge.json')and not child.stderr,'exact merge replay')
    base_lines=rust[base['lib']].splitlines(True);joined=read('combined.rs').decode().splitlines(True)
    main_lines=rust[m[LIB][1]].splitlines(True);private_lines=rust[p[LIB][1]].splitlines(True)
    exports=[]
    for left,right,kind,count in [(main_lines,private_lines,'research_joint_portfolio',8),(private_lines,main_lines,'retained_selection',5)]:
        added=[line for line in left if line not in base_lines]
        need(len(added)==count+1 and added[0]=='mod '+kind+';\n','declarations')
        need(all(x.startswith('pub use '+kind+'::')and x.endswith(';\n')for x in added[1:]),'exports')
        recovered=[v for v in joined if v not in added]
        if kind=='retained_selection':
            # On main the eight exports followed the module. The joint blob groups both sets of exports.
            moved=[v for v in joined if v.startswith('pub use research_joint_portfolio::')]
            need(len(moved)==8 and joined[74:82]==moved and right[53:61]==moved,'export locations')
            recovered=[v for v in recovered if v not in moved]
            need(recovered[52]=='mod research_joint_portfolio;\n','anchor')
            recovered[53:53]=moved
        need(recovered==right,'exact parent file recovery')
        need(all(joined.count(v)==1 for v in added),'no repeated exports')
        exports.extend(v.strip()for v in added[1:])
    return exports
def verify():
    m,p=direction(0),direction(1);nodes=front()
    roots=verify_overlay(nodes,data('precursor'),m,p)
    published=data('join151-published');identity=data('joined')
    need(identity==dict(main=MAIN[0],private=PRIVATE[0],root=JOINT[1],lib=RESOLVED[1]),'integrated input')
    need(published['parent']==MAIN[0]and published['ancestor']==MAIN[1]and published['tree']==JOINT[1],'publication parent')
    need(published['dest']==published['after']==JOINT[0]and published['branch']=='feature/hepta-joint-main-9a3a-ce49','published branch')
    need(published['files']==[[k,RESOLVED[1] if k==LIB else h]for k,(_,h)in p.items()],'97 published files')
    exports=merge_test(m,p)
    return dict(roots=roots,private_paths=97,main_paths=108,distinct=204,overlap=LIB,exports=exports,
      target=JOINT[0],directories=len(nodes),entries=sum(map(len,nodes.values())),production_activation=False)
if __name__=='__main__':print(json.dumps(verify(),sort_keys=True,indent=1))
