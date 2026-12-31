"""Aggregate diagnostics on dev. Never prints row examples."""
import collections,json
from rq_control import edit,restore,Head,check
from rq_slots import columns,prepared,compile_query
from rq_frame import frame,parse
def components(q):
    if q is None:return (-1,-1,(),())
    j,agg,vals=q
    return (j,agg,tuple(sorted((c,op,str(v).lower())for c,op,v in vals)),tuple(sorted((c,str(v).lower())for c,op,v in vals)))
def correct(q,truth):
    return q is not None and components(q)[:3]==components(truth)[:3]
def diag(base):
    ts,qs,fr,meta=frame(base,'dev')
    t,q,l=parse(base,'dev',True)
    check(t==ts and qs==q,'pairs')
    heads={};ct=collections.Counter();bykind=collections.defaultdict(collections.Counter)
    risk=collections.defaultdict(collections.Counter)
    head=Head(restore(edit()))
    for (key,txt),a,(_,clean)in zip(qs,l,fr,strict=True):
        if not clean:continue
        truth=[a['sel'],a['agg'],a['conds']]
        typ=truth[1]
        if key not in heads:heads[key]=columns(ts[key])
        data=prepared(heads[key],txt)
        gold=components(truth)
        for mode in ['coupled','reset','reverse','mute']:
            q,reasons=compile_query(data,'main',mode,head)
            p=components(q)
            ct[mode]+=correct(q,truth)
            if mode!='coupled':continue
            ct['accepted']+=not reasons
            ct['accepted_ok']+=(not reasons)and correct(q,truth)
            ct['wrong']+=not correct(q,truth)
            ct['n']+=1
            k=bykind[typ]
            for label in ['n','sel','agg','where','values','exact']:
                j={'sel':0,'agg':1,'where':2,'values':3}.get(label)
                hit=(int(correct(q,truth))if label=='exact'else int(p[j]==gold[j])if j is not None else 1)
                k[label]+=hit
            k['out'+str(p[1])]+=1
            for z in reasons:
                risk[z]['n']+=1
                risk[z]['error']+=not correct(q,truth)
            ct['cond_delta'+str(len(p[2])-len(gold[2]))]+=1
            ct['op_ok_given_values']+=p[3]==gold[3] and p[2]==gold[2]
            ct['op_wrong_given_values']+=p[3]==gold[3] and p[2]!=gold[2]
    return dict(frame=meta,ct=ct,bykind=dict(bykind),risk=dict(risk))
