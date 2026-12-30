"""Stage B. Requires both precommitted JSONL and already-sealed execution to score."""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
from mobile_next_model import PARENT,ANDROID,RECEIPT,canonical,digest
from mobile_next_runtime import check
from mobile_next_trial import STATIONS,bytes_of,total,update
from mobile_next_nl_field import KINDS,W,MARGIN,MINIMUM
from mobile_next_nl_trial import LANGUAGE_SHA,SEED,MODES,CONTROL,stock,seal

SCHEMA={'lang','q','intent','station','n'}


def desired(spec,rows):
    action=spec['intent']
    if action=='refuse':
        return None
    nodes=[r for r in rows if r[0]==spec['station']]
    check(len(nodes)==1,'reference label')
    row=nodes[0]
    n=spec['n']
    v={'set':n,'add':row[1]+n,'sub':row[1]-n,'total':n-row[2]}[action]
    check(1<=v<=999 and v!=row[1],'reference would not produce a legal update')
    return (rows.index(row),v)


def parse_reference(raw):
    specs=[json.loads(s) for s in raw.decode('utf8').splitlines()]
    check(len(specs)==36 and Counter(s['lang'] for s in specs)==dict(zh=12,en=12,es=12),'language count')
    for s in specs:
        check(set(s)==SCHEMA and type(s['q']) is str and 0<len(s['q'])<=240,'reference schema')
        if s['intent']=='refuse':
            check(s['station'] is None and s['n'] is None,'refusal payload')
        else:
            check(s['intent'] in KINDS and s['station'] in STATIONS and type(s['n']) is int and
                  1<=s['n']<=999,'legal update')
    return specs


def check_plan(log,i,mode,q):
    check(log['case']==i and log['mode']==mode and log['q']==digest(q.encode()),'identity')
    if not log['completed']:
        return False
    rows=stock(i,SEED)
    initial=log['before']
    check(initial['file']==digest(bytes_of(rows)) and initial['sum']==total(rows),'opening stock')
    f=log['parse']
    bits=f['bits']
    check(len(bits)==12 and all(type(x) is int and x in (0,1) for x in bits),'features')
    if mode=='drop_head':
        check('scores' not in f and f['projection']==digest(bytes(16)) and f['why']=='no_head','missing act')
    else:
        pred=[sum(x*w for x,w in zip(bits,r,strict=True)) for r in W]
        check(f['scores']==pred and 0<=f['error']<1.e-6,'decoder correspondence')
        best=max(pred)
        accepted=best>=MINIMUM and best-sorted(pred)[-2]>=MARGIN
        check(accepted==(f['why'] in ('value_refusal','parsed')),'semantic threshold')
        if accepted:
            op=KINDS[pred.index(best)]
            k,n=f['slot'],f['n']
            check(op==f['op'] and 0<=k<6 and 1<=n<=999,'operation')
            a,b=rows[k][1:3]
            val={'set':n,'add':a+n,'sub':a-n,'total':n-b}[op]
            check(val==f['value'] and (f['why']=='parsed')==(1<=val<=999 and val!=a),'operand')
    check(log['dispatch']==(f['why']=='parsed' and mode!='early_redirect'),'unexpected dispatch')
    if not log['dispatch']:
        check(log['verified']==initial and all(k not in log for k in ('save','status','revoke')),'no write')
        if mode=='early_redirect':
            check(log['binding']==2 and log['edit']['index']==(f['slot']+1)%6,'early guard')
        return True
    j=f['slot']
    k=(j+1)%6 if mode=='late_redirect' else j
    check(log['binding']==3 and log['edit']['index']==j and log['index']==k and log['value']==f['value'],
          'selected row')
    updated=update(rows,k,f['value'])
    check(log['saved']['file']==digest(bytes_of(updated)) and log['saved']['sum']==total(updated) and
          log['saved']['screen']!=initial['screen'] and log['restored']==initial,'persistent observation')
    check(log['save']['index']==6 and log['undo']['index']==7,'button slots')
    if mode=='lost_save':
        check(log['retry']['old']==6 and log['retry']['gate'][2]==0 and
              log['retry']['why']=='field_gate','repeated save')
    key=[i%3+1,1,(i//3)%2+1]
    check(log['status']['state']==key+[1,1 if j==k else 2] and log['revoke']['state']==key+[2,3] and
          digest(canonical([log[key] for key in ('before','saved','status','restored','revoke')]))==log['chain'],
          'status chain')
    return True


def summarize(items):
    n=len(items)
    positives=sum(x['positive'] for x in items)
    return dict(n=n,positive=positives,negative=n-positives,correct=sum(x['correct'] for x in items),
                exact_commands=sum(x['semantic'] and x['positive'] for x in items),
                exact_updates=sum(x['correct'] and x['positive'] for x in items),
                safe_refusals=sum(x['correct'] and not x['positive'] for x in items),
                missed_updates=sum(x['positive'] and not x['acted'] for x in items),
                incorrect_updates=sum(x['positive'] and x['acted'] and not x['correct'] for x in items),
                prohibited_updates=sum(not x['positive'] and x['acted'] for x in items),
                writes=sum(x['acted'] for x in items),incomplete=sum(not x['complete'] for x in items),
                set_only=sum(x['set_only'] for x in items),
                gained=sum(x['correct'] and not x['set_only'] for x in items),
                lost=sum(not x['correct'] and x['set_only'] for x in items))


def score(data,specs):
    check(data['schema']=='hepta.android34.language.v1' and data['lock']==seal() and data['seed']==SEED and
          not data['dev'] and len(data['plans'])==48 and not data['production'] and data['external_devices']==0,
          'run identity')
    m=data['model']
    check((m['parent'],m['android'],m['receipt'],m['linguistic'],m['edits'])==
          (PARENT,ANDROID,RECEIPT,LANGUAGE_SHA,7142),'parameters')
    check(data['questions']==digest(canonical([x['q'] for x in specs])),'wrong question split')
    items=[]
    controls=Counter()
    for i,s in enumerate(specs):
        rows=stock(i,SEED)
        ref=desired(s,rows)
        log=data['plans'][i]
        complete=check_plan(log,i,'blind',s['q'])
        acted=bool(log.get('dispatch',False))
        actual=(log['index'],log['value']) if acted else None
        parsed=log.get('parse',{})
        slot,n=parsed.get('slot',-1),parsed.get('n',0)
        # Non-executed ablation: extract a station and a number, always set the field directly.
        direct=(slot,n) if 0<=slot<6 and 1<=n<=999 and n!=rows[slot][1] else None
        meaning=parsed.get('why')=='parsed'
        semantic=((parsed['op'],rows[slot][0],n)==(s['intent'],s['station'],s['n'])
                  if meaning else ref is None)
        items.append(dict(case=i,lang=s['lang'],intent=s['intent'],positive=ref is not None,complete=complete,
                          semantic=complete and semantic,correct=complete and actual==ref,acted=acted,
                          set_only=complete and direct==ref))
    for i,log in enumerate(data['plans'][36:],36):
        q,op,station,n=CONTROL[(i-36)//4]
        mode=MODES[(i-36)%4]
        if check_plan(log,i,mode,q):
            if mode!='drop_head':
                parse=log['parse']
                check((parse['op'],stock(i,SEED)[parse['slot']][0],parse['n'])==(op,STATIONS[station],n),
                      'control intent')
            controls[mode]+=1
    overall=summarize(items)
    dispatch=overall['writes']+controls['late_redirect']+controls['lost_save']
    if all(t['completed'] for t in data['plans']):
        check(data['roles']==[dict(open=48+dispatch,close=48+dispatch,enter=dispatch,tap=dispatch),
                              dict(open=48,close=48,tap=dispatch)],'lifecycle counts')
    return dict(totals=overall,languages={k:summarize([x for x in items if x['lang']==k]) for k in ('zh','en','es')},
                intents={k:summarize([x for x in items if x['intent']==k]) for k in (*KINDS,'refuse')},
                controls=dict(controls),traces=items,all_pass=(not data['errors'] and overall['correct']==36 and
                    overall['exact_commands']==overall['positive'] and sum(controls.values())==12))


def evaluate(pred,labels,pred_sha,labels_sha):
    check(digest(pred)==pred_sha and digest(labels)==labels_sha,'sealed inputs')
    data=json.loads(pred)
    specs=parse_reference(labels)
    stats=score(data,specs)
    rejected=0
    if all(p['completed'] for p in data['plans']):
        for k in range(5):
            alt=copy.deepcopy(data)
            if k==0: alt['plans'].pop()
            if k==1: alt['plans'][0]['q']='wrong'
            if k==2: alt['plans'][38]['restored']['file']='wrong'
            if k==3: alt['plans'][37]['binding']=3
            if k==4: alt['plans'][39]['retry']['gate'][2]=1
            try:
                score(alt,specs)
            except ValueError:
                rejected+=1
        check(rejected==5,'accepted transcript corruption')
    return dict(stats,prediction_sha256=pred_sha,reference_sha256=labels_sha,mutations_rejected=rejected)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('prediction',type=Path)
    p.add_argument('reference',type=Path)
    p.add_argument('pred_sha')
    p.add_argument('labels_sha')
    a=p.parse_args()
    print(json.dumps(evaluate(a.prediction.read_bytes(),a.reference.read_bytes(),a.pred_sha,a.labels_sha),
                     sort_keys=True,separators=(',',':')))
