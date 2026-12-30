"""Read locked prior results and permitted source fields. No recorded text leaves the process."""
import json,hashlib,sys
from pathlib import Path
from collections import Counter,defaultdict
from dataclasses import dataclass

PINS={'base':'f82091cbb668cef8f2537f79f1768af1840184450b347ff8c344336090ddc71e',
      'wide':'fbf1ab9e5243e52da429f7636990096ae0b5f8fbf60f1d4d3a4bf0c9214cd6ea',
      'seal':'6772a26da57ed22b75acdf1f8d58bee5cf8b4ce32913609958cf7c74d4323e9a',
      'old':'ac0462f0dfb0a44871668ffd345d02e580a1243f82338fbffd94ccb02c477f61',
      'new':'f2de46551c1fec0cad5f99fa4a37f66dcc61dfbaba1c507eb81e886976a180e3'}
def chk(v,k):
    if not v:raise ValueError(k)
def sha(b):return hashlib.sha256(b).hexdigest()
def frozen(p,k):
    b=p.read_bytes()
    chk(sha(b)==PINS[k],'identity')
    return b
def graph(items):
    d={}
    for item in items:
        for x,p,y in item['orig']['triples']:
            chk(d.setdefault((x,p),y)==y,'nonfunctional graph')
    return d
def task(t):return (t[0],tuple(t[1])) if t else None

@dataclass(frozen=True)
class Row:
    world:int
    arm:str
    parsed:object
    old:object
    new:object

def load(base,wide,old,new,scripts):
    seal=json.loads(frozen(old/'seal.json','seal'))
    chk(seal['source']==PINS['base'] and seal['predictions']==PINS['old'],'pins')
    chk({k:sha((scripts/k).read_bytes()) for k in seal['scripts']}==seal['scripts'],'source')
    a=json.loads(frozen(base,'base'))
    a.sort(key=lambda c:sha(('hepta-mquake-v1:'+str(c['case_id'])).encode()))
    chk(len(a)==3000 and len(set(t['case_id'] for t in a))==3000,'base cases')
    d=graph(a);u=graph(json.loads(frozen(wide,'wide')))
    chk(len(d)==3784 and len(u)==9136 and d.items()<=u.items(),'inclusion')
    one=frozen(old/'predictions.jsonl','old').splitlines()
    two=frozen(new/'answers.jsonl','new').splitlines()
    rows=[];E={}
    for i,(item,f,g) in enumerate(zip(a[600:],one,two,strict=True)):
        f=json.loads(f);g=json.loads(g)
        action={}
        for (x,p,y),z in zip(item['orig']['edit_triples'],item['requested_rewrite'],strict=True):
            chk(z['relation_id']==p and z['target_new']['id']==y,'edit')
            chk(action.setdefault((x,p),y)==y,'conflict')
        E[i]=action
        ctrl=item['orig']['triples']
        q=ctrl[0][0],tuple(k for x,k,y in ctrl)
        rows.append(Row(i,'structured',q,f['structured'][2][0],g['structured'][2][0]))
        for v,w in zip(f['english'],g['english'],strict=True):
            chk(v['parse']==w['parse'],'reparse')
            rows.append(Row(i,'english',task(v['parse']),v['votes'][2][0],w['votes'][2][0]))
    chk(len(rows)==9600 and sum(map(len,E.values()))==4925,'coverage')
    return a,d,u,E,rows

def walk(d,e,q):
    if q is None:return None
    x,path=q
    cells=[]
    for j,p in enumerate(path):
        k=x,p
        y=e.get(k,d.get(k))
        if y is None:return None,tuple(cells),k,path[j+1:]
        cells.append(k)
        x=y
    return x,tuple(cells),None,()

def rows_for(rows,tag):return [r for r in rows if r.arm==tag and r.parsed]
