"""Read-only audit; no RNG, Actor, gradient or candidate selection."""
import collections,gzip,hashlib,json,math,resource,sys,time,zipfile
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import io_tools as c
HERE=Path(__file__).resolve().parent
RUN=HERE.parent/'root/runs/confirmation_local_v1/work'
def parse(raw):return json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)
def contains(interval,value):return F(interval[0])<=value<=F(interval[1])

def pooled_tail(rows,law,name):
    """Independent Rockafellar formula at the exact 95% loss quantile."""
    masses=collections.defaultdict(F);n=len(rows)
    for row in rows:
        for atom in row['laws'][law][name]['pmf']:masses[-F(atom['payoff'])]+=F(atom['mass'])/n
    assert sum(masses.values(),F(0))==1
    cumulative=F(0)
    for loss,mass in sorted(masses.items()):
        cumulative+=mass
        if cumulative>=F(95,100):eta=loss;break
    return eta+20*sum((mass*max(loss-eta,F(0)) for loss,mass in masses.items()),F(0))

def main():
    before=time.process_time();output=HERE/'confirmation_review_v1';output.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(160,180))
    summary=c.load(RUN/'SUMMARY.json');assert summary['completed'] and summary['phase']=='complete'
    assert c.pin(c.read(RUN/'SUMMARY.json'))['sha256']=='65337529398bb2eb4ad36cc0b2bc9e3204bd2b40b2e8f28b0595f4055f9c42eb'
    frozen=HERE/'confirmation_private_v1';protocol=c.load(frozen/'CONFIRMATION256_PROTOCOL.json')
    for name,pin in c.load(frozen/'INPUT_MANIFEST.json').items():c.read(RUN/name,pin)
    files={};parts=[]
    for i in range(20):
        path=RUN/('EVIDENCE_%02d.zip'%i);raw=c.read(path);assert len(raw)<=4*1024**2
        with zipfile.ZipFile(path) as z:
            names=z.namelist();assert len(names)==len(set(names))
            manifest=json.loads(z.read('MANIFEST.json'));assert set(manifest)==set(names)-{'MANIFEST.json'}
            for name,identity in manifest.items():
                assert not Path(name).is_absolute() and '..' not in Path(name).parts and name not in files
                data=z.read(name);assert c.pin(data)==identity and c.read(RUN/'science'/name)==data
                files[name]=data
        parts.append(dict(file=path.name,**c.pin(raw)))
    assert set(files)=={str(path.relative_to(RUN/'science')) for path in (RUN/'science').rglob('*') if path.is_file()}
    def get(name,expected=None):
        if expected is not None:assert c.pin(files[name])=={k:expected[k] for k in ('bytes','sha256')}
        return parse(files[name])
    result=get('RESULT.json');assert result['completed'] and result['phase']=='complete'
    for key in ('counts','protocol','statistics','new_worlds','parameter_updates','candidate_reselection','production_adoption'):
        assert result[key]==summary[key]
    assert result['protocol']==c.pin(c.read(frozen/'CONFIRMATION256_PROTOCOL.json')) and get('START.json')==protocol
    assert get('MODEL_CANONICAL_IDENTITIES.json')==c.load(HERE/'MODEL_CANONICAL_IDENTITIES.json')
    old177=c.load(HERE/'cloud_development44_v4/DEVELOPMENT44_PROTOCOL.json')
    assert get('FULL_ORIGINAL_QUALIFICATION.json')['array_pins']==old177['array_pins']
    entropy=get('ENTROPY_RECEIPT.json');assert entropy['entropy_calls']==1 and entropy['tape']==c.pin(files['ENTROPY_TAPE.bin'])
    assert len(files['ENTROPY_TAPE.bin'])==131072
    publics=get('ALL_PUBLICS_BEFORE_GRAPHS.json');assert len(publics)==256
    history=c.read(HERE/'history/KNOWN_UNION.sha256.bin',protocol['history']);known={history[i:i+32] for i in range(0,len(history),32)}
    material=HERE.parent/'root/transfer/qp_originals/materials/source_closure'
    adapter=c.module(material/'selected/event/source/pinned_proposal_adapter.py','confirmation_signature_only')
    _,signature,_=adapter.original_single_proposal(c.read(material/'selected/event/inputs/original_sources/run_kaggle_holdout.py'))
    new=[]
    for i,row in enumerate(publics):
        assert row['name']=='confirmation_%04d'%i and row['signature']==signature(row['public'])
        digest=hashlib.sha256(row['signature'].encode()).digest();assert digest not in known;new.append(digest)
    assert len(known)==6224 and len(set(new))==256
    assert files['NEXT_KNOWN_UNION.sha256.bin']==b''.join(sorted(known|set(new)))
    proposals=[json.loads(line) for line in files['PROPOSALS.jsonl'].splitlines()]
    assert len(proposals)==256 and all(not row['historical_match'] for row in proposals)
    assert [row['public'] for row in proposals]==[row['public'] for row in publics]
    barrier=get('ALL_GRAPHS_BEFORE_ACTOR.json');assert barrier['complete'] and barrier['confirmation_Actor_predict_calls_before_barrier']==0
    evaluations=get('ALL_EVALUATIONS.json');assert evaluations['complete'] and len(evaluations['records'])==256
    assert evaluations['graph_barrier']==dict(file='ALL_GRAPHS_BEFORE_ACTOR.json',**c.pin(files['ALL_GRAPHS_BEFORE_ACTOR.json']))
    cases=barrier['cases'];assert len(cases)==256
    rows=[];states=0
    for public,case,evaluation in zip(publics,cases,evaluations['records']):
        world=get(case['world']['file'],case['world']);row=get(evaluation['file'],evaluation)
        assert public['name']==case['name']==row['name'] and world['public']==public['public']
        assert row['split']==case['split']==public['split'];assert row['states']==case['states']==len(world['states'])
        states+=len(world['states']);assert set(row['actions'])==set(protocol['models'])
        for name,identity in row['actions'].items():
            raw=bytes.fromhex(identity['hex']);assert c.pin(raw)=={k:identity[k] for k in ('bytes','sha256')}
            assert len(raw)==row['states'] and all(world['masks'][i][action] for i,action in enumerate(raw))
        assert row['actions']['e6']==row['actions']['adam_matched']
        assert all(row['representation_belief'][name]==row['representation_belief']['e6'] for name in ('target012','adam_matched','adam_old'))
        for law in ('learned','independent'):
            assert row['laws'][law]['e6']==row['laws'][law]['adam_matched']
            for value in row['laws'][law].values():
                pmf={F(x['payoff']):F(x['mass']) for x in value['pmf']}
                assert sum(pmf.values(),F(0))==1 and sum((r*p for r,p in pmf.items()),F(0))==F(value['value'])
        rows.append(row)
    assert collections.Counter(row['split'] for row in rows)==dict(iid=128,ood=128)
    counts=result['counts'];assert counts['graph_calls']==512 and counts['graph_states']==states
    assert counts['full_Actor_predict_calls']==5*states and counts['rng_choice_calls']==1536 and counts['entropy_calls']==1
    stats=get(result['statistics']['file'],result['statistics'])
    independent=verify_statistics(rows,stats,files)
    report=dict(completed=True,parts=parts,evidence_files=len(files),worlds=256,states=states,
        semantic_history_overlap=0,new_unique=256,next_history_unique=len(known|set(new)),
        canonical_model_entities=4,retained_labels=5,retained_scalar_comparisons=12,
        statistics=independent,counts=counts,CPU_seconds=time.process_time()-before,
        new_entropy_calls=0,draw_replays=0,new_model_forwards=0,new_gradients=0,new_worlds=0,
        source=c.pin(c.read(Path(__file__))),summary=c.pin(c.read(RUN/'SUMMARY.json')),production_adoption=False)
    print(c.save(output,'INDEPENDENT_REVIEW.json',report));print(report['CPU_seconds'])

def verify_statistics(rows,stats,files):
    names=('e6','target012','adam_matched','adam_old','r3');global_exact={};descriptions={};checks=0
    cohorts={'all':rows,'iid':[r for r in rows if r['split']=='iid'],'ood':[r for r in rows if r['split']=='ood']}
    for cohort,selected in cohorts.items():
        reported=stats['descriptive'] if cohort=='all' else stats['domain_descriptive'][cohort]
        for law in ('learned','independent'):
            exact={}
            for name in names:
                values=[row['laws'][law][name] for row in selected]
                metrics={key:sum((F(value[key]) for value in values),F(0))/len(values) for key in ('value','calls','fees','completion')}
                metrics['risk']=pooled_tail(selected,law,name) if name!='adam_matched' else exact['e6']['risk']
                exact[name]=metrics
                for field,key in (('mean','value'),('calls','calls'),('fees','fees'),('completion','completion'),('pooled_CVaR95','risk')):
                    assert contains(reported[law][name][field],metrics[key]);checks+=1
            for name in names:
                for base in ('e6','adam_matched','adam_old','r3'):
                    m=exact[name]['value']-exact[base]['value'];r=exact[name]['risk']-exact[base]['risk'];calls=exact[name]['calls']-exact[base]['calls']
                    old=reported[law][name]['comparisons'][base]
                    for field,value in (('delta_mean',m),('delta_pooled_CVaR95',r),('delta_calls',calls),('research_NDU_delta',m-r/4-calls/100)):
                        assert contains(old[field],value);checks+=1
                    gains=[F(row['laws'][law][name]['value'])-F(row['laws'][law][base]['value']) for row in selected]
                    assert old['negative_roots']==sum(x<0 for x in gains) and old['positive_roots']==sum(x>0 for x in gains)
                    assert F(old['worst_root_gain'])==min(gains)
                    if cohort=='all' and name=='target012':
                        global_exact[law,base]=dict(mean=m,pooled_CVaR95=r,calls=calls)
                        descriptions[law+'/'+base]=dict(delta_mean=float(m),delta_pooled_CVaR95=float(r),delta_calls=float(calls),
                            research_NDU_delta=float(m-r/4-calls/100),negative_roots=sum(x<0 for x in gains),
                            positive_roots=sum(x>0 for x in gains),worst_root_gain=float(min(gains)),
                            empirical_budgets=m>0 and r<=0 and calls<=0)
    inference=stats['inference'];bootstrap=stats['bootstrap'];assert inference['scalar_family']==12
    assert bootstrap['replicates']==20000 and bootstrap['seed']==202612250901
    assert bootstrap['paired_worlds'] and bootstrap['stratified_domains'] and bootstrap['both_laws_share_indices']
    draws=np.frombuffer(gzip.decompress(files['BOOTSTRAP_DRAWS.f64le.gz']),dtype='<f8').reshape(20000,12)
    assert np.isfinite(draws).all();labels=bootstrap['labels'];assert len(set(labels))==12
    ranks=inference['MC_order_statistic_ranks'];assert ranks['lower_tail']==[21,67] and ranks['upper_tail']==[19934,19980]
    denominator=480**20000;cumulative=0
    for k in range(67):
        cumulative+=math.comb(20000,k)*479**(20000-k)
        if k==20:assert cumulative*4800<denominator
        if k==21:assert cumulative*4800>=denominator
        if k==65:assert cumulative*4800<4799*denominator
        if k==66:assert cumulative*4800>=4799*denominator
    for j,label in enumerate(labels):
        law,contrast,metric=label.split('/');base=contrast.removeprefix('target012_minus_')
        exact=global_exact[law,base][metric];item=inference['intervals'][label];ordered=np.sort(draws[:,j])
        assert item['MC_expanded_approximate_interval']==[float(ordered[20]),float(ordered[19979])]
        assert abs(F(item['point'])-exact)<F(1,10**10)
        if metric=='pooled_CVaR95':assert item['bounded_interval']==[-4.,4.]
        else:
            width=12 if metric=='calls' else 8;scale=10**18
            a=(7*scale*scale+511)//512;b=math.isqrt(a);b+=b*b<a;radius=width*F(b,scale)
            assert radius*radius>=F(width*width*7,512)
            lo,hi=item['bounded_interval']
            assert F(lo)<=max(F(-width,2),exact-radius) and F(hi)>=min(F(width,2),exact+radius)
    return dict(independent_exact_descriptive_enclosures=checks,cohorts=list(cohorts),
        pooled_risk_method='exact95% loss quantile plus20 times exact positive exceedance; not the source descending-tail routine',
        all12_bootstrap_endpoint_values_verified=True,MC_ranks_independently_checked_by_math_comb=True,
        no_bootstrap_resampling=True,global_effects=descriptions,
        approximate_NDU_intervals_cross_zero=all(v['approximate_bootstrap']['interval'][0]<0<v['approximate_bootstrap']['interval'][1]
            for arm in inference['NDU'].values() for v in arm.values()),
        finite_sample_bounds_do_not_establish_positive_NDU=True)

if __name__=='__main__':main()
