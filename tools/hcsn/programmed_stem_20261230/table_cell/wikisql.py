"""One held-out source. Validate public bytes, score aggregation and headers, never execute generated SQL."""
from collections import Counter
from pathlib import Path
from hashlib import sha256,sha1
import json,sys,tarfile,io
import numpy as np
from model import Table,HERE,need

PIN='755c728ab188e364575705c8641f3fafd86fb089cb8b08e8c03f01832aae0881'
SIZES={'data/test.tables.jsonl':9858694,'data/test.jsonl':2967862}
MODES=('hia48','f64','no_theta','static','end','lexical','value_only')


def members(path):
    buf=Path(path).read_bytes()
    need(len(buf)==26164664 and sha256(buf).hexdigest()==PIN)
    need(sha1(b'blob 26164664\0'+buf).hexdigest()=='941de4cb2ad5fa7aeb2e37d314468636ce070af7')
    out={}
    with tarfile.open(fileobj=io.BytesIO(buf),mode='r:bz2') as t:
        for p in t:
            if p.name not in SIZES: continue
            need(p.isfile() and p.size==SIZES[p.name] and p.name not in out)
            b=t.extractfile(p).read()
            need(len(b)==p.size)
            out[p.name]=b
    need(set(out)==set(SIZES))
    return out


def score(pred,labels,ref):
    y=labels[:,0]
    op,col=pred.T
    cm=np.zeros((6,7),dtype='i8')
    np.add.at(cm,(y,np.where(op<0,6,op)),1)
    selected=col==labels[:,1]
    hit=op==y
    complete=selected&hit
    clean=labels[:,2]==0
    before=(ref==labels[:,:2]).all(1)
    classes=cm.sum(1)
    return dict(operators=int(hit.sum()),columns=int(selected.sum()),rejected_column=int((col<0).sum()),
                pair=int(complete.sum()),gain=int((complete&~before).sum()),loss=int((before&~complete).sum()),
                no_condition_pair=int((complete&clean).sum()),op_matrix=cm.tolist(),
                macro_recall=float(np.mean(np.diag(cm)/classes)),operator_changes=int((op!=ref[:,0]).sum()),
                digest=sha256(pred.astype('<i4').tobytes()).hexdigest())


def evaluate(path):
    a=members(path)
    header={}
    for raw in a['data/test.tables.jsonl'].splitlines():
        table=json.loads(raw)
        key=table['id']
        need(key not in header)
        header[key]=(table['header'],table['types'])
    lines=a['data/test.jsonl'].splitlines()
    model=Table()
    pred={k:[] for k in MODES}
    queries=set()
    used=set()
    for line in lines:
        record=json.loads(line)
        key=record['table_id']
        used.add(key)
        q=record['question']
        queries.add(q)
        h,t=header[key]
        try:
            col,a1=model.encode(q,h,t)
            col2,a2=model.encode(q,h,t,False)
        except ValueError:
            for m in MODES:
                pred[m].append((0,-1) if m=='value_only' else (-1,-1))
            continue
        for m in MODES[:-2]:
            pred[m].append((model.read(a1,m),col))
        pred['lexical'].append((model.read(a2,'static'),col2))
        pred['value_only'].append((0,col))
    pred={k:np.asarray(p,'i8') for k,p in pred.items()}
    commitments={k:sha256(p.astype('<i4').tobytes()).hexdigest() for k,p in pred.items()}
    print(json.dumps(commitments,sort_keys=True),file=sys.stderr,flush=True)
    # The independent scoring pass is the first to address the SQL label.
    def gold(line):
        row=json.loads(line)['sql']
        return row['agg'],row['sel'],len(row['conds'])
    y=np.array(list(map(gold,lines)),dtype='i8')
    need(set(y[:,0])==set(range(6)) and y[:,1:].min()>=0)
    out={k:score(p,y,pred['static']) for k,p in pred.items()}
    need(all(commitments[k]==t['digest'] for k,t in out.items()))
    return dict(schema='hepta.table.fields.v1',source=PIN,n=len(lines),distinct_questions=len(queries),
                tables=len(used),headers=len(header),no_conditions=int((y[:,2]==0).sum()),
                native_calls=model.calls,trace_cache=len(model.cache),class_counts=np.bincount(y[:,0]).tolist(),
                names=model.w['classes'],results=out,authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(evaluate(sys.argv[1]),sort_keys=True,indent=1))
