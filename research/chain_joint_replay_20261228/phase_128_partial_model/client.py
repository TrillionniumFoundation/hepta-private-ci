"""Read-only GET1 client. The staged test directory contains no labels or raw weights."""
import json,hashlib,struct,runpy,sys,os
from pathlib import Path
D=Path(__file__).resolve().parent
lib=runpy.run_path(str(D/'peer.py'))
need,h,reply,unpack,infer,put=[lib[k]for k in ('need','h','response','open_piece','infer','put')]
a=json.loads((D/'requests.json').read_bytes())
X=a['features']
roots=[bytes.fromhex(t)for t in a['roots']]
need(len(X)==271 and len(set(roots))==len(roots)==3,'window')
def fetch(kind,i,digest):
    host_id=(i%2)^int(kind=='l')
    obj=json.loads((D/f's128{kind}{host_id}.json').read_bytes())
    need(obj['code']==0 and obj['host']==['desktop','rog'][host_id],'source')
    req=b'GET1'+digest
    [ans]=[bytes.fromhex(r) for q,r in obj['frames'] if bytes.fromhex(q)==req]
    payload=reply(req,ans)
    return payload,len(req)+len(ans)
def fields(head,i):
    need(len(head)==110 and h(head)==roots[i],'manifest root')
    tag,layout,count,width=struct.unpack('<4sBBH',head[:8])
    need((tag,layout,count,width)==(b'I16S',int(i!=0),2,257),'format')
    p=[struct.unpack('<BH32s',head[j:j+35]) for j in [40,75]]
    need([(x,y)for x,y,_ in p]==[(13,1253),(3,290)],'cuts')
    return layout,head[8:40],p
def score(weights,layout,budget):
    choices=[infer((weights,layout,budget),x)for x in X]
    return bytes(c if c!=None else 255 for c in choices)
def high(i):
    head,a=fetch('m',i,roots[i])
    layout,key,p=fields(head,i)
    data,b=fetch('h',i,p[0][2])
    weights=[8*v-32768 for v in unpack(data,1253,13,p[0][2])]
    decisions=score(weights,layout,7)
    return (dict(version=i,root=roots[i].hex(),cost=a+b,held=decisions.count(255),resolved=len(X)-decisions.count(255),
            first_gap=decisions.find(bytes([255])),choices=h(decisions).hex(),suffix=(b'GET1'+p[1][2]).hex()),decisions)
def high_only():
    need(not list(D.glob('s128l*.json')),'first reads only')
    return [high(i)[0]for i in range(3)]
if __name__=='__main__' and sys.argv[1:] == ['prefix']:
    print(json.dumps(high_only(),sort_keys=True,indent=2))
