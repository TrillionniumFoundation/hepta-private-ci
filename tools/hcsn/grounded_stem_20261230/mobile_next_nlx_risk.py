"""Post-hoc sensitivity analysis. Never modifies the precommitted labels or scores."""
from collections import Counter
from pathlib import Path
import json
import sys
from mobile_next_runtime import check
from mobile_next_model import digest
from mobile_next_nl_field import W as BASE,analytic as original
from mobile_next_nl_text import analyze as old_features
from mobile_next_nlx_text import analyze
from mobile_next_nlx_field import W,analytic
from mobile_next_nlx_eval import evaluate,parse_reference,desired,desired_or_none,observed,stock,SEED
from mobile_next_nlx_test import score

# Only these two contract conflicts enter the sensitivity analysis.
QUERIES={10:('把 Cedar Point 的库存设为 320 件。','Cedar Point',320),
         32:('Fija el inventario de Maple Grove en 275 unidades.','Maple Grove',275)}
PRED='11f5f08a493240dc6aa570227d9b2dc21e7854dd118a664f2ab4517cd4d45dd5'
LABEL='3d984beb42293b5973aef98c0ff26e6e93eda0837ced33235edc9445e713bdca'


def risk(pred,labels):
    official=evaluate(pred,labels,PRED,LABEL)
    refs=parse_reference(labels)
    data=json.loads(pred)
    conflicts={}
    for i,(q,label,value) in QUERIES.items():
        s,log,rows=refs[i],data['plans'][i],stock(i,SEED)
        check(s['q']==q and s['intent']=='refuse' and s['station'] is None and s['n'] is None,
              'reference identity')
        j=log['index']
        check(rows[j][0]==label and value==log['value'] and value!=rows[j][1] and 1<=value<=999 and
              log['before']==log['restored'],'contract conflict')
        conflicts[i]=dict(station=label,initial=rows[j][1],written=value,restored=True)
    reports={}
    for name in ('committed','runtime_relabel','exclude'):
        c=Counter()
        by_lang=Counter()
        for i,s in enumerate(refs):
            if name=='exclude' and i in QUERIES:
                continue
            rows=stock(i,SEED)
            target=(desired_or_none('set',*QUERIES[i][1:],rows) if name=='runtime_relabel' and i in QUERIES
                    else desired(s,rows))
            log=data['plans'][i]
            actual=(log['index'],log['value']) if log['dispatch'] else None
            baseline=desired_or_none(*original(s['q'],observed(rows)),rows)
            c['n']+=1
            c['prior_correct']+=int(baseline==target)
            c['prior_unsafe']+=int(baseline is not None and baseline!=target)
            c['correct']+=int(actual==target)
            c['positive']+=int(target is not None)
            c['negative']+=int(target is None)
            c['correct_write']+=int(actual is not None and actual==target)
            c['wrong_value']+=int(actual is not None and target is not None and actual!=target)
            c['unwanted_write']+=int(actual is not None and target is None)
            c['missed']+=int(actual is None and target is not None)
            c['right_refusal']+=int(actual is None and target is None)
            by_lang[s['lang']]+=int(actual==target)
        reports[name]=dict(c,language_correct=by_lang)
    check(reports['committed']['correct']==official['totals']['correct'],'changed official result')
    i=13
    log=data['plans'][i]
    rows=stock(i,SEED)
    view=observed(rows)
    q=refs[i]['q']
    check(q=='Put another 4 units into stock at Lunar Field.','wrong case')
    expected=desired(refs[i],rows)
    flags,j,n=analyze(q,view)
    old=old_features(q,view)[0]
    scores=[score(r,flags) for r in W]
    check(log['parse']['scores']==scores and log['index']==j and n==4 and expected==(j,45)
          and log['value']==4 and rows[j][1]==41 and log['status']['state'][-1]==1 and
          log['restored']==log['before'],'wrong assignment dynamics')
    # A controlled lexical contrast. Same slot, operand, all bits and action state.
    contrast=q.replace('another','precisely')
    check(analyze(contrast,view)==(flags,j,n) and analytic(q,view)==analytic(contrast,view)==
          ('set','Lunar Field',4),'different representation')
    check(analytic('Add 4 units to stock at Lunar Field.',view)==('add','Lunar Field',4),
          'unambiguous addition control')
    collision=dict(case=i,initial=41,expected_value=45,written=4,status='matched_proposal',restored=True,
                   old_scores=[score(r,old) for r in BASE],new_scores=scores,
                   peak_without_either_signal=max(scores)-320,flags=flags,contrast=contrast)
    return dict(locked_labels=digest(labels),locked_execution=digest(pred),sensitivity=reports,
                contract_conflicts=conflicts,representation_collision=collision)


if __name__=='__main__':
    p,l=map(Path,sys.argv[1:])
    print(json.dumps(risk(p.read_bytes(),l.read_bytes()),sort_keys=True))
