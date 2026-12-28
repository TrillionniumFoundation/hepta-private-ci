"""Aggregate the protected tree comparisons and apply a separate action-type constraint."""
from analysis import *
from cubes import BUDGETS

def summarize(panel,key,entries):
    assert len(entries)==(20 if panel=='agent' else 10)
    assert [r['fold'] for r in entries]==list(range(len(entries)))
    result=dict(base_hits=sum(r['baseline']['hits'] for r in entries),
                base_fit_ns=sum(r['base_ns'] for r in entries),
                old=sum(r['old'] for r in entries),new=sum(r['new'] for r in entries))
    for name in ('direct96','bp96'):
        global_=[r['global_models'][name] for r in entries]
        g=dict(fit_ns=sum(z['fit_ns'] for z in global_),
               unconstrained_old_changes=sum(z['old_changes'] for z in global_),
               unconstrained_hits=sum(z['held']['hits'] for z in global_),
               max_point_extra_bytes=max(z['point']['parameter_bytes'] for z in global_),
               max_point_keytable_bytes=max(z['point']['sparse_bytes'] for z in global_),
               max_point_units=max(z['point']['units'] for z in global_))
        result[name]=g
        prev=None
        for width in map(str,BUDGETS):
            covers=[r['covers'][width] for r in entries]
            vals=[z['models'][name] for z in covers]
            assert all(a['old_changes']==0 for a in vals)
            if width=='exact':
                assert all(a['test_mask']==0 for a in covers)
                assert all(a['hits']==b['held']['hits'] for a,b in zip(vals,global_))
            else:assert all(a['leaves']<=int(width) for a in covers)
            if prev is not None:
                assert all(b['test_mask']<=a['test_mask'] and b['new_mask']<=a['new_mask'] for a,b in zip(prev,covers))
            prev=covers
            c={k:sum(a[k] for a in covers) for k in ('test_mask','new_mask','build_ns','dense_ns','tree_ns')}
            for k in ('hits','old_changes','alarm','novel_held','new_hits','dense_choice_ns','sparse_choice_ns'):
                if vals[0][k] is not None:c[k]=sum(a[k] for a in vals)
            c['max_leaves']=max(a['leaves'] for a in covers)
            c['min_leaves']=min(a['leaves'] for a in covers)
            c['max_tree_model_bytes']=max(a['tree_bytes']+v['base_teacher_bytes'] for a,v in zip(covers,vals))
            # Count explicit, unshared Q24 gate coefficients and sum weights, 268 gate thresholds.
            c['max_neural_model_bytes']=max((a['leaves']*63+268)*4+v['base_teacher_bytes'] for a,v in zip(covers,vals))
            c['cpu_sparse_ns']=g['fit_ns']+c['build_ns']+c['tree_ns']+c['sparse_choice_ns']
            c['cpu_dense_ns']=g['fit_ns']+c['build_ns']+c['dense_ns']+c['dense_choice_ns']
            g[width]=c
    return result

def preserve_action():
    # Exploratory post-processing on first-stage float outputs. Check Q24 agreement when possible.
    x,y,folds,group=cases('agent')
    first=load('agent')
    cube=load('cubes_agent')['-1']
    frozen_q24=load('support_agent')
    pred={name:np.full(len(y),-1) for name in ['frozen','direct96','bp96']}
    checks={name:0 for name in pred}
    for f,_,te in folds:
        for name in pred:
            p=decode(first[f]['models'][name]['held_pred'],len(te))
            pred[name][te]=p
            if name=='frozen':
                checks[name]+=int(np.array_equal(p,decode(frozen_q24[f]['tasks']['frozen']['report']['held'],len(te))))
            else:
                exact=cube[f]['covers']['exact']['models'][name]
                checks[name]+=int(sha([p])==exact['pred_sha'])
    base=pred['frozen']
    result={}
    for name,p in pred.items():
        # Never initiate an action on a baseline null row. Preserve action occurrence either way.
        allowed=(base!=0)&(p!=0)
        hard=np.where(allowed,p,base)
        assert np.array_equal(hard!=0,base!=0)
        result[name]=describe('agent',y,group,hard,base)
        result[name]['q24_same_folds']=checks[name]
        assert result[name]['false_sends']==1009 and result[name]['missed_sends']==2569
    return result

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    data={panel:{k:summarize(panel,k,z) for k,z in load('cubes_'+panel).items()} for panel in ('agent','digits')}
    data['action_preservation']=preserve_action()
    if args.verify:
        assert data==load('ledger')
        print('verified ledger')
    else:print(json.dumps(data,sort_keys=True,indent=2))
