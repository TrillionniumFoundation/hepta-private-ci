"""Runs in a fresh read-only filesystem without the real owners, hidden mappings or query outcomes."""
import json,sys,time
from pathlib import Path
h=Path(__file__).resolve().parent;sys.path.insert(0,str(h))
from common import VOC,call,digest,direct,dump,label,perms
from learn import ROOT,features,predict
def scored(rows,spec,scope,labels=None):
    rr=[]
    for opt,src in rows.items():
        view={'source':json.dumps(src,separators=(',',':')),'specification':spec};idx=digest(dump([scope,view]))
        rr.append(dict(task_id=idx,x=features(view),option=opt,**({'goal_error':1-labels[opt]} if labels is not None else {})))
    return rr
def choice(rule,s,q):
    m=predict(rule,s,q);d=min(m,key=lambda v:(v['logit'],v['id']))['id']
    return next(v['option'] for v in q if v['task_id']==d),m
def binary(d):
    k=label(d['family'],d['support_spec']);yes,=[a for a,v in d['labels'].items() if v==1];it=iter(sorted(set(d['labels'])-{yes}))
    return [yes if i==k else next(it) for i in range(5)]
def main():
    started=time.monotonic_ns();cpu=time.process_time_ns();inp=json.load(sys.stdin);mode=inp['mode'];out=[]
    for fn,sha in inp['pins'].items():assert digest((h/fn).read_bytes())==sha
    rules={k:json.loads((h/f'{file}.json').read_bytes()) for k,file in [('g1pair','G1-top_pair'),('g2pair','G2-top_pair'),('g1rates','G1-top_rates'),('g2rates','G2-top_rates')]};rules['root']=ROOT
    for i,d in enumerate(inp['groups']):
        f=d['family'];uid=d['id']
        if mode in ('named','blind'):
            assert 'receipts' not in d
            us=scored(d['support_ops'],d['support_spec'],uid+'support',d['labels']);succ,=[v for v in us if not v['goal_error']]
            for q0 in d['queries']:
                q=scored(d['query_ops'],q0['spec'],q0['id']);k=label(f,q0['spec'])
                if mode=='named':
                    pairs={a:choice(r,us,q) for a,r in rules.items()};sel={a:v[0] for a,v in pairs.items()};all_predictions={a:v[1] for a,v in pairs.items()};assert pairs['g1pair']==pairs['g2pair']
                    sel['nearest']=min(q,key=lambda v:(sum((a-b)**2 for a,b in zip(succ['x'],v['x'],strict=True)),v['task_id']))['option']
                    sel['ordinary'],=[a for a,v in d['query_ops'].items() if v==call(f,d['query_object'],k)]
                else:
                    e,values=choice(rules['g2pair'],us,q);sel={'binary':binary(d)[k],'evolved':e};all_predictions={'evolved':values}
                out.append(dict(scope=uid,query=q0['id'],goal=k,selected=sel,predictions=all_predictions))
        elif mode=='encode':
            assert all(r['scope']==uid and r['alias']==a for a,r in d['receipts'].items())
            words={a:v['output'] for a,v in d['receipts'].items()};a=perms(f,d['support_object'],words);b=direct(f,d['support_object'],words)
            assert sorted(a)==sorted(b);out.append(dict(scope=uid,solutions=a,ordinary=b,binary=binary(d),input_sha=digest(dump(d['receipts']))))
        elif mode=='cold':
            assert 'receipts' not in d
            state=inp['states'][i];foreign=inp['states'][i//12*12+(i+11)%12]
            assert state['scope']==uid and foreign['scope']!=uid
            primary=state['solutions'][0] if len(state['solutions'])==1 else state['binary']
            ordinary=state['ordinary'][0] if len(state['ordinary'])==1 else state['binary']
            other=foreign['solutions'][0] if len(foreign['solutions'])==1 else foreign['binary']
            for rq in d['queries']:
                k=label(f,rq['spec'])
                out.append(dict(scope=uid,query=rq['id'],goal=k,selected={'typed':primary[k],'ordinary':ordinary[k],'wrong_scope':other[k],
                     'scope_checked':(other if foreign['scope']==uid else state['binary'])[k]},foreign=foreign['scope'],solutions=len(state['solutions'])))
        else:raise ValueError(mode)
    print(json.dumps(dict(mode=mode,rows=out,cpu_ns=time.process_time_ns()-cpu,wall_ns=time.monotonic_ns()-started),sort_keys=True))
if __name__=='__main__':main()
