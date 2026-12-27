"""Synthetic comparison and paired-variance checks; no model or real holdout."""
from fractions import Fraction as F
import argparse, hashlib, json, time
from pathlib import Path
from nine_readout_statistics import NineReadoutPairStatistics, COHORTS, LAWS, FAMILY_SIZE, COHORT_ETA_TEXT, CANDIDATES, POLICIES

def source(p, calls):
    return {"payoff": [["-1",str(1-p)],["1",str(p)]], "mean": str(2*p-1),
            "calls": str(calls), "fees": "0", "completion": "1"}

def record(split, index, probabilities):
    return {"split":split, "index":index, "name":"synthetic/"+split+"/"+str(index),
            "laws":{law:{label:source(p,calls) for label,p,calls in probabilities} for law in LAWS}}

def stats(root):
    return NineReadoutPairStatistics(root,expected_pairs=4,
        evidence_scope="synthetic-component-qualification",candidate_eta=COHORT_ETA_TEXT.copy(),
        candidate_bindings={label:{"bytes":4,"sha256":str(i)*64} for i,label in enumerate(CANDIDATES,1)})

def run(root):
    start,cpu=time.perf_counter(),time.process_time(); model=stats(root); checks=0
    p=tuple((label,F(i+1,10) if i<8 else F(1),1+i%7) for i,label in enumerate(POLICIES))
    for index in range(4):
        bounds=model.accumulate_pair(index,record("iid",index,p),record("ood",index,p))
        for cohort in COHORTS:
            for i,(law,child,parent,metric,_,__) in enumerate(model.coordinate_metadata(cohort)):
                if metric=="risk_functional":continue
                values={label:(2*q-1,F(calls)) for label,q,calls in p}
                exact=values[child][0]-values[parent][0] if metric=="mean" else values[parent][1]-values[child][1]
                assert F(float(bounds[cohort][0][i]))<=exact<=F(float(bounds[cohort][1][i]));checks+=1
    report=model.report()
    assert report['interval_coordinates']==FAMILY_SIZE==109080
    assert len(report['summaries'])==216
    assert len({(s['cohort'],s['law'],s['candidate'],s['parent']) for s in report['summaries']})==216
    for s in report['summaries']:
        values={label:(2*q-1,F(calls),F(-1 if q==1 else 1)) for label,q,calls in p}
        child,parent=values[s['candidate']],values[s['parent']]
        true={'mean':child[0]-parent[0],'calls':parent[1]-child[1],'risk':parent[2]-child[2]}
        true['J']=true['mean']+true['risk']/4+true['calls']/100
        assert all(F(s['lower_bounds'][k])<=true[k] for k in true);checks+=4
    paired=stats(root)
    for index in range(4):
        sign=1 if index%2 else -1
        left=tuple((label,F(1+(sign if i%2 else -sign),2),3) for i,label in enumerate(POLICIES))
        right=tuple((label,F(1-(sign if i%2 else -sign),2),3) for i,label in enumerate(POLICIES))
        paired.accumulate_pair(index,record('iid',index,left),record('ood',index,right))
    variances=[]
    for i,(law,child,parent,metric,_,__) in enumerate(paired.coordinate_metadata('pooled')):
        if metric!='mean':continue
        mean,variance=paired.moments['pooled'].scalar(i)
        # MomentBounds stores directed fixed-point endpoints. A zero interval
        # occupies at most one integer quantum on either side of zero.
        quantum=F(1,paired.moments['pooled'].scale)
        assert abs(mean)<=quantum and variance<=F(4,3)*quantum*quantum
        variances.append(str(variance));checks+=1
    rejected=False
    try:model.accumulate_pair(0,record('iid',0,p),record('ood',0,p))
    except ValueError:rejected=True
    assert rejected
    # Exercise nonzero candidate hinge values at the newly calibrated eta.
    # The original +/-1 fixtures alone would have zero hinge above eta>1.
    tail=stats(root)
    probabilities={label:F(i+1,11) for i,label in enumerate(POLICIES)}
    loss={c:tail.grid[c][-1]-F(1,1<<39) for c in ('iid','ood')}
    def tail_record(split):
        return {'split':split,'index':0,'name':'synthetic/nonzero-hinge/'+split,
            'laws':{law:{label:{'payoff':[['1',str(p)],[str(-loss[split]),str(1-p)]],
                'mean':str(p-(1-p)*loss[split]),'calls':'3','fees':'0','completion':'1'}
                for label,p in probabilities.items()} for law in LAWS}}
    bounds=tail.accumulate_pair(0,tail_record('iid'),tail_record('ood'))
    hinge_checks=0
    for cohort in COHORTS:
        domains=('iid','ood') if cohort=='pooled' else (cohort,)
        for i,(law,child,parent,metric,theta,eta) in enumerate(tail.coordinate_metadata(cohort)):
            exact=F()
            for domain in domains:
                L=loss[domain];p=probabilities[parent];q=probabilities[child]
                if metric=='risk_functional':
                    parent_phi=theta+20*(p*max(-1-theta,0)+(1-p)*max(L-theta,0))
                    child_phi=eta+20*(q*max(-1-eta,0)+(1-q)*max(L-eta,0))
                    value=parent_phi-child_phi
                    assert L>eta
                elif metric=='mean':value=(q-p)*(1+L)
                else:value=F()
                exact+=value/len(domains)
            assert F(float(bounds[cohort][0][i]))<=exact<=F(float(bounds[cohort][1][i]))
            hinge_checks+=1
    assert hinge_checks==FAMILY_SIZE
    checks+=hinge_checks
    return {'schema':'hepta.wsp.nine-readout-statistics-qualification.v1','passed':True,
        'interval_enclosures_and_result_checks':checks,'duplicate_pair_rejected':rejected,
        'nonzero_hinge_coordinate_checks':hinge_checks,
        'simultaneous_family_size':FAMILY_SIZE,'comparison_summaries':216,
        'paired_zero_change_variance_upper':variances,
        'source_sha256':hashlib.sha256(Path(__file__).with_name('nine_readout_statistics.py').read_bytes()).hexdigest(),
        'source_statistical_binding':report['binding'],'new_model_forwards':0,'new_worlds':0,
        'real_holdout_reads':0,'wall_seconds':time.perf_counter()-start,'CPU_seconds':time.process_time()-cpu}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-root',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();r=run(a.source_root)
    a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(json.dumps(r,sort_keys=True))

