"""Fixed-partition, full-model scoring. Share hidden tensors only for identical embeddings."""
from sparse import *

def choose_models(parent,official,ledger):
    names={'parent':parent,'published':official}
    for tag in ('picks','basic_picks'):
        for budget,row in sorted(ledger[tag].items(),key=lambda p:int(p[0])):
            names[f'{tag}_{budget}']=apply(parent,row)
    for k in (48,80,128):
        row=next(z for z in ledger['grid'] if z['k']==k and z['h']==0)
        names[f'embed_{k}_bias']=apply(parent,row)
    for name,reference in [('published',official),('small',names['picks_64']),('medium',names['picks_128'])]:
        for mask in range(1,7):
            keys=[]
            model=dict(parent)
            for i,(key,short) in enumerate(((EMB,'E'),(HEAD,'W'),(BIAS,'B'))):
                if mask&(1<<i):
                    model[key]=reference[key]
                    keys.append(short)
            names[name+'_'+''.join(keys)]=model
    return names

def score_many(test,arms):
    x=test['x']
    assert (x[:2568]==7).any(1).all() and not (x[2568:]==7).any()
    outputs={k:np.empty_like(x) for k in arms}
    batches_run=[]
    # Exactly identical hidden activations on the old split, independently of jump input row.
    for part,offset,inputs in [('old',2568,x[2568:]),('new',0,x[:2568])]:
        groups={}
        for name,p in arms.items():
            h=sha(p[EMB].tobytes()) if part=='new' else 'old'
            groups.setdefault(h,[]).append(name)
        for i,names in enumerate(groups.values()):
            start=time.process_time()
            first=arms[names[0]]
            for t,H in enumerate(batches(inputs,first)):
                j=offset+t*SIZE
                for name in names:
                    outputs[name][j:j+len(H)]=logits(H,arms[name]).argmax(2)
            batches_run.append(dict(part=part,models=names,n=len(inputs),cpu_seconds=round(time.process_time()-start,6)))
            print('scored',part,i,len(names),flush=True,file=sys.stderr)
    return outputs,batches_run

def detail(test,pred,parent,official):
    out=metrics(test,pred)
    y=test['y']
    valid=y!=-1
    old=(test['part']==2)[:,None]&valid
    new=(test['part']==1)[:,None]&valid
    out['changed_old_slots']=int(((parent!=pred)&old).sum())
    out['changed_old_all_positions']=int((parent[2568:]!=pred[2568:]).sum())
    out['wrong_old_rows']=np.flatnonzero(((pred!=y)&old).any(1)).tolist()
    out['new_missed_jump']=int((new&(pred!=3)&(y==3)).sum())
    out['new_false_jump']=int((new&(pred==3)&(y!=3)).sum())
    out['new_other_errors']=out['new']['wrong_slots']-out['new_missed_jump']-out['new_false_jump']
    ok=~((pred!=y)&new).any(1)
    ref=~((official!=y)&new).any(1)
    out['exact_gain_vs_published']=int((ok&~ref).sum())
    out['exact_loss_vs_published']=int((ref&~ok).sum())
    return out

def evaluate(test,arms,parent):
    out,runs=score_many(test,arms)
    table={}
    for name,pred in out.items():
        r=detail(test,pred,out['parent'],out['published'])
        table[name]=dict(**r,support=support(parent,arms[name]),model=canonical(arms[name]))
    assert table['parent']['sha']==PRED_PARENT and table['published']['sha']==PRED_CHILD
    return dict(table=table,batches=runs)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=options()
    p,c,e,check,select,test=load(args.archive,args.index)
    ledger=json.loads((ROOT/'sparse.json').read_text())
    models=choose_models(p,c,ledger)
    result=evaluate(test,models,p)
    if args.verify:
        old=json.loads((ROOT/'evaluation.json').read_text())
        assert old['table']==result['table']
        print('verified sparse evaluations and controls')
    else:print(json.dumps(result,sort_keys=True,separators=(',',':')))
