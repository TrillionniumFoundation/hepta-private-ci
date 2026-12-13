from pathlib import Path
import json,sys,hashlib,tempfile
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'transfer'))
from data import Tool,key,load,check
from native import build
def prepare(d,out):
    check(d);docs,rows,stat=load(d,'wiki','test');tool=Tool(docs)
    corpus=[docs[s] for s in tool.idx]
    pick=sorted([t for t in rows if len(t[3])>=4],key=lambda t:key('blind10/'+t[0]))[:96]
    assert len(pick)==96
    preview=[];cards=[];ledger=[]
    for i,(_,q,group,pool,truth) in enumerate(pick,1):
        x,order=tool.cheap(q,pool);choices=sorted(order[:4],key=lambda j:key(str(i)+'-'+str(j)))
        preview.append([i,q,corpus[order[0]]])
        cards.append([i,q,*[corpus[c]for c in choices]])
        target={tool.idx[k]for k in truth}
        ledger.append([i,int(group[1:]),x[0],choices.index(order[0]),*[int(k in target)for k in choices]])
    for j,pack in enumerate([preview,cards]):
        with (out/('raw'+str(j))).open('w')as f:
            for r in pack:f.write(json.dumps(r,ensure_ascii=False)+'\n')
    with (out/'key.csv').open('w')as f:
        for r in ledger:f.write(','.join(map(str,r))+'\n')
    ids=[]
    with tempfile.TemporaryDirectory()as t:
        _,g=build(Path(t));buy=g['buy']
        for s in range(0,len(ledger),12):
            block=ledger[s:s+12];cut=sorted(t[2]for t in block)[3]
            choose=[t[0]for t in block if buy(t[2],cut)]
            choose.extend([t[0]for t in block if t[2]==cut][:4-len(choose)])
            assert sorted(choose)==sorted(t[0]for t in sorted(block,key=lambda t:t[2])[:4])
            ids+=sorted(choose)
    (out/'hia.ids').write_text(' '.join(map(str,ids))+'\n')
if __name__=='__main__':prepare(Path(sys.argv[1]),Path(sys.argv[2]))
