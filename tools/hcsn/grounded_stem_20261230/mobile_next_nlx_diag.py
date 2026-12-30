"""Supplementary post-score diagnostic. No UI interaction or parameter adjustment."""
from collections import Counter
import json
from pathlib import Path
import sys
import tempfile
from mobile_next_runtime import offline,check
from mobile_next_model import canonical,digest
from mobile_next_nl_field import Linguistic as Original,W as OLD,MINIMUM,MARGIN,KINDS
from mobile_next_nlx_eval import evaluate,parse_reference,desired,observed
from mobile_next_nlx_trial import SEED,stock


def command(bits,matrix,slot,n,rows):
    values=[sum(a*b for a,b in zip(bits,w,strict=True)) for w in matrix]
    z=sorted(values,reverse=True)
    if z[0]<MINIMUM or z[0]-z[1]<MARGIN:
        return None
    check(slot in range(6) and n in range(1,1000),'accepted invalid operands')
    a,b=rows[slot][1:3]
    v=(n,n+a,a-n,n-b)[values.index(z[0])]
    return (slot,v) if 1<=v<=999 and v!=a else None


def diagnostics(repo,raw_pred,raw_label,report):
    offline()
    check(evaluate(raw_pred,raw_label,report['prediction_sha256'],report['reference_sha256'])==report,'score')
    data=json.loads(raw_pred)
    refs=parse_reference(raw_label)
    check(not data['errors'] and all(u['completed'] for u in data['plans']),'unfinished run')
    methods=('old_physical','new_text_old_rows','observed','new_rows_without_domain','new_rows_without_directive')
    trials={k:Counter() for k in methods}
    paired={k:Counter() for k in ('text_change','coefficient_change','combined')}
    projections=[]
    incorrect=[]
    supports=Counter()
    with tempfile.TemporaryDirectory(prefix='mobile-next-') as d:
        original=Original(repo,Path(d))
        check(original.info['linguistic']=='103518fb47d0325f971bfc7859947c39ddb519cdc32091d8652c69ca5f7b844d',
              'original language child')
        from mobile_next_nlx_field import W as NEW
        for i,s in enumerate(refs):
            rows=stock(i,SEED)
            truth=desired(s,rows)
            before,old=original.linguistic(s['q'],observed(rows))
            projections.append(old['projection'])
            old_cmd=(old['slot'],before[1]) if before else None
            check(old_cmd==command(old['bits'],OLD,old['slot'],old['n'],rows),'old projection')
            log=data['plans'][i]
            f=log['parse']
            bits=f['bits']
            slot,n=f['slot'],f['n']
            new_cmd=(log['index'],log['value']) if log['dispatch'] else None
            check(new_cmd==command(bits,NEW,slot,n,rows),'new projection')
            draft=command(bits[:12],OLD,slot,n,rows)
            variants=(old_cmd,draft,new_cmd,command(bits[:12]+[0,bits[13]],NEW,slot,n,rows),
                      command(bits[:13]+[0],NEW,slot,n,rows))
            for method,cmd in zip(methods,variants,strict=True):
                t=trials[method]
                t['total']+=1
                t['correct']+=int(cmd==truth)
                t['writes']+=int(cmd is not None)
                t['wrong_actions']+=int(cmd is not None and cmd!=truth)
                t['missed']+=int(cmd is None and truth is not None)
            check((old_cmd==truth)==report['traces'][i]['prior'],'old replay')
            for name,left,right in (('text_change',old_cmd,draft),('coefficient_change',draft,new_cmd),
                                    ('combined',old_cmd,new_cmd)):
                paired[name]['gains']+=int(left!=truth and right==truth)
                paired[name]['losses']+=int(left==truth and right!=truth)
            if old_cmd is None and new_cmd is not None:
                supports['new_actions']+=1
                supports['with_unknown']+=int(bits[8])
                supports['incorrect']+=int(new_cmd!=truth)
            if new_cmd!=truth:
                incorrect.append(dict(case=i,intent=s['intent'],language=s['lang'],
                                      wrong_action=new_cmd is not None,why=f['why'],flags=bits,
                                      internally_matched=bool(log.get('status',{}).get('state',[0])[-1]==1)))
    return dict(original_projections=digest(canonical(projections)),original_examples=len(projections),
                methods=trials,pairs=paired,changed=supports,errors=incorrect,
                source=report['prediction_sha256'])


if __name__=='__main__':
    src,pred,labels,score=map(Path,sys.argv[1:])
    print(json.dumps(diagnostics(src,pred.read_bytes(),labels.read_bytes(),json.loads(score.read_bytes())),
                     sort_keys=True))
