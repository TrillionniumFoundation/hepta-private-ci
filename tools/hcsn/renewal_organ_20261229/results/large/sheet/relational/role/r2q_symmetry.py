"""Post-lock proof checks. A mirror pass can rule out effective column ties."""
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
from rq_slots import prepared,columns,words,span_text
from r2q_rank import parse,locate_slots
from r2q_policy import infer,TEMP
from r2q_frame import frame
from rq_control import restore
from rq_clock import Bank,ClockHead,reopen
from r2q_vote import Vote,serialize
from sheet_split import check,sha,canonical,write
ROOT=Path(r2q_main.__file__).resolve().parent
TARGETS=('old','edited','strict','gate','all')
def permute(table,order,reverse_rows=False):
    select=lambda arr:[arr[i]for i in order]
    rows=table['rows'][::-1]if reverse_rows else table['rows']
    return dict(header=select(table['header']),types=select(table['types']),rows=[select(r)for r in rows])
def scan_rows(t):
    # Record only collisions in the same span, column and dictionary key.
    seen={};bad=set()
    for row in t['rows']:
        for j,x in enumerate(row):
            token=span_text(words(x))
            if not token or len(token)>180:continue
            k=j,token,str(x).lower()
            v=(type(x),str(x))
            if seen.setdefault(k,v)!=v:bad.add(token)
    return bad
def row_safe(schema,text,bad):
    if not bad:return True
    # The union contains every value span consumed by any arm.
    for data in (prepared(schema,text),parse(schema,text)[0]):
        w,ty,events,positions,tokens=data[:5]
        bounds=list(tokens)+[len(w)]
        for i in positions:
            if span_text(w[bounds[i]:bounds[i+1]])in bad:return False
    return True
def map_query(q,order):
    if q is None:return None
    j,a,clauses=q
    return [order[j],a,sorted([order[k],op,x]for k,op,x in clauses)]
def map_bundle(b,order):
    return {k:map_query(x,order)for k,x in b.items()}
def signature(data,order):
    w,ty,events,positions,tokens,(sel,conds,risk),flat=data
    if not sel or risk.get('all')or risk.get('all_used'):return None
    # Greedy winners and the global best heading are sufficient.
    top=(sel[0][0],order[sel[0][1]])
    selected=tuple((idx,order[j],x,score)for idx,j,x,score in conds)
    return selected,top
def same(a,b):
    return a is not None and a==b
def replay(schema,text,model,order):
    head,child,manual=model
    answer=infer(schema,text,*model)[0]
    s={'old':signature(prepared(schema,text),order)}
    p=parse(schema,text)
    for mode in ('clock',)+TEMP:
        s[mode]=signature(locate_slots(p,head.bank,mode),order)
    return map_bundle(answer,order),s
def certify(a,b,sa,sb):
    agreed={k:canonical(v)==canonical(b[k])for k,v in a.items()}
    old=same(sa['old'],sb['old'])and agreed['old']
    protected=old and a['strict']is not None and agreed['strict']
    edited=protected or (old and agreed['strict']and same(sa['clock'],sb['clock'])and agreed['raw'])
    full=old and all(same(sa[k],sb[k])for k in sa)and all(agreed.values())
    return dict(old=old,strict=old and agreed['strict'],edited=edited,gate=protected or full,all=full)
def failures(a,b):
    return {k:canonical(a[k])!=canonical(b[k])if k!='all'else canonical(a)!=canonical(b)for k in TARGETS}
def make_model(a):
    rec=json.loads((a.legacy/'rq_child.json').read_bytes())
    head=ClockHead(restore(rec['packets']),Bank(reopen(rec['clock'])))
    return (head,Vote(json.loads((ROOT/'r2q_child.json').read_bytes())),Vote(serialize()))
def test(a,protocol):
    b=(a.out/'r2q_seal.json').read_bytes()
    check(a.pin and sha(b)==a.pin,'seal')
    seal=json.loads(b)
    check(seal['split']==a.split and seal['protocol']==protocol,'protocol')
    tables,qs,groups,meta=frame(a.data,a.split)
    check(seal['data']==meta,'frame')
    model=make_model(a)
    @lru_cache(maxsize=256)
    def pair(k):
        table=tables[k];order=tuple(range(len(table['header'])))
        return columns(table),columns(permute(table,order[::-1])),scan_rows(table),order
    counts={s:{k:Counter()for k in TARGETS}for s in ('all','clean')}
    acc=hashlib.sha256();checked=0;trials=0;rowtrials=0;sampled=set()
    with gzip.open(a.out/'private_predictions.jsonl.gz','rb')as records:
        for (k,text),(group,clean),line in zip(qs,groups,records,strict=True):
            acc.update(line)
            left,right,badkeys,order=pair(k)
            row=row_safe(left,text,badkeys)
            one,s1=replay(left,text,model,order)
            check(canonical(one)==canonical(json.loads(line)),'model drift')
            two,s2=replay(right,text,model,order[::-1])
            cert=certify(one,two,s1,s2)
            fail=failures(one,two)
            for name in TARGETS:
                issued=name=='all'or one[name]is not None
                check(not (cert[name]and fail[name]),'mirror implication')
                for s in ('all','clean')if clean else ('all',):
                    counts[s][name].update(n=1,issued=int(issued),column=int(cert[name]),row=int(row),no_alias_in_table=int(not badkeys),
                        joint=int(cert[name]and row),mirror_changed=int(fail[name]),
                        mirror_kept_without_proof=int(not cert[name]and not fail[name]),
                        issued_joint=int(issued and cert[name]and row),
                        issued_mirror_changed=int(issued and fail[name]))
            # Diagnostic only. First 24 clean distinct groups of width <=5.
            if clean and len(order)<=5 and checked<24 and group not in sampled:
                checked+=1;sampled.add(group)
                for p in itertools.permutations(order):
                    for flag in (False,True):
                        t=columns(permute(tables[k],p,flag))
                        alt=map_bundle(infer(t,text,*model)[0],p)
                        bad=failures(one,alt)
                        for name in TARGETS:
                            if cert[name]and (not flag or row):check(not bad[name],'invariance')
                        trials+=1;rowtrials+=flag
    check(acc.hexdigest()==seal['predictions'],'digest')
    record=dict(seal=a.pin,protocol=protocol,split=a.split,source=sha(Path(__file__).read_bytes()),
                symmetric=counts,small_group_examples=checked,all_permutation_checks=trials,
                row_reversal_checks=rowtrials)
    print(write(a.out/'r2q_transport.json',record))
    print(json.dumps(record))
if __name__=='__main__':test(a,r2q_main.bind(a))
