"""Development-only checks. Reads the retained training panels, never dev or test."""
from pathlib import Path
import sys,json
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from openpi_grid import sha,spans,need,norm
from openpi_score import shape,core
from openpi_param import read
from openpi_model import run
def train(root):
    manifest=json.loads((HERE/'train_manifest.json').read_bytes())
    for n,meta in manifest['parts'].items():
        b=(root/n).read_bytes()
        need(sha(b)==meta['sha256'],'source')
        for line in b.splitlines():
            p=json.loads(line)
            yield n.split('_')[0],p
def one(p,model,arm,bar=0,limit=3,check=True):
    names=p['participants']
    v=spans(p['sentence_texts'])
    idx={n:i for i,n in enumerate(names)}
    need(names==list(v),'projection')
    y,counts=run(p['sentence_texts'],model,arm,bar,limit)
    if check:shape(p,list(v.values()),y,True)
    s=Counter(pages=1,steps=len(p['sentence_texts']),targets=0,emitted=0,visible=0,subjects=0,exact=0,hit=0,r1=0,r5=0,state=0,text=0,voltage=sum(counts.values()))
    for t,labels in enumerate(p['locations'],1):
        event={names[i]:z for i,z in y['events'][t-1]}
        s.update(targets=len(labels),emitted=len(event))
        for a,options in labels.items():
            if a not in v or v[a]>t:continue
            s['visible']+=1
            j=idx[a]
            rank=y['rank'][j][t-1]
            state=y['state'][j][t]
            gold={loc for before,loc in options}
            canonical=set(map(core,gold))
            s['r5']+=any(core(k)in canonical for k in rank)
            s['r1']+=bool(rank)and core(rank[0])in canonical
            s['state']+=core(state)in canonical
            s['text']+=state in gold
            s['subjects']+=a in event
            s['hit']+=core(event.get(a,''))in canonical
            s['exact']+=event.get(a,'')in gold
    return s
def summary(root,bank,arm,bar=0,limit=3):
    r={'total':Counter()}
    for topic,p in train(root):
        m=one(p,bank,arm,bar,limit)
        r.setdefault(topic,Counter()).update(m);r['total'].update(m)
    for k,s in r.items():
        s['F1']=2*s['hit']/(s['targets']+s['emitted'])
    return r
if __name__=='__main__':
    print(json.dumps(summary(Path(sys.argv[1]),read(json.loads((HERE/sys.argv[2]).read_bytes())),sys.argv[3],*map(int,sys.argv[4:])),sort_keys=True,indent=1))
