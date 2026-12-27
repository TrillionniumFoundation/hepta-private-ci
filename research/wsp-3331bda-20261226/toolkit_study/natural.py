"""Greedy 12-token test on fixed unmodified-model prefixes. No text or IDs exported."""
from pathlib import Path
import sys,contextlib
import native_readback as r
import transfer as t
from transfer import sha,pack,store,payload,core,headroom,THINK_END,END
import probe as u
sys.path.append(str(Path(__file__).resolve().parent.parent/'qwen_counter'))
import counter
from collections import Counter
import json,time
DEST=Path('natural-v1')
ARMS=('base','forced','toolkit','aligned','random')
HIST=64
BUDGET=12
def inputs(tok,rows,history,j,kind):
    import torch
    on=kind=='prefix'
    q=core.batch(tok,[a['query'] for a in rows],on)
    b=history['base','on' if on else 'off',j]
    assert sha(q['input_ids'].numpy().tobytes())==b['inputs']
    if on:
        used=[v[:HIST] for v in b['ids']]
        assert all(len(v)==HIST and not set(v).intersection([*END,THINK_END]) for v in used)
        z=torch.tensor(used,dtype=q['input_ids'].dtype)
        q={'input_ids':torch.cat([q['input_ids'],z],1),
           'attention_mask':torch.cat([q['attention_mask'],torch.ones_like(z)],1)}
    return q
def evaluate(model,tok,rows,q,kind,force):
    import torch
    on=kind=='prefix'
    if force:assert on
    # The exit probability under external forcing is exactly one, not a model prediction.
    if force:
        q={k:torch.cat([v,torch.full_like(v[:,:1],1 if k=='attention_mask' else THINK_END)],1) for k,v in q.items()}
        logs=[0.]*len(rows)
    else:
        z=core.next_token(model,q)
        logs=z.double().log_softmax(1)[:,THINK_END].tolist()
    seq=core.greedy(model,q,BUDGET-int(force))
    record=[]
    for j,(row,ids) in enumerate(zip(rows,seq,strict=True)):
        tokens=([THINK_END] if force else [])+ids
        assert 0<len(tokens)<=BUDGET
        a=u.outcome(tokens,BUDGET,on,tok,row['target'])
        a.update(exit_first=int(tokens[0]==THINK_END),log_exit=logs[j])
        record.append(a)
    return record
def roll(rows):
    return {k:sum(v[k] for v in rows) for k in rows[0]}
def run():
    before,first,seal=r.inputs()
    history,provenance=counter.load(u.OUT)
    net,tok,b,w,cfg=t.start()
    assert sha(pack(cfg))==seal['config'] and payload(w)==before
    tasks=u.probes()
    assert u.digest(tasks)==counter.TASKS
    def read(name):
        return r.verified(r.NEW/(name+'.u16'),seal['readouts'][name]['after'])
    assert read('gradient')==read('aligned')
    binding=dict(assets=provenance,fit=r.SECOND,config=seal['config'],arms=list(ARMS),
                 history=HIST,budget=BUDGET,code={k:sha(Path(v).read_bytes()) for k,v in
                  [('natural',__file__),('reader',r.__file__),('counter',counter.__file__),('probe',u.__file__)]})
    store(DEST/'protocol.json',binding)
    pin=sha(pack(binding))
    s=t.token_batch(tok,t.prompts('fit'),'positive')
    def sentinel():
        headroom()
        assert payload(w)==before and sha(core.next_token(net,s).numpy().tobytes())==first['inputs'][0]
    sentinel()
    table={};grouped={};times={};manifest={}
    for arm in ARMS:
        ctx=contextlib.nullcontext()
        if arm not in ('base','forced'):ctx=t.patch(w,read(arm),seal['readouts'][arm])
        with ctx:
            for key in (['prefix'] if arm=='forced' else ['prefix','off']):
                group=[]
                st=time.monotonic()
                for j,rows in u.groups(tasks):
                    headroom()
                    x=inputs(tok,rows,history,j,key)
                    stamp=sha(x['input_ids'].numpy().tobytes())
                    save=DEST/(arm+'-'+key+'-'+str(j)+'.json')
                    tag=dict(arm=arm,kind=key,offset=j,inputs=stamp,pin=pin)
                    if save.exists():
                        value=json.loads(save.read_bytes())
                        assert value['tag']==tag
                    else:
                        result=evaluate(net,tok,rows,x,key,arm=='forced')
                        value=dict(tag=tag,rows=result,proof=sha(pack([tag,result])))
                        store(save,value)
                    assert sha(pack([tag,value['rows']]))==value['proof']
                    assert len(value['rows'])==len(rows)==5
                    group.extend(value['rows'])
                    manifest[save.name]=sha(save.read_bytes())
                assert len(group)==40
                table.setdefault(key,{})[arm]=group
                times[key+'_'+arm]=time.monotonic()-st
                print('checked',arm,key,flush=True)
        sentinel()
    core.verify_assets()
    results={}
    for kind,book in table.items():
        g={k:[v['correct'] for v in l] for k,l in book.items()}
        results[kind]=dict(total={k:roll(l) for k,l in book.items()},
            split={k:{q:roll(l[j:j+10]) for j,q in zip(range(0,40,10),('copy','lookup','arithmetic','units'))}
                      for k,l in book.items()},
            paired={a+'_to_'+b:u.paired(g[a],g[b]) for a in g for b in g if a!=b})
    n=results['prefix']['total']
    gate={a:(n[a]['correct']>max(n['base']['correct'],n['forced']['correct']) and
            results['off']['paired']['base_to_'+a]['loss']==0) for a in ('aligned','toolkit','random')}
    report=dict(binding=binding,receipt=sha(pack(manifest)),results=results,gate=gate,seconds=times,active=False,
                restored=payload(w)==before,shared=['aligned','gradient'])
    r.emit(report,DEST/'report.json')
if __name__=='__main__':
    assert __debug__
    run()
