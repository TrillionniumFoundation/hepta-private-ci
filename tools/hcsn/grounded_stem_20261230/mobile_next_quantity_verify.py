"""Independent expectations and trace checks for the disclosed regression."""
from collections import Counter
import copy
import json
from pathlib import Path
import sys
from mobile_next_quantity_run import (old_inputs,summary,seal,proof,canonical,digest,check,bytes_of,update,total,
                                     cases,table,expected,observed,prior_word)
from mobile_next_quantity_text import analyze
from mobile_next_nlx_text import analyze as old_features
from mobile_next_quantity_field import W,MINIMUM,MARGIN,KINDS
from mobile_next_model import ANDROID,RECEIPT,PARENT


def decoder(view,q,t):
    bits,i,n=analyze(q,view)
    check((bits,i,n)==(t['bits'],t['slot'],t['n']),'actual lexical representation')
    scores=[sum(w*x for w,x in zip(r,bits,strict=True)) for r in W]
    check(t['scores']==scores and len(t['projection'])==64 and 0<=t['error']<1e-6,'physical scores')
    a,b=sorted(scores,reverse=True)[:2]
    if a<MINIMUM or a-b<MARGIN:
        check(t['why']=='intent_refusal' and t['hia']==1,'threshold')
        return ('refuse',None,None)
    k=scores.index(a)
    row=view[i]
    base,reserve=row['stock'],row['reserve']
    v=[n,n+base,base-n,n-reserve][k]
    check(t['value']==v and t['op']==KINDS[k] and t['hia']==3,'operand')
    if not (1<=v<=999 and v!=base):
        check(t['why']=='value_refusal','amount guard')
        return ('refuse',None,None)
    check(t['why']=='parsed','intent')
    return (KINDS[k],row['label'],n)


def verify(r,first,second):
    check(r['type']=='android.quantity.regression.v1' and not r['blind'] and not r['errors'] and
          not r['production'] and r['lock']==seal() and r['proof']==proof(),'execution package')
    model=r['model']
    check((model['parent'],model['android'],model['receipt'])==(PARENT,ANDROID,RECEIPT) and
          model['linguistic']=='d448c1f1a13bd88ac9299c0d8261e38bff2cf683e099545973f8f3fbd24d626a' and
          model['layers']==24 and model['parameters']==100824092,'base family')
    check(len(r['actual'])==72 and len(r['prior'])==108 and r['summary']==summary(r),'denominators')
    mismatch=[]
    old_errors=[]
    for rec,(origin,i,view,q,ref) in zip(r['prior'],old_inputs(first,second),strict=True):
        decoded=decoder(view,q,rec['trace'])
        before=prior_word(q,view)
        check((origin,i)==(rec['source'],rec['case']) and tuple(rec['decision'])==decoded and
              rec['correct']==(decoded==ref) and rec['previous_correct']==(before==ref),'old example')
        if before==ref:
            check(decoded==ref,'semantic regression')
        if decoded!=ref:
            old_errors.append([origin,i])
    initial={}
    controls=Counter()
    unknown=0
    for i,(s,rec) in enumerate(zip(cases(),r['actual'],strict=True)):
        check(rec['case']==i and rec['completed'] and rec['q']==digest(s['q'].encode()) and
              rec['task']==s['task'] and rec['lang']==s['lang'],'identity')
        rows=table(s)
        view=observed(rows)
        decoded=decoder(view,s['q'],rec['parse'])
        k=s['block']
        if k not in initial:
            initial[k]=rec['before']
        check(initial[k]==rec['before'] and rec['before']['file']==digest(bytes_of(rows)) and
              rec['before']['sum']==total(rows),'matched screens')
        truth=expected(s)
        acted=rec['dispatch']
        check(acted==(decoded[0]!='refuse'),'dispatch')
        if s['task'] in ('unknown_modifier','unknown_verb'):
            check(rec['parse']['bits'][10]==1 and not acted,'unknown lexeme')
            unknown+=1
        if not acted:
            check(rec['before']==rec['verified'] and not any(k in rec for k in
                  ('save','status','revoke','undo','restored')),'unmodified')
            actual=None
        else:
            j=rec['index']
            actual=(j,rec['value'])
            check(rec['binding']==3 and rec['edit']['index']==j==rec['parse']['slot'] and
                  rec['save']['index']==6 and rec['undo']['index']==7,'binding')
            changed=update(rows,j,actual[1])
            check(rec['saved']['file']==digest(bytes_of(changed)) and rec['saved']['sum']==total(changed) and
                  rec['saved']['screen']!=rec['before']['screen'] and rec['restored']==rec['before'],'reopen')
            key=[i%3+1,1,(i//3)%2+1]
            check(rec['status']['state']==key+[1,1] and rec['revoke']['state']==key+[2,3] and
                  rec['chain']==digest(canonical([rec[t] for t in ('before','saved','status','restored','revoke')])),
                  'receipt')
        if truth!=actual or s['kind']!=decoded[0]:
            mismatch.append(i)
        controls[s['task']]+=1
    check(len(controls)==12 and set(controls.values())=={6} and unknown==12,'negative grid')
    check(r['calls']==[dict(open=96,close=96,enter=24,tap=24),dict(open=72,close=72,tap=24)],'JVM counts')
    # The former collision now separates, under the same screen and quantity.
    a,b=list(cases())[12:14]
    one,two=r['actual'][12:14]
    view=observed(table(a))
    check(a['source']==13 and old_features(a['q'],view)==old_features(b['q'],view) and
          one['parse']['bits']!=two['parse']['bits'] and one['before']==two['before'] and
          one['index']==two['index'] and (one['value'],two['value'])==(4,45),'original contrast')
    check(not mismatch,'regression failure')
    return dict(old_label_disagreement=old_errors,grid_errors=mismatch,case_counts=controls,
                contrast_scores=[one['parse']['scores'],two['parse']['scores']],unknown_rejections=unknown)


def report(r,first,second):
    checks=verify(r,first,second)
    rejected=0
    for i in range(6):
        alt=copy.deepcopy(r)
        if i==0: alt['actual'].pop()
        if i==1: alt['actual'][13]['value']=4
        if i==2: alt['actual'][1]['restored']['file']='damaged'
        if i==3: alt['actual'][7]['parse']['bits'][10]=0
        if i==4: alt['prior'][0]['trace']['scores'][0]+=1
        if i==5: alt['actual'][5]['verified']['file']='changed'
        try:
            verify(alt,first,second)
        except ValueError:
            rejected+=1
    check(rejected==6,'mutated transcript')
    return dict(checks,rejected_mutations=rejected,summary=r['summary'])


if __name__=='__main__':
    out,first,second=(Path(p).read_bytes() for p in sys.argv[1:])
    print(json.dumps(report(json.loads(out),first,second),sort_keys=True))
