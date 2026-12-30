"""Read evaluation labels only after train, archive, model lock and all decisions."""
from argparse import ArgumentParser
from train import locked
from edit import HERE,compile_models,decode,norm,sensor,json,Counter,token,sha
from pathlib import Path

def expected(p,labels,syntax):
    ends=[]
    for anchor in ('from','to'):
        if p.count(anchor)!=1:return None
        i=p.index(anchor)
        j=i+1
        while j<len(p) and labels[j][1]=='PROPN':j+=1
        if j<=i+1:return None
        if syntax:
            dep=labels[i]
            if dep[3]!='case' or not i+1<=dep[2]-1<j:return None
        ends.extend((i+1,j))
    return tuple(ends)

def metrics(gold,values):
    ok=sum(a==b and a is not None for a,b in zip(gold,values,strict=True))
    bad=sum(a!=b and a is not None and b is not None for a,b in zip(gold,values,strict=True))
    missing=sum(a is not None and b is None for a,b in zip(gold,values,strict=True))
    extra=sum(a is None and b is not None for a,b in zip(gold,values,strict=True))
    deny=sum(a is None and b is None for a,b in zip(gold,values,strict=True))
    assert ok+bad+missing+extra+deny==len(gold)
    return dict(n=len(gold),positive=ok+bad+missing,covered=ok+bad+extra,
        tp=ok,wrong_pair=bad,miss=missing,false_accept=extra,correct_deny=deny,all_exact=ok+deny,
        f1=2*ok/max(1,2*ok+2*bad+extra+missing))

def compare(gold,old,new):
    rows=list(zip(gold,old,new,strict=True))
    return dict(changed=sum(x!=y for _,x,y in rows),
        old_answer_changed=sum(x is not None and x!=y for _,x,y in rows),
        fixed=sum(g==y and g!=x for g,x,y in rows),lost=sum(g==x and g!=y for g,x,y in rows),
        old_valid_lost=sum(g is not None and g==x and g!=y for g,x,y in rows))

def run(path):
    locked()
    field,models,fit=compile_models(path)
    archived=json.loads((HERE/'TRAIN.json').read_bytes())
    assert fit['fingerprints']==archived['fingerprints']
    results={}
    earlier=set(field.all)
    for split in ('dev','test'):
        raw=(path/(split+'.json')).read_bytes()
        data=json.loads(raw)
        inputs=[norm(a[0] for a in row) for row in data]
        frames=[sensor(p) for p in inputs]
        preds={}
        for name,w in models.items():
            pred=[decode(f,w,name=='raw') for f in frames]
            assert pred==[decode(f,w,name=='raw',control=True) for f in frames]
            preds[name]=pred
        assert preds['static_closure']==preds['unguarded']
        record=dict(n=len(inputs),unique=len(set(inputs)),seen_train=sum(p in field.all for p in inputs),
            seen_earlier=sum(p in earlier for p in inputs),data_sha256=sha(raw),decisions_sha256=token(preds))
        unique={}
        for i,p in enumerate(inputs):
            if p not in earlier:unique.setdefault(p,i)
        for task in ('proper','case'):
            labels=[expected(p,row,task=='case') for p,row in zip(inputs,data,strict=True)]
            record[task]={}
            for view,keep in [('all',range(len(data))),('fresh_unique',list(unique.values()))]:
                ys=[labels[i] for i in keep]
                subset={a:[v[i] for i in keep] for a,v in preds.items()}
                record[task][view]=dict(scores={a:metrics(ys,v) for a,v in subset.items()},
                    compare_full={a:compare(ys,v,subset['full']) for a,v in subset.items()})
        results[split]=record
        earlier.update(inputs)
    return dict(splits=results,train_lock=archived['lock'])
if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('data',type=Path)
    print(json.dumps(run(p.parse_args().data),sort_keys=True,indent=1))
