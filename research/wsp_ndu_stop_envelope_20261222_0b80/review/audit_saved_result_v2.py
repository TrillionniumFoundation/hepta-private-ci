"""Independent saved-witness arithmetic; no target import or PMF/solver run."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,os,resource,signal,time
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'ndu_stop_envelope_audit_v2'

def main():
    start=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(5,6))
    resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(128<<10,128<<10))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.nice(15);signal.alarm(8)
    inputs=[]
    def read(path,expected=None):
        assert not path.is_symlink() and path.stat().st_size<=128<<10
        raw=path.read_bytes();ident=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        if expected is not None: assert ident=={k:expected[k] for k in ('bytes','sha256')}
        inputs.append(dict(path=str(path),**ident));return raw
    p_raw=read(BASE/'PROTOCOL_FROZEN.json',dict(bytes=3736,sha256='d790235d871c7879d0376d082d9ee67c0e0fcf8b0b4c5472e4f63af0c0188ab8'))
    p=json.loads(p_raw)
    r_raw=read(BASE/'output_once/RESULT.json',dict(bytes=116993,sha256='5282a2ff91c49c683338c4ad50b1cdb2bf66b04349034b15034d17eac04f6d45'))
    r=json.loads(r_raw)
    for name,identity in p['source_pins'].items():read(BASE/name,identity)
    for name in ('STOP_source_proof','peer_review','completed_qualification'):
        ref=p[name];read(Path(ref['path']),ref)
    bound=json.loads(read(Path(p['input_pins']['bounds']['path']),p['input_pins']['bounds']))
    end=json.loads(read(Path(p['input_pins']['end']['path']),p['input_pins']['end']))
    assert end['complete'] and all(end['bounds'][k]=={n:p['input_pins']['bounds'][n] for n in ('bytes','sha256')} for k in ('raw','stored'))
    execution=json.loads(read(BASE/'ORIGINAL_EXECUTION.json'))
    assert execution['result']['exit_code']==0 and execution['result']['chunk_id']=='4c1635'
    stdout=json.loads(execution['result']['output'])
    assert stdout['result']==dict(bytes=len(r_raw),sha256=hashlib.sha256(r_raw).hexdigest())
    reuse=json.loads(read(BASE/'output_once/QUALIFICATION_REUSE.json',r['qualification']))
    old=json.loads(read(Path(reuse['source']['path']),reuse['source']))
    assert reuse['saved_result']==old and reuse['new_qualification_executions']==0
    assert old['all_passed'] and (old['exact_families'],old['corner_families'],old['bad_inputs_rejected'])==(625,64,10)
    assert r['complete'] and r['protocol_sha256']==hashlib.sha256(p_raw).hexdigest()
    assert bound['number_of_loss_envelopes']==48 and len(bound['records'])==24
    expected={(x['selection'],x['law'],x['model']):x for x in bound['records']}
    assert len(expected)==24
    families=r['families']
    assert len(families)==6 and {(g['selection'],g['law']) for g in families}=={(s,l) for s in ('all','iid','ood') for l in ('learned','independent')}
    summaries=[];regions=strict=empty=0
    for g in families:
        selection,law=g['selection'],g['law']
        assert g['world_axis_sha256']==p['world_axis'][selection] and g['worlds']==(305 if selection=='all' else 136)
        models={x['model']:x for x in g['models']}
        assert len(models)==5 and set(models)=={'candidate','e6','r3','C','STOP'}
        values={name:tuple(map(F,row['intervals'])) for name,row in models.items()}
        assert values['STOP']==(F(0),)*4
        for name in ('candidate','e6','r3','C'):
            x=expected[selection,law,name]
            assert models[name]['intervals']==x['reward_mean_interval']+x['cvar95_interval']
            assert x['world_axis_sha256']==g['world_axis_sha256'] and x['worlds']==g['worlds']
        # Simultaneous half-space intersection; independent of target early-exit order.
        for name,item in models.items():
            il,ih,rl,rh=values[name];assert il<=ih and rl<=rh
            for field,possible in (('possible_optimal',True),('guaranteed_optimal',False)):
                lowers=[F(0)];uppers=[];impossible=False;coefficients={}
                for other,(jl,jh,jrl,jrh) in values.items():
                    if other==name:continue
                    a,d=(ih-jl,rl-jrh) if possible else (il-jh,rh-jrl)
                    coefficients[other]=(a,d)
                    if d>0:uppers.append(a/d)
                    elif d<0:lowers.append(a/d)
                    elif a<0:impossible=True
                lower=max(lowers);upper=min(uppers) if uppers else None
                absent=impossible or (upper is not None and lower>upper)
                saved=item[field];assert saved['empty'] is absent
                if absent:assert saved['lower'] is None and saved['upper'] is None
                else:assert F(saved['lower'])==lower and (None if saved['upper'] is None else F(saved['upper']))==upper
                assert all((F(x['a']),F(x['d']))==coefficients[x['opponent']] for x in saved['inequalities'])
                regions+=1
            empty+=item['possible_optimal']['empty']
        cml,cmh,crl,crh=values['C'];cuts=[]
        assert len(g['comparisons'])==3 and {c['model'] for c in g['comparisons']}=={'candidate','e6','r3'}
        for comparison in g['comparisons']:
            name=comparison['model'];il,ih,rl,rh=values[name]
            assert ih>0 and rl>0
            cutoff=ih/rl;zero=cml-ih;endpoint=cml-cutoff*crh
            witness=comparison['C_STOP_witness']
            assert witness['mode']=='C_THEN_STOP' and witness['proved'] is True and witness['strict_everywhere'] is True
            assert F(witness['cutoff'])==cutoff and F(witness['comparator_minus_candidate_at_zero'])==zero
            assert F(witness['comparator_minus_candidate_at_cutoff'])==endpoint and zero>0 and endpoint>0
            expected_crossing=[str((cml-ih)/(crh-rl)),str((cmh-il)/(crl-rh))] if crl-rh>0 else None
            assert comparison['pairwise_C_crossing_interval']==expected_crossing
            assert models[name]['possible_optimal']['empty'] is True
            strict+=1;cuts.append(dict(model=name,cutoff=str(cutoff),margin_zero=str(zero),margin_cutoff=str(endpoint)))
        assert models['C']['stop_crossing_interval']==[str(cml/crh),str(cmh/crl)]
        assert models['C']['possible_optimal']['upper']==str(cmh/crl) and models['C']['guaranteed_optimal']['upper']==str(cml/crh)
        assert models['STOP']['possible_optimal']['lower']==str(cml/crh) and models['STOP']['guaranteed_optimal']['lower']==str(cmh/crl)
        summaries.append(dict(selection=selection,law=law,C_STOP_crossing=[str(cml/crh),str(cmh/crl)],
            C_STOP_crossing_approx=float(cml/crh),strict_witnesses=cuts,empty_models=['candidate','e6','r3']))
    assert strict==empty==18 and regions==60
    assert r['empty_possible_optimal_regions']==empty and r['strict_C_STOP_dominance_proved']==strict
    assert all(r[k]==0 for k in ('DP','LP','RNG','new_model_forwards','new_worlds','mean_CVaR_recomputed','neural_gradient_steps','production_changes'))
    output=dict(complete=True,source_result=inputs[1],source_input_pins_match=True,original_success_stdout_bound=True,
        qualification_reused=True,families=6,interval_records=24,regions_checked=regions,strict_witnesses=strict,
        empty_possible_regions=empty,summaries=summaries,target_imports=0,model_calls=0,new_PMF_CVaR_DP_LP=0,
        input_pins=inputs,CPU=time.process_time(),wall=time.monotonic()-start)
    directory=ROOT/'saved_result_v2_once';directory.mkdir(mode=0o700,exist_ok=False)
    raw=(json.dumps(output,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode();assert len(raw)<=128<<10
    with (directory/'REVIEW_RESULT.json').open('xb') as handle:handle.write(raw);handle.flush();os.fsync(handle.fileno())
    print(json.dumps(dict(complete=True,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),regions=regions,
        strict=strict,empty=empty,CPU=time.process_time(),wall=time.monotonic()-start)),flush=True)
    signal.alarm(0)

if __name__=='__main__':main()
