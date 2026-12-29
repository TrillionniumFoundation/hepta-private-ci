"""Check an official synthetic vector or the supplied private payload plan."""
import hashlib
import json
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

def need(test):
    if not test:raise ValueError('mismatch')

def h(data):return hashlib.sha256(data).digest()
def u16(n):return n.to_bytes(2,'big')
def u32(n):return n.to_bytes(4,'big')
def u64(n):return n.to_bytes(8,'big')
def frame(d):return u32(len(d))+d

def cell(ctx,data):
    parts=[data[i:i+16384]for i in range(0,len(data),16384)]
    wire=b'TCM1'+ctx+u64(len(data))+h(data)+u32(16384)+u32(len(parts))
    wire+=b''.join(u32(len(p))+h(p) for p in parts)
    return dict(wire=wire,parts=parts,size=len(data),payload=h(data),id=h(b'trnm.cell-manifest.v1\0'+wire))

def pack(model,env,cells):
    rows=sorted(cells.values(),key=lambda c:c['id'])
    wire=b'TCV1'+frame(model)+frame(env)+u16(len(rows))+b''.join(frame(c['wire'])for c in rows)
    ids=[hashlib.sha512(b'TRNM/Cell/CompleteVersion/v1\0'+wire).hexdigest(),
         h(b'trnm.cell-model-release-root.v1\0'+model).hex(),
         h(b'trnm.cell-dependency-closure.v1\0'+env).hex()]
    return dict(wire=wire,cells=cells,ids=ids)

def public(ref):
    v=ref['vector']()
    need(h(bytes.fromhex(v['wire_hex'])).hex()=='cec5a9f5ec7e4120dd6d9e7c6426539848229b3e160b09d1593e27b2576d18bb')
    ctx=ref['ctx']
    envctx=ctx(bytes([5])*32)
    modctx=ctx(bytes.fromhex(v['environment_closure']))
    c={}
    for file,seed,context in [('libraries.bin',11,envctx),('runtime.bin',12,envctx),
                              ('base.bin',21,modctx),('tokenizer.json',22,modctx)]:
        c[file]=cell(context,bytes((seed+i%251)%256 for i in range(32769)))
        need(c[file]['wire']==ref['cell'](context,seed)['wire'])
    return dict(wire=bytes.fromhex(v['wire_hex']),cells=c,
                ids=[v[k]for k in ('commitment_sha512','model_root','environment_closure')])

def counters():
    return dict(manifests={},chunks={})

def exchange(exe,d,tag,plan,ids,mode,cache,parent=None):
    path=d/tag
    path.mkdir()
    out=path/'out'
    out.mkdir()
    pieces=path/'pieces'
    wire=path/'head.tcv1'
    wire.write_bytes(plan['wire'])
    pins=path/'owner'
    need(plan['ids']==ids)
    pins.write_text(' '.join(ids)+'\n')
    cells=plan['cells']
    m=cache['manifests'];p=cache['chunks']
    delta=[0,0,0];scans=total=0
    if mode=='fill':pieces.mkdir()
    else:need(mode=='read')
    for row in cells.values():
        k=row['id']
        if k not in m:
            need(mode=='fill');m[k]=len(row['wire']);delta[0]+=1
        for part in row['parts']:
            scans+=1;total+=len(part)
            code=h(part)
            if code not in p:
                need(mode=='fill')
                p[code]=len(part);delta[1]+=1;delta[2]+=len(part)
                (pieces/code.hex()).write_bytes(part)
    expect=[len(cells),scans,total,len(m),len(p),sum(m.values())+sum(p.values())+32*(len(m)+len(p)),*delta]
    args=[exe,pins,wire,pieces,d/'cache.db',out,mode]
    if parent is not None:args.append(d/parent/'head.tcv1')
    z=subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,timeout=40)
    if z.returncode:raise RuntimeError('bridge',z.returncode,z.stderr[:140])
    found=list(map(int,z.stdout.split()))
    need(found==expect)
    got={name:(out/row['id'].hex()).read_bytes() for name,row in cells.items()}
    need(len(list(out.iterdir()))==len(cells))
    for name,row in cells.items():need(got[name]==b''.join(row['parts']))
    return dict(tag=tag,mode=mode,counts=found,wire=len(plan['wire']),wire_sha=h(plan['wire']).hex(),
                restored={k:h(body).hex()for k,body in got.items()}),got

def main():
    ref=runpy.run_path(sys.argv[1])
    plan=public(ref)
    with tempfile.TemporaryDirectory()as tmp:
        d=Path(tmp);cache=counters()
        rows=[exchange(sys.argv[2],d,tag,plan,plan['ids'],mode,cache)[0]
              for tag,mode in [('A','fill'),('B','read')]]
    need(not d.exists())
    print(json.dumps(rows,sort_keys=True,indent=2))

if __name__=='__main__':main()
