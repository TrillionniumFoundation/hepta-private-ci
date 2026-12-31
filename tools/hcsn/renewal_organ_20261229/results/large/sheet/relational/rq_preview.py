from rq_clock import *
from rq_dev import *
from rq_control import edit,restore
from rq_policy import guards
from rq_sql import execute
from rq_frame import db
def preview(base):
    fields=reopen(field())
    bank=Bank(fields)
    head=ClockHead(restore(edit()),bank)
    ts,qs,fr,meta=frame(base,'dev')
    _,_,l=parse(base,'dev',True)
    conn,h=db(base,'dev')
    heads={};tally=collections.defaultdict(collections.Counter)
    tests=collections.defaultdict(collections.Counter)
    gate=collections.defaultdict(collections.Counter)
    for (key,txt),a,(_,clean)in zip(qs,l,fr,strict=True):
        if not clean:continue
        gold=[a['sel'],a['agg'],a['conds']]
        types=ts[key]['types']
        value=execute(conn,key,types,gold)
        if key not in heads:heads[key]=columns(ts[key])
        data=prepared(heads[key],txt)
        main,r=compile_query(data,'main','clock',head)
        decisions={}
        for mode in ('coupled','reset','clock','erase','back','ewma','bag','mute'):
            q,reasons=compile_query(data,'main',mode,head)
            ok=correct(q,gold);decisions[mode]=ok
            den=execute(conn,key,types,q)
            stats=tally[mode]
            stats['n']+=1
            stats['exec']+=value is not None and den==value
            stats['exact']+=ok
            stats['joint']+=ok and den==value and value is not None
            stats['changed']+=q!=main
        for mode,success in decisions.items():
            k=tests[mode]
            k['repair']+=decisions['clock'] and not success
            k['loss']+=not decisions['clock'] and success
        for label,active in guards(data,main,r,heads[key][0]).items():
            if active:
                g=gate[label]
                g['n']+=1;g['ok']+=decisions['clock']
    return dict(data=meta,tally=dict(tally),paired=dict(tests),gate=dict(gate),bank=bank.details())
