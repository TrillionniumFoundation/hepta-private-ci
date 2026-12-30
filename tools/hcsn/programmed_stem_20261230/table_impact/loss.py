"""Post-hoc aggregate diagnosis. Rebuild the same forecasts without any new selector."""
from collections import Counter
from impact import HERE,ARMS,FAMILIES,LOCK,need,json,sha256,sys
from measure import data,process,labels,prep,Values,normalized

PINS={'test':'02879c25c8fd4cf5145126d9e89b876355b114648e263ad1d578acd051452148',
      'dev':'dace8204acbb72d1af065a8ac92b09f0d859cc2de83a4602b3cf9b2a81e2b888',
      'train':'0be602e679787c28755a402c1bbcbdb219e7c00d76f85ca978000b5648dad2c3'}


def witnesses():
    # A count can equal a minimum by coincidence. Neither example uses external records.
    v=Values(['text','real','real'],[['A',2,9],['A',7,11],['B',0,5]])
    for requested,chosen,j,reason in [('A','A',2,None),('B','C',1,'empty')]:
        ans,_=v.attempt((2,1,[(0,0,requested)]))
        old,_=v.attempt((3,j,[(0,0,chosen)]))
        new,why=v.attempt((2,j,[(0,0,chosen)]))
        need(old==ans and old!=new and why==reason)
    return 2


def audit(split):
    raw=(HERE/(split.upper()+'.json')).read_bytes()
    need(sha256(raw).hexdigest()==PINS[split])
    base=json.loads(raw)
    need(sha256(LOCK).hexdigest()==base['lock'])
    samples,tables,identities=data(split)
    predictions,notes,ids,_,active=process(samples,tables)
    need(notes['commits']==base['notes']['commits'] and identities==base['members'])
    refs=list(labels(samples))
    values=prep(tables)
    findings={}
    for f in FAMILIES:
        p=predictions[f]
        groups={}
        for j in (1,2):
            arm=ARMS[j]
            counts=Counter()
            for i,flag in enumerate(active):
                if not flag or p[0][i]==p[j][i]:continue
                old,new=p[0][i],p[j][i]
                vt=values[ids[i]]
                ref=refs[i]
                target,why=vt.attempt(ref)
                if why is not None or target!=vt.attempt(old)[0]:continue
                got,reason=vt.attempt(new)
                if target==got:continue
                y=normalized(ref,vt.types)
                u=normalized(old,vt.types)
                v=normalized(new,vt.types)
                counts['lost']+=1
                counts[reason or 'different_result']+=1
                counts['was_row_count']+=old[0]==3
                counts['became_minimum']+=new[0]==2
                counts['only_operation_changed']+=old[1:]==new[1:]
                counts['old_structure_correct']+=u==y
                counts['old_column_correct']+=u[1]==y[1]
                counts['old_conditions_correct']+=u[2]==y[2]
                counts['new_operation_correct']+=v[0]==y[0]
                counts['new_structure_correct']+=v==y
                if not reason:
                    counts['comparable_wrong_column']+=v[1]!=y[1]
                    counts['comparable_wrong_conditions']+=v[2]!=y[2]
                    counts['comparable_same_as_other_family']=int(counts['comparable_same_as_other_family'])+int(
                        all(predictions[g][0][i]==old and predictions[g][j][i]==new for g in FAMILIES))
                counts['same_predictions_for_both_edits']+=p[1][i]==p[2][i]
            edge=base['scores'][f]['edges']['parent_to_'+arm]
            need(counts['lost']==edge['loss'][-1] and counts['different_result']==edge['common_value'][2])
            groups[arm]=counts
        findings[f]=groups
    return dict(report=PINS[split],post_hoc=True,losses=findings,witnesses=witnesses())


if __name__=='__main__':
    need(sys.argv[1:] in (['test'],['dev'],['train','--confirmed-train']))
    print(json.dumps(audit(sys.argv[1]),sort_keys=True,indent=1))
