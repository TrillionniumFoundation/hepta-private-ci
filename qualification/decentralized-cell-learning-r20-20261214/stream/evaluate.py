"""Replay committed-prefix proofs and score the frozen proposals inside the offline simulator."""
from source_data import *
from live import Mirror
from run import reference,fixed
from node import fit as shadow_fit
import argparse

def manual(z):
    """Declared engineering control, no training or outcome-conditioned branches."""
    s={k:v=='1' for k,v in zip(SENSORS,z)}
    apn=s['apn'] or (s['mms'] and s['mmsc'])
    bits=(s['air'],s['missing'],(s['data'] or s['mms']) and not s['mobile'],
          s['abroad'] and not s['phone_roaming'],s['saver'],s['wifi'] and s['mms'],
          s['vpn'],s['mode'],s['mms'] and not s['sms'],s['mms'] and not s['storage'],
          s['abroad'] and not s['line_roaming'],s['exhausted'],apn,apn)
    return vector(map(int,bits))

def read(mode):
    return json.loads((HERE/('raw_'+mode+'.json')).read_text())

def verify(raw,x,xt,groups,shards):
    mode=raw['mode']
    assert raw['domain']==DOMAIN and raw['schema']==SCHEMA
    assert len(raw['arrival'])==len(groups)
    prior=np.zeros((62,89),dtype='i8')
    active={}
    checks={}
    terminal=np.zeros((4,3),dtype='i8')
    rev=[0]*4
    assert raw['teacher_input_sha']==fingerprint([shards[s,i] for s in range(4) for i in range(74)])
    def compare(v,zs):
        assert v['count']==int(prior[61,61]) and v['terminals']==terminal.tolist()
        assert v['revisions']==rev and v['count']==14*sum(row[0] for row in terminal)
        if not v['count']:
            assert v['model'] is None and set(v['pred'])=={'0'*14}
            return
        w=shadow_fit(prior)
        assert v['model']==bound(r14_digest(w))
        p=[vector((matrix(z)@w.T).argmax(1)) for z in zs]
        assert p==v['pred']
    seen=set()
    for idx,((z,tasks),record) in enumerate(zip(groups,raw['arrival'])):
        assert record['tasks']==tasks and record['group']==idx
        assert z not in seen and not any(i in tasks for s,i in active)
        assert record['prior_labels']==fingerprint(sorted((s,i,len(v)) for (s,i),v in active.items()))
        compare(record['prior'],[z])
        for i in tasks:
            assert raw['train'][str(i)]==dict(primary=record['prior']['pred'][0],**record['controls'])
            assert x[i]==z
            for s in range(4):
                rows=[r for r in shards[s,i] if mode=='all' or r['ok']]
                active[s,i]=rows
                if not rows:continue
                rev[s]+=2
                a=matrix(z)
                y=np.array([q['y'] for q in rows],dtype='i8').sum(0)
                # Independent grouped sufficient statistics. No call to the CLI's event encoder.
                inc=np.zeros_like(prior)
                inc[:,:62]=len(rows)*(a.T@a)
                inc[:,62]=a.T@(len(rows)-y)
                inc[:,63]=a.T@y
                prior+=inc
                checks[s,i]=inc
                terminal[s]+=[len(rows),sum(q['ok'] for q in rows),sum(min(64,q['turns']) for q in rows)]
        assert record['committed']==int(prior[61,61])
        seen.add(z)
    compare(raw['full'],xt)
    assert raw['full']['pred']==[r['primary'] for r in raw['holdout']]
    assert raw['full']['count']==14*sum(len(rows) for rows in active.values())
    for j,cut in enumerate(raw['audit']['sources']):
        residual=sum(a for (s,i),a in checks.items() if s!=j)
        w=shadow_fit(residual)
        assert cut['cut']['model']==bound(r14_digest(w))
        assert cut['cut']['count']==residual[61,61]
        assert cut['cut']['pred']==[vector((matrix(z)@w.T).argmax(1)) for z in xt]
        assert cut['cut']['terminals'][j]==[0,0,0]
    for k in ['model','pred','terminals','count']:
        assert raw['audit']['final'][k]==raw['full'][k]
    assert all(raw['audit'][k] for k in ('clean_restart','model_unchanged_by_feedback',
                                       'no_anchor_rejected','mixed_batch_rejected','duplicate_idempotent',
                                       'non_anchor_rejected'))

def offline(s,key,z,plans):
    assert state(s,key)==z
    fixed_mask=vector(int(name not in ('toggle_data_saver_mode','toggle_wifi_calling')) for name in ACTIONS)
    masks=dict(none='0'*14,fixed=fixed_mask,manual=manual(z),**plans)
    cache={}
    result={}
    for label,mask in masks.items():
        assert len(mask)==14 and set(mask)<=set('01')
        if mask not in cache:
            w=s.reset(key)
            assert vector(map(int,features(s.goal(key),observe(w)).values()))==z
            wanted=[name for name,b in zip(ACTIONS,mask) if b=='1']
            chosen=wanted[:12]
            for name in chosen:act(w,name)
            success=int(s.score(w,key))
            # Reference-only diagnostics are downstream of the immutable execution plan.
            ref=reference(s,key)
            gold=set(ref)-{None}
            extra=len(set(chosen)-gold)
            missing=len(gold-set(chosen))
            exact=int(None not in ref and gold==set(chosen))
            cache[mask]=[success,len(chosen),extra,missing,exact,exact*success,
                         int(success and not extra),int(len(wanted)>12)]
        result[label]=cache[mask]
    return result,masks

FIELDS=('success','actions','extra','missing','exact','exact_success','clean_success','truncated')
def summarize(rows):
    if not rows:return dict(n=0,policies={})
    allpolicies=sorted(set.intersection(*(set(r) for r in rows)))
    totals={}
    manual=np.array([r['manual'][0] for r in rows])
    for name in allpolicies:
        a=np.array([r[name] for r in rows])
        totals[name]={k:int(v) for k,v in zip(FIELDS,a.sum(0))}
        totals[name]['vs_manual_gain']=int(((a[:,0]==1)&(manual==0)).sum())
        totals[name]['vs_manual_loss']=int(((a[:,0]==0)&(manual==1)).sum())
    return dict(n=len(rows),policies=totals)

def fidelity(proposals,shards,ok):
    targets=[r for batch in shards.values() for r in batch if not ok or r['ok']]
    y=np.array([q['y'] for q in targets],dtype=bool)
    result={}
    for name in proposals[0]:
        p=np.array([[v=='1' for v in proposals[q['i']][name]] for q in targets])
        result[name]=dict(exact=int((p==y).all(1).sum()),tp=int((p&y).sum()),
                          fp=int((p&~y).sum()),fn=int((~p&y).sum()))
    return dict(episodes=len(targets),policies=result)

def run(repo):
    s,x,xt,groups,shards=dataset(repo)
    raw={mode:read(mode) for mode in ('all','won')}
    for z in raw.values():verify(z,x,xt,groups,shards)
    report=dict(schema=SCHEMA,groups=len(groups),panels={},details={})
    for split,values in (('train',x),('test',xt)):
        results=[]
        proposals=[]
        for i,z in enumerate(values):
            plans={}
            for mode,v in raw.items():
                p=v['train'][str(i)] if split=='train' else v['holdout'][i]
                plans.update({mode+'_'+k:m for k,m in p.items()})
                if split=='test':
                    for j,dropped in enumerate(v['audit']['sources']):
                        plans[f'{mode}_without_{j}']=dropped['cut']['pred'][i]
            r,masks=offline(s,s.groups[split][i],z,plans)
            results.append(r)
            proposals.append(masks)
        report['panels'][split]=summarize(results)
        report['details'][split]=results
        if split=='test':
            for name,flag in (('same_state',True),('novel_state',False)):
                report['panels'][name]=summarize([r for z,r in zip(xt,results) if (z in x)==flag])
        else:
            report['teacher_agreement']=dict(all=fidelity(proposals,shards,False),won=fidelity(proposals,shards,True))
            report['panels']['after_cold']=summarize([r for i,r in enumerate(results)
                                            if i not in groups[0][1]])
    return report

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo',required=True,type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    out=run(args.repo)
    if args.verify:
        assert out==json.loads((HERE/'results.json').read_text())
        print('verified prefixes, withdrawals, holdout predictions and simulator outcomes')
    else:print(json.dumps(out,sort_keys=True,separators=(',',':')))
