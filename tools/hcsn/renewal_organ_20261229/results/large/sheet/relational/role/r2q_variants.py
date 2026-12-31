"""Enumerate active dictionary representatives. Diagnosis only."""
from functools import lru_cache
from collections import Counter
import json,gzip,hashlib,itertools
from pathlib import Path
if __name__=='__main__':
    import argparse,os,sys
    p=argparse.ArgumentParser()
    for key in ('sheet','legacy','clock','direct','tools','data','deps','out'):
        p.add_argument('--'+key,required=True,type=Path)
    p.add_argument('--split',required=True,choices=['dev','train'])
    p.add_argument('--pin',required=True)
    a=p.parse_args()
    os.umask(0o077)
    sys.path[:0]=[str(p.resolve())for p in (Path(__file__).resolve().parent,a.legacy,a.sheet,a.direct,a.clock,a.tools)]
import r2q_main
from collections import defaultdict
from r2q_symmetry import *
from rq_judge import exact
def assignments(table,schema,text):
    vals=defaultdict(dict)
    active=set()
    for data in (prepared(schema,text),parse(schema,text)[0]):
        w,ty,ev,pos,tokens=data[:5]
        edges=tokens+[len(w)]
        active.update(span_text(w[edges[k]:edges[k+1]])for k in pos)
    for i,r in enumerate(table['rows']):
        for j,x in enumerate(r):
            t=span_text(words(x))
            if t in active:
                vals[t,j,str(x).lower()].setdefault((type(x),str(x)),(i,x))
    return [(k,list(v.values()))for k,v in vals.items()if len(v)>1]
def compare_aliases(table,text,model,base):
    left=columns(table);order=tuple(range(len(table['header'])))
    right=columns(permute(table,order[::-1]))
    questions=assignments(table,left,text)
    check(questions,'collision')
    count=0;front=set()
    logical=dict.fromkeys(TARGETS,True)
    byte=dict.fromkeys(TARGETS,True)
    def equivalent(p,q):
        if p is None or q is None:return p is q
        return exact(p)==exact(q)
    for product in itertools.product(*(v for k,v in questions)):
        for ((t,j,z),opts),(i,x)in zip(questions,product,strict=True):
            left[3][t][j][z]=x;right[3][t][order[::-1][j]][z]=x;front.add(i)
        one,s1=replay(left,text,model,order)
        two,s2=replay(right,text,model,order[::-1])
        cert=certify(one,two,s1,s2);bad=failures(base,one)
        for name in TARGETS:
            checks=one if name=='all'else [name]
            logical[name]&=cert[name]and all(equivalent(base[k],one[k])for k in checks)
            byte[name]&=cert[name]and not bad[name]
        count+=1
    # Witnesses are actual permutations. Independent representative products
    # were used only as an over-approximation for positive certificates.
    witnessed=dict.fromkeys(TARGETS,False)
    rows=table['rows']
    for i in sorted(front):
        moved=dict(table,rows=[rows[i]]+rows[:i]+rows[i+1:])
        one=infer(columns(moved),text,*model)[0]
        bad=failures(base,one)
        for name in TARGETS:
            witnessed[name]|=bad[name]
            check(not(byte[name]and bad[name]),'row witness')
    return byte,logical,witnessed,count,len(front)
def enumerate_rows(a,protocol):
    data=a.out
    m=(data/'r2q_seal.json').read_bytes()
    check(sha(m)==a.pin,'seal')
    info=json.loads(m)
    tr=(data/'r2q_transport.json').read_bytes();report=json.loads(tr)
    check(info['split']==a.split and info['protocol']==protocol and report['seal']==a.pin,'plan')
    import r2q_symmetry
    check(sha(Path(r2q_symmetry.__file__).read_bytes())==report['source'],'source')
    model=make_model(a)
    tables,q,group,meta=frame(a.data,a.split)
    check(meta==info['data'],'frame')
    seen={k:scan_rows(t)for k,t in tables.items()}
    totals={s:{k:Counter()for k in TARGETS}for s in ('all','clean')}
    work=Counter();acc=hashlib.sha256()
    with gzip.open(data/'private_predictions.jsonl.gz','rb')as records:
        for (k,text),(label,clean),line in zip(q,group,records,strict=True):
            acc.update(line)
            if not seen[k]or row_safe(columns(tables[k]),text,seen[k]):continue
            base=json.loads(line)
            byte,logical,witnessed,n,moves=compare_aliases(tables[k],text,model,base)
            work.update(n=1,combinations=n,row_moves=moves)
            for s in ('all','clean')if clean else ('all',):
                for key in TARGETS:
                    emitted=key=='all'or base[key]is not None
                    totals[s][key].update(n=1,raw=int(byte[key]),semantic=int(logical[key]),
                        raw_issued=int(emitted and byte[key]),semantic_issued=int(emitted and logical[key]),
                        witness=int(witnessed[key]),witness_issued=int(emitted and witnessed[key]))
    check(acc.hexdigest()==info['predictions'],'digest')
    for s,arms in totals.items():
        for key,vals in arms.items():
            old=report['symmetric'][s][key]
            check(old['n']-old['row']==vals['n'],'coverage')
            vals.update(issued=old['issued'],raw_certified=vals['raw_issued']+old['issued_joint'],
                 logical_certified=vals['semantic_issued']+old['issued_joint'])
    result=dict(seal=a.pin,protocol=protocol,split=a.split,script=sha(Path(__file__).read_bytes()),
              previous=sha(tr),work=work,details=totals)
    print(write(data/'r2q_variants.json',result))
    print(json.dumps(result))
if __name__=='__main__':enumerate_rows(a,r2q_main.bind(a))
