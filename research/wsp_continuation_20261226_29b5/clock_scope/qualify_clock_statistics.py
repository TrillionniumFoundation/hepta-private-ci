"""Synthetic comparison and paired-variance checks; no model or real holdout."""
from fractions import Fraction as F
import argparse, hashlib, json, time
from pathlib import Path
from clock_gated_statistics import ClockGatedPairStatistics, COHORTS, LAWS, FAMILY_SIZE

def source(p, calls):
    return {"payoff": [["-1",str(1-p)],["1",str(p)]], "mean": str(2*p-1),
            "calls": str(calls), "fees": "0", "completion": "1"}

def record(split, index, probabilities):
    return {"split":split, "index":index, "name":"synthetic/"+split+"/"+str(index),
            "laws":{law:{label:source(p,calls) for label,p,calls in probabilities} for law in LAWS}}

def stats(root):
    return ClockGatedPairStatistics(root,expected_pairs=4,
        evidence_scope="synthetic-component-qualification",candidate_eta="1",
        candidate_bindings={label:{"bytes":4,"sha256":str(i)*64} for i,label in enumerate(("direct","adam","gated_direct","gated_adam"),1)})

def run(root):
    start,cpu=time.perf_counter(),time.process_time(); model=stats(root); checks=0
    p=(("e6",F(1,2),3),("direct",F(9,10),2),("adam",F(4,5),4),("gated_direct",F(1),1),("gated_adam",F(3,4),2))
    for index in range(4):
        bounds=model.accumulate_pair(index,record("iid",index,p),record("ood",index,p))
        for cohort in COHORTS:
            for i,(law,child,parent,metric,_,__) in enumerate(model.coordinate_metadata(cohort)):
                if metric=="risk_functional":continue
                values={label:(2*q-1,F(calls)) for label,q,calls in p}
                exact=values[child][0]-values[parent][0] if metric=="mean" else values[parent][1]-values[child][1]
                assert F(float(bounds[cohort][0][i]))<=exact<=F(float(bounds[cohort][1][i]));checks+=1
    report=model.report()
    assert report['interval_coordinates']==FAMILY_SIZE==15150
    assert len(report['summaries'])==30
    assert len({(s['cohort'],s['law'],s['candidate'],s['parent']) for s in report['summaries']})==30
    for s in report['summaries']:
        values={label:(2*q-1,F(calls),F(-1 if q==1 else 1)) for label,q,calls in p}
        child,parent=values[s['candidate']],values[s['parent']]
        true={'mean':child[0]-parent[0],'calls':parent[1]-child[1],'risk':parent[2]-child[2]}
        true['J']=true['mean']+true['risk']/4+true['calls']/100
        assert all(F(s['lower_bounds'][k])<=true[k] for k in true);checks+=4
    paired=stats(root)
    for index in range(4):
        sign=1 if index%2 else -1
        left=(("e6",F(1,2),3),("direct",F(1,2),3),("adam",F(1,2),3),("gated_direct",F(1+sign,2),3),("gated_adam",F(1-sign,2),3))
        right=(("e6",F(1,2),3),("direct",F(1,2),3),("adam",F(1,2),3),("gated_direct",F(1-sign,2),3),("gated_adam",F(1+sign,2),3))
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
    return {'schema':'hepta.wsp.clock-gated-statistics-qualification.v1','passed':True,
        'interval_enclosures_and_result_checks':checks,'duplicate_pair_rejected':rejected,
        'simultaneous_family_size':FAMILY_SIZE,'comparison_summaries':30,
        'paired_zero_change_variance_upper':variances,
        'source_sha256':hashlib.sha256(Path(__file__).with_name('clock_gated_statistics.py').read_bytes()).hexdigest(),
        'source_statistical_binding':report['binding'],'new_model_forwards':0,'new_worlds':0,
        'real_holdout_reads':0,'wall_seconds':time.perf_counter()-start,'CPU_seconds':time.process_time()-cpu}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-root',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();r=run(a.source_root)
    a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(json.dumps(r,sort_keys=True))

