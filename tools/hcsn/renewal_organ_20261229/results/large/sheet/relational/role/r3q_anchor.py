"""Freeze original lexical preferences at enrolment. Verify full row association on reuse."""
from functools import lru_cache
from collections import Counter
from r3q_replay import lines,model
from r3q_audit import session
from r3q_schema import column_info
from r3q_policy import proposal,same,pinned,registry,perm_test,ARMS
from r2q_symmetry import map_query
from rq_slots import columns
from sheet_split import check,sha,canonical,write
from pathlib import Path
import json,gzip,hashlib
def tuples(table,order):
    return sorted(canonical([[type(row[j]).__name__,row[j]]for j in order])for row in table['rows'])
class Enrolled:
    def __init__(self,table):
        self.source=registry(column_info(table))
        check(self.source is not None,'ambiguous schema')
        self.rows=tuples(table,range(len(self.source)))
        self.view=columns(table)
    def verify(self,table):
        order,bad=pinned(column_info(table),self.source)
        check(not bad and self.rows==tuples(table,order),'row association changed')
        return order
def inspect(a,pin):
    path,meta=lines(a,pin)
    old,t,q,groups,view,refs,db,d=session(a)
    db.close()
    check(meta==view,'data')
    folder=a.dest/a.split/'enrolled'
    folder.mkdir(mode=0o700)
    head,child,switch,compiled=model(a,folder)
    c=Counter();digest=hashlib.sha256()
    @lru_cache(128)
    def locked(k):
        table=t[k]
        rec=Enrolled(table)
        checks=[]
        for idx,v in perm_test(table):
            checks.append((idx,rec.verify(v)))
        return rec,checks
    with gzip.open(path,'rb')as f,gzip.open(old,'rb')as base:
        for (k,text),(g,clean),z,line in zip(q,groups,f,base,strict=True):
            if not clean:continue
            b=json.loads(line);pred=json.loads(z)['pinned']
            rec,reorders=locked(k)
            # Python dictionary equality conflates 1 and 1.0. Re-evaluate every item.
            out=dict(zip(ARMS,proposal(rec.view,text,head,child,switch),strict=True))
            check(canonical(b['edited'])==canonical(out['base']),'parent bytes')
            check(all(same(pred[u],out[u])for u in ARMS),'logical identity')
            kept=out['retained']
            change=canonical(kept)!=canonical(b['edited'])
            gate=b['gate']is not None
            check(not(gate and change),'gate bytes')
            c.update(n=1,held_gate=gate,old_gate_bytes_lost=gate and pred['retained']!=kept,
                   changed=change,changed_office_input=change and canonical(kept)!=canonical(pred['retained']))
            for idx,order in reorders:
                check(canonical(map_query(map_query(kept,order),idx))==canonical(kept),'pullback')
                c['pullbacks']+=1
            digest.update(canonical(kept))
    check(c['n']==meta['clean_n'],'denominator')
    t0=dict(header=['one','two'],types=['text','real'],rows=[['a',1],['b',2]])
    try:Enrolled(t0).verify(dict(t0,rows=[['b',1],['a',2]]))
    except ValueError:pass
    else:raise ValueError('marginal-only collision')
    report=dict(counts=c,predictions=digest.hexdigest(),seal=pin,script=sha(Path(__file__).read_bytes()),
           rejected_association_change=1,compiled=compiled,clock=head.bank.details(),
           control=head.hia.details(),accumulator=child.vm.details())
    print(write(a.dest/a.split/'r3q_enrolled.json',report),c,flush=True)
    return report
