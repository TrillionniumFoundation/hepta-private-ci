"""Empirical external check. Never select child rows here."""
from pathlib import Path
import json,sys,base64,zlib
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from rehearsal import edit as E
from knowledge_distill.compress import D,quant,need,sha,MODES
from knowledge_distill.readout import opened
from sensor_tiers.scan import data_panels
from orbit_field import select_child as S

LOCK='17a93ec55ffdb3a55d7091f4dd1e7c0c9ada1a9e6434a5eeebd896cef47ee133'
PINS=HERE.parent/'knowledge_distill'


def variants(root):
    stored=np.frombuffer(opened(PINS,LOCK),'<i4').reshape(3,4,10,384)
    freeze=json.loads((HERE/'CHILDREN.json').read_text())
    need(freeze==E.run(root))
    full,ids,_,_=E.compress(root)
    sets={'parent':{},'guarded':{},'net':{},'complete':full}
    for j,m in enumerate(MODES):
        sets['parent'][m]=E.table(full[m],ids[m],[])
        need(np.array_equal(sets['parent'][m][0],stored[j].reshape(-1,384)))
        for k in ('guarded','net'):
            added=freeze['result'][k][m]['add']
            sets[k][m]=E.table(full[m],ids[m],added)
    return sets


def compare(y,p,q):
    return dict(n=len(y),parent=int(np.sum(p==y)),correct=int(np.sum(q==y)),
                changes=int(np.sum(p!=q)),gain=int(np.sum((p!=y)&(q==y))),
                loss=int(np.sum((p==y)&(q!=y))),
                per_digit=[int(np.sum((y==d)&(q==d))) for d in range(10)])


def evaluate(folder,root):
    models=variants(root)
    panels,_=data_panels(folder)
    text=(PINS/'TEST.i32.z.base64').read_bytes()
    need(sha(text)=='eb88376a4a3b1d4dc896545c5b80771f172b02bdf439300318c8a789b08de7b8')
    probe=np.frombuffer(zlib.decompress(base64.b64decode(text.strip(),validate=True)),'<i4').reshape(2,3,10,384)
    examples={}
    for name,model in models.items():
        examples[name]=[]
        for case in probe:
            guessed=[E.leaders(E.scores(x.astype('i8'),*model[m])) for x,m in zip(case,MODES,strict=True)]
            examples[name].append(np.concatenate(guessed))
    test_y=np.tile(np.arange(10),3)
    results={k:dict(probes=[compare(test_y,p,q) for p,q in zip(examples['parent'],preds,strict=True)],panels=[])
             for k,preds in examples.items()}
    op=S.PulseGate()
    used=set()
    for block,meta in panels:
        used.update(r[2] for r in meta)
        drives=(D.pen(np.stack([r.pen for r in block])/50.-1),
                D.optical(np.stack([r.optical for r in block])),D.voice([r.voice for r in block]))
        queries={m:quant(D.field(v,'full')) for m,v in zip(MODES,drives,strict=True)}
        y=np.array([a[0] for a in meta])
        parent={}
        for k,model in models.items():
            ranks={}
            damage={}
            for m in MODES:
                a=E.scores(queries[m],*model[m])
                guess=E.leaders(a)
                if k=='parent':
                    parent[m]=guess
                damage[m]=compare(y,parent[m],guess)
                ranks[m+'_base']=[list(S.ranked(row)) for row in a]
            ms=S.measure(ranks,meta,S.PARENT,op)
            if k=='parent':
                baseline=ms
            results[k]['panels'].append(dict(scores=ms,delta=S.delta(ms,baseline),sensors=damage))
    xy,labels=D.pen_cell.read_rows(folder,'test')
    ids=sorted(set(range(len(labels)))-used)
    need(len(ids)==1798)
    x=quant(D.field(D.pen(xy[ids]),'full'))
    pred={k:E.leaders(E.scores(x,*m['pen'])) for k,m in models.items()}
    for key,row in results.items():
        row['remainder']=compare(labels[ids],pred['parent'],pred[key])
        row['passed']=(not any(a['loss'] for a in row['probes']) and
                       all(p['delta']['passed'] for p in row['panels']) and row['remainder']['gain']>=row['remainder']['loss'])
    return dict(results=results,gate_calls=op.op.calls,authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
