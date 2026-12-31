"""Stress-test the Spider adapter on the existing WikiSQL data without any feedback edit."""
from r3q_spider_scope import Scope
from r3q_replay import lines
from r3q_audit import session
from r2q_vote import VoteVM
from rq_sql import execute
from rq_judge import compare
from sheet_split import check,canonical,sha,write
from collections import defaultdict,Counter
from pathlib import Path
import gzip,json,r3q_spider_scope
class Table:
    def __init__(self,t):
        self.schema={}
        self.table=t
    def register(self,k):
        if k in self.schema:return
        t=self.table[k]
        self.schema[k]=dict(table_names=[''],column_types=['text']+['number'if ty=='real'else'text' for ty in t['types']],
                              column_names=[[-1,'*']]+[[0,label]for label in t['header']])
    def columns(self,k,i):
        return range(1,len(self.schema[k]['column_names']))
def lift(p):
    j,a,c=p
    return [0,j+1,a,[[i+1,op,v]for i,op,v in c]]
def lower(p):
    t,j,a,c=p
    return [j-1,a,[[i-1,op,v]for i,op,v in c]]
def inspect(a,seal):
    path,m=lines(a,seal)
    old,t,q,groups,view,refs,conn,pin=session(a)
    check(view==m,'data')
    db=Table(t)
    vm=VoteVM(a.deps);head=Scope(vm)
    stats=defaultdict(Counter)
    with gzip.open(path,'rb')as f,gzip.open(old,'rb')as prev:
        for (k,text),(_,clean),z,row,record in zip(q,groups,refs,f,prev,strict=True):
            if not clean:continue
            root=json.loads(row)['pinned']['retained']
            gate=json.loads(record)['gate']is not None
            db.register(k)
            alternatives=[lower(u)for u in head.revise(db,k,text,lift(root))]
            gold=[z['sel'],z['agg'],z['conds']];ty=t[k]['types']
            target=execute(conn,k,ty,gold,True)
            hit=lambda r:bool(compare(conn,k,ty,r,gold,target)[3])
            before=hit(root)
            for arm,candidate in zip(('m34','m46','m58'),alternatives,strict=True):
                choice=root if gate else candidate
                ok=hit(choice)
                stats[arm].update(n=1,prior_joint=before,joint=ok,changed=choice!=root,
                     vetoed=gate and candidate!=root,gain=ok and not before,harm=before and not ok,
                     sum_prior=before and z['agg']==4,sum_joint=ok and z['agg']==4)
    conn.close()
    rec=dict(seal=seal,split=a.split,script=sha(Path(__file__).read_bytes()),
             scope=sha(Path(r3q_spider_scope.__file__).read_bytes()),vm=vm.details(),stats=stats)
    print(write(a.dest/a.split/'r3q_return.json',rec),dict(stats),flush=True)
