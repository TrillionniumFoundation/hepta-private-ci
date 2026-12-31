"""Post hoc supplement; never imports a key or a generator. Does not modify frozen predictions.
Only unknown, unsegmented and originally unproposed spans may receive an ephemeral word row.
"""
from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pizza_sem_train import ROOT,read,write,sha,data,INPUT,PLAN
from pizza_sem_forward import FIT
import pizza_sem_guard as g
import pizza_panel_control as c
SEAL='930d3d01ffbc789d0dd9e3c7c438ddb4fccd341ca29dfd81a02c59da53feda98'
def groups(hist):
    return [{k:g.learn([x for x in h if hashlib.sha256(x.encode()).digest()[0]%2==i])for k,h in hist.items()}for i in (0,1)]
def enhance(d,deps):
    meta=read(d/'pizza_sem_input.json',INPUT);snapshot=read(d/'pizza_sem_books.json',FIT);seal=read(d/'pizza_sem_seal.json',SEAL)
    pred=read(d/'output/forecast.json',seal['forecasts'])
    books=read(d/'output/books.json',snapshot['pinned'])
    items=read(d/'blind/utterance.json',meta['messages'])
    source=read(d/'blind/origin.json',meta['source'])
    histories={k:read(d/'blind'/(k+'.json'),v)for k,v in meta['histories'].items()}
    splits=groups(histories)
    engine=c.h.Engine(deps)
    W=c.s.weights()
    lex=c.ports()['edited'][1]
    unedited=c.ports()['parent'][1]
    out={}
    for name in ('trusted','split','split_without_anchors','mixed50','swapped'):
        rows=[];snapshots=[];supported=[]
        for i,(item,src)in enumerate(zip(items,source)):
            raw=pred['proposals']['edited'][i]
            try:t,w=c.validate(item)
            except ValueError:
                rows.append(None);snapshots.append(None);supported.append(0);continue
            role=pred['witness'][dict(mixed50='50',swapped='swapped').get(name,'robust')][i]
            if name.startswith('split'):
                if any(g.witness(book[src],item)!=role for book in splits):role=0
            if name=='split_without_anchors'and g.static(item):role=0
            original=lex.encode(t)
            row=original.copy();saved=None
            if not raw and role:
                # Do not override existing lexical addresses or change segmentation.
                for j,(e,p)in enumerate(row):
                    if p==(w,)and e==0 and c.a.candidate((e,p),lex.lex)==w:
                        f32=c.np.asarray(c.a.bits(role),dtype='<f4')
                        row[j]=(c.s.route(f32),p)
                        saved=(j,original[j])
            supported.append(role)
            snapshots.append(saved)
            rows.append(row)
        output=c.h.batch(engine,rows,W)
        c.demand(output==c.s.streams(rows,lambda ids:W[ids]))
        answers=[];fired=[]
        for i,(item,seq,tree,proposal,delta)in enumerate(zip(items,rows,output,supported,snapshots)):
            p=c.read_signal(item,c.trace(seq,W),tree)if seq else None
            k=g.SYMBOL[p[0]]if p else 0
            answers.append(g.vote(proposal,k));fired.append(delta is not None)
            if delta is not None:
                j,old=delta
                seq[j]=old
                c.demand(seq==lex.encode(item['text']))
        # Recompute the original gated proposal stream after every ephemeral write was erased.
        original=c.h.batch(engine,rows,W)
        fresh=[]
        for item,row,y in zip(items,rows,original):
            q=c.read_signal(item,c.trace(row,W),y)if row else None
            fresh.append(g.SYMBOL[q[0]]if q else 0)
        c.demand(fresh==pred['proposals']['edited'])
        out[name]=dict(prediction=answers,ephemeral=fired)
    rec=dict(stage='post hoc exploratory only',driver=sha(Path(__file__).read_bytes()),seal=SEAL,HIA=engine.details(),
             proposed=write(d/'output/extra.json',out),restore_checks=len(items)*len(out))
    print(write(d/'pizza_sem_extra.json',rec))
if __name__=='__main__':enhance(Path(sys.argv[1]),sys.argv[2])
