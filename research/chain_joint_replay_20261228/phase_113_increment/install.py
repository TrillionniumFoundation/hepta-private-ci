"""Replay one update with a pinned reader across installation and a cold reader after."""
import os, json, struct, hashlib, sys, tempfile, subprocess, importlib.util
from pathlib import Path
D=Path(__file__).resolve().parent
def module(name):
    s=importlib.util.spec_from_file_location(name,D/(name+'.py'))
    m=importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m
peer=module('peer')
need=peer.need
h=peer.h
codec=module('codec')
def get(rec,k,key):
    f=rec['frames'][k]
    q,r=map(bytes.fromhex,f)
    need(rec['code']==0 and q==b'GET1'+key,'frame key')
    return peer.response(q,r),len(q)+len(r)
def active(p):
    ref=(p/'CURRENT').read_bytes()
    need(len(ref)==32,'pointer')
    return ref
def content(p,ref):
    data=(p/ref.hex()).read_bytes()
    need(len(data)==1542 and h(data)==ref,'stored object')
    return data
def select(p,ref):
    content(p,ref)
    with (p/'select.new').open('xb')as f:
        f.write(ref)
        f.flush()
        os.fsync(f.fileno())
    os.replace(p/'select.new',p/'CURRENT')
    fd=os.open(p,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def reader(p):
    root=active(p)
    print(root.hex(),flush=True)
    need(sys.stdin.readline()=='go\n','barrier')
    print(h(content(p,root)).hex(),h(content(p,active(p))).hex(),flush=True)
def locked(p,old,new,apply):
    args=[sys.executable,'-IBO' if not __debug__ else '-IB',__file__,'read',str(p)]
    with subprocess.Popen(args,text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as t:
        try:
            need(t.stdout.readline().strip()==old.hex(),'pin old')
            apply()
            r,_=t.communicate('go\n',timeout=10)
            need(t.returncode==0 and r.split()==[old.hex(),new.hex()],'retained/current')
        finally:
            if t.poll() is None:t.kill()
    result=subprocess.run(args,text=True,input='go\n',capture_output=True,timeout=10,check=True)
    need(result.stdout.split()==[new.hex()]*3,'cold read')
    return [old.hex(),new.hex(),new.hex()]
def stage(p,record,data,src,dst):
    need(active(p)==src and not (p/dst.hex()).exists(),'fresh')
    fresh=codec.rebuild(record,content(p,src),data)
    need(h(fresh)==dst,'expected version')
    peer.put(p,fresh)
    need(active(p)==src,'before commit')
    select(p,dst)
def main(i):
    route=json.loads((D/'routes.json').read_bytes())[i]
    src,dst,root=map(bytes.fromhex,[route[k] for k in ('source','target','root')])
    a,b=[json.loads((D/('s113'+part+str(i)+'.json')).read_bytes())for part in ('old','patch')]
    need([a['host'],b['host']]==[['desktop','rog'],['rog','desktop']][i] and len(a['frames'])==2 and len(b['frames'])==1,'split')
    old,baseline=get(a,0,src)
    m,cost1=get(a,1,root)
    need(m[10:42]==src and m[42:74]==dst and m[4:6]==bytes([1,1]),'direction')
    patch,cost2=get(b,0,m[74:])
    with tempfile.TemporaryDirectory()as tmp:
        p=Path(tmp)
        peer.put(p,old)
        select(p,src)
        install=locked(p,src,dst,lambda:stage(p,m,patch,src,dst))
        back=locked(p,dst,src,lambda:select(p,src))
        need(content(p,src)==old and h(content(p,dst))==dst,'independent files')
    return dict(old=src.hex(),target=dst.hex(),install=install,rollback=back,root=root.hex(),
                source_frame=baseline,descriptor_frame=cost1,patch_frame=cost2,transfer=cost1+cost2)
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='read':reader(Path(sys.argv[2]))
    else:print(json.dumps(main(int(sys.argv[1])),sort_keys=True))
