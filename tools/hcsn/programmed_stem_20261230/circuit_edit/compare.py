"""Evaluate pre-registered extra policies and independently read the exported sparse rows."""
from argparse import ArgumentParser
from extended import freeze,extra
from readout import Readout
from edit import HERE,compile_models,sensor,norm,decode,json,version,token,sha
from score import metrics,expected,compare
from pathlib import Path
def run(path):
    assert freeze()==json.loads((HERE/'EXTEND_LOCK.json').read_bytes())
    store=json.loads((HERE/'EXTEND_TRAIN.json').read_bytes())
    field,models,_=compile_models(path)
    logs=extra(field,models)
    assert logs==store['journal']
    assert store['versions']=={k:version(v) for k,v in models.items()}
    rows={k:Readout(k) for k in store['rows']}
    out={}
    earlier=set(field.all)
    for split in ('dev','test'):
        raw=(path/(split+'.json')).read_bytes()
        data=json.loads(raw)
        inputs=[norm(x[0] for x in xs) for xs in data]
        fs=[sensor(x) for x in inputs]
        predictions={}
        for name,module in rows.items():
            decision=[module.predict(words) for words in inputs]
            assert decision==[decode(f,models[name],False,True) for f in fs]
            predictions[name]=decision
        unique={}
        for i,p in enumerate(inputs):
            if p not in earlier:unique.setdefault(p,i)
        z=dict(digest=token(predictions),source=sha(raw),n=len(data),models=len(rows))
        for task in ('proper','case'):
            labels=[expected(p,row,task=='case') for p,row in zip(inputs,data,strict=True)]
            z[task]={}
            for view,idx in [('all',range(len(data))),('fresh_unique',list(unique.values()))]:
                gold=[labels[i] for i in idx]
                pred={s:[v[i] for i in idx] for s,v in predictions.items()}
                z[task][view]=dict(scores={s:metrics(gold,v) for s,v in pred.items()},
                     compare_old_pairs={s:compare(gold,v,pred['old_pairs']) for s,v in pred.items()})
        earlier.update(inputs)
        out[split]=z
    return out
if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('path',type=Path)
    print(json.dumps(run(p.parse_args().path),sort_keys=True,indent=1))
