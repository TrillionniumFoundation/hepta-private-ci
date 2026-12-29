"""Check frame bytes against both providers' output and frozen inputs."""
import json,runpy
from pathlib import Path
D=Path(__file__).resolve().parent
read=lambda f:json.loads((D/f).read_bytes())
src=runpy.run_path(str(D/'model.py'))
need,h=src['need'],src['sha']
d,X,w=src['sources']()
req=read('requests.json')
need(req['features']==list(map(list,X)),'feature bytes')
t=read('transfer.json')
actual={}
calls=set()
for i,host in enumerate(['desktop','rog']):
    root=t[f's128seed{i}']
    need(root['host']==host and root['exit']==0,'store')
    expected={k:int(n)for k,n in (row.split()for row in root['output'].splitlines() if len(row)>62)}
    seen={}
    for k in ['m','h','l']:
        tag=f's128{k}{i}'
        r=read(tag+'.json');p=t[tag]
        need(r['host']==p['host']==host and r['job_id']==p['job_id'] and r['code']==p['exit']==0 and p['state']=='succeeded','result')
        calls.add(r['job_id'])
        need(r['frames']==[s.split()[1:] for s in p['output'].splitlines()if s.startswith('frame ')],'raw frames')
        for a,b in r['frames']:
            q,f=bytes.fromhex(a),bytes.fromhex(b)
            data=f[4:];oid=h(data)
            need(q==b'GET1'+bytes.fromhex(oid)and int.from_bytes(f[:4],'big')==len(data),'framing')
            need(oid not in actual,'unique')
            seen[oid]=len(data)
            actual[oid]=(i,k,len(q)+len(f))
    need(seen==expected,'inventory')
need(len(calls)==6 and len(actual)==9,'coverage')
summary=[]
for i,b in enumerate(w):
    materials=src['matrix_parts'](b,int(i>0),[13,16])
    need(req['roots'][i]==h(materials[0]),'root')
    rows=[actual[h(p)]for p in materials]
    need(rows==[(i%2,'m',150),(i%2,'h',1293),(1-i%2,'l',330)],'locations')
    summary.append(dict(model=h(b),first=1443,supplement=330))
need([x['held']for x in read('prefix.json')]==[92,0,0],'historical')
print(json.dumps(dict(versions=summary,provider_jobs=len(calls),objects=len(actual),frame_bytes=sum(k[2]for k in actual.values())),indent=2,sort_keys=True))
