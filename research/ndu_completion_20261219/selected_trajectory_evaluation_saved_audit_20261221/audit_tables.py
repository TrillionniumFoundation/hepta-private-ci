"""Independent table/key audit; strict signs use the published F64 arrays."""
import math
import numpy as np
from audit_common import (BASELINES,FEE,METRICS,N,POLICIES,SEEDS,arrays,modes,read,require)


def retained(path,ids,labels):
    data=arrays(path)
    require(set(data)=={'id','label',*METRICS,'route_probability'} and data['id'].dtype==np.int64
            and data['label'].dtype==np.int64 and np.array_equal(data['id'],ids)
            and np.array_equal(data['label'],labels),'Scored array identity/inventory')
    values={k:data[k] for k in (*METRICS,'route_probability')}
    for key,value in values.items():
        require(value.dtype==np.float64 and value.shape==((N,5) if key=='route_probability' else (N,))
                and np.isfinite(value).all(),'Scored array layout')
    require(np.array_equal(values['utility'],values['quality']-FEE*values['macs'])
            and ((values['macs']>=0)&(values['macs']<=18000)).all()
            and (values['route_probability']>=0).all()
            and np.max(np.abs(values['route_probability'].sum(-1)-1))<=2e-13,'Saved score algebra')
    return values


def index(rows,keys,expected):
    result={}
    for row in rows:
        key=tuple(row[k] for k in keys)
        require(key not in result,'Duplicate descriptive row')
        result[key]=row
    require(set(result)==set(expected),'Descriptive key inventory')
    return result


def mean(values):
    return math.fsum(map(float,values))/len(values)


def summary(row,values,positions,checks,tag):
    require(row['n']==len(positions),'Summary count')
    for key in METRICS:
        if not positions:
            require(row[key] is None,'Empty summary must be null')
        else:
            checks.numeric(tag+'/'+key,row[key],mean(values[key][positions]),key)
    if positions:
        checks.numeric(tag+'/routes',row['route_probability'],
                       [mean(values['route_probability'][positions,r]) for r in range(5)])
    else:
        require(row['route_probability'] is None,'Empty route summary')


def difference(row,delta,positions,checks,tag):
    require(set(row)==set(METRICS),'Pair metric inventory')
    for key in METRICS:
        item,values=row[key],delta[key][positions]
        require(set(item)=={'mean','minimum','maximum','positive','negative','zero','n','higher_is_better'}
                and item['n']==len(values) and item['higher_is_better']==(key in ('quality','utility','text_accuracy')),
                'Pair metric metadata')
        signs={name:sum(bool(v>0) if name=='positive' else bool(v<0) if name=='negative' else bool(v==0)
                        for v in values) for name in ('positive','negative','zero')}
        require(all(item[k]==v for k,v in signs.items()) and sum(signs.values())==len(values),'Strict F64 signs')
        if len(values):
            checks.numeric(tag+'/'+key+'/mean',item['mean'],mean(values),key)
            checks.numeric(tag+'/'+key+'/minimum',item['minimum'],min(map(float,values)),key,exact=True)
            checks.numeric(tag+'/'+key+'/maximum',item['maximum'],max(map(float,values)),key,exact=True)
        else:
            require(all(item[k] is None for k in ('mean','minimum','maximum')),'Empty pair moments')


def tables(root,groups,ids,labels,training,original_training,checks):
    expected={(s,p,m) for s in SEEDS for p in (*POLICIES,*BASELINES) for m in modes(p)}
    require(set(groups)==expected and len(groups)==75,'75 saved group inventory')
    groups=dict(groups)
    # This is the specified saved-F64 reduction, used only for exact pair/sign consistency.
    # Independent fsum reduction is separately used for table means and law recomputation.
    for p in (*POLICIES,*BASELINES):
        for m in modes(p):
            groups[('pooled',p,m)]={k:np.mean(np.stack([groups[(s,p,m)][k] for s in SEEDS]),axis=0)
                                   for k in (*METRICS,'route_probability')}
    positions=list(range(N));by_class={d:np.flatnonzero(labels==d).tolist() for d in range(10)}
    for policies,prefix,source in ((POLICIES,'','new_fixed_final'),(BASELINES,'retained_','retained_scored_arrays')):
        keys={(s,p,m) for s in (*SEEDS,'pooled') for p in policies for m in modes(p)}
        rows=index(read(root/(prefix+'policy_summary.json')),('seed','policy','mode'),keys)
        classes=index(read(root/(prefix+'class_summary.json')),('seed','policy','mode','digit'),
                      {(*key,d) for key in keys for d in range(10)})
        for key,row in rows.items():
            require(row['source']==source,'Summary provenance')
            summary(row,groups[key],positions,checks,str(key))
            for d in range(10):
                cr=classes[(*key,d)];require(cr['source']==source,'Class provenance')
                summary(cr,groups[key],by_class[d],checks,str((*key,d)))
    specs={(s,p,m,b,'fixed' if b in ('static_T','initial_static_T') and m!='actual' else m)
           for s in (*SEEDS,'pooled') for p in POLICIES for m in modes(p) for b in BASELINES}
    keys=('seed','policy','mode','comparator','comparator_mode')
    pairs=index(read(root/'paired_summary.json'),keys,specs)
    classes=index(read(root/'paired_classes.json'),(*keys,'digit'),{(*key,d) for key in specs for d in range(10)})
    for key in sorted(specs,key=str):
        s,p,m,b,bm=key;tag='/'.join(map(str,key))
        left,right=groups[(s,p,m)],groups[(s,b,bm)]
        delta={k:left[k]-right[k] for k in (*METRICS,'route_probability')}
        name=f'paired/{s}_{p}_{m}_minus_{b}_{bm}.npz'
        saved=arrays(root/name)
        require(set(saved)=={'id','label',*('delta_'+k for k in delta)}
                and np.array_equal(saved['id'],ids) and np.array_equal(saved['label'],labels),'Pair array inventory/IDs')
        for k in delta:
            require(saved['delta_'+k].dtype==np.float64,'Pair F64 dtype')
            checks.numeric(tag+'/'+k+'/array',saved['delta_'+k],delta[k],k,exact=True)
        row=pairs[key]
        require(row['per_input_file']==name and row['comparator_source']=='previously_closed_fulltree_study'
                and row['sign_rule']=='strict saved float64 sign; zero tolerance is 0','Pair provenance')
        difference(row['metrics'],delta,positions,checks,tag)
        for d in range(10):
            cr=classes[(*key,d)]
            require(cr['per_input_file']==name and cr['sign_rule']==row['sign_rule']
                    and cr['comparator_source']==row['comparator_source'],'Class pair provenance')
            difference(cr['metrics'],delta,by_class[d],checks,tag+'/class'+str(d))
    gap_keys={(s,p,t,m) for s in SEEDS for p in POLICIES for t in ('initial','final') for m in ('stochastic','greedy')}
    gaps=index(read(root/'train_validation_gap.json'),('seed','training_arm','stage','validation_mode'),gap_keys)
    require(training['completed_updates']==5400 and training['totals']==original_training['totals'],'Training totals copied')
    for key,row in gaps.items():
        s,p,stage,m=key;fit=training['fits'][f'{s}_{p}']
        original=original_training['initials'][str(s)]['training_summary'] if stage=='initial' else original_training['runs'][f'{s}_{p}']['final_training']
        require(fit['completed_updates']==600 and fit[stage+'_training']==original,'Training summary provenance')
        values={k:original[m+'_'+k] for k in ('quality','utility','macs')}
        policy='initial_dynamic' if stage=='initial' else p
        require(row['validation_policy']==policy and row['train_rows']==1078 and row['validation_rows']==N
                and row['training']==values,'Training/development mapping')
        summary(row['validation'],groups[(s,policy,m)],positions,checks,str(key)+'/development')
        for k,v in values.items():
            checks.numeric(str(key)+'/gap/'+k,row['train_minus_validation'][k],v-mean(groups[(s,policy,m)][k]),k)
    context=read(root/'training_context.json')
    require(context['fits']==training['fits'] and context['totals']==training['totals']
            and context['diagnostic_forward_macs']==training['diagnostic_forward_macs']
            and context['backward_macs'] is None and context['old_models_reexecuted']==0
            and context['inference_latency_claimed'] is False,'Training context scope')
    return dict(new_groups=27,retained_groups=48,policy_summary_rows=100,class_summary_rows=1000,
                paired_rows=len(pairs),paired_class_rows=len(classes),train_development_rows=len(gaps))
