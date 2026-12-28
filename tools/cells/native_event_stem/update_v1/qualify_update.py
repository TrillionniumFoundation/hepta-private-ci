"""Immutable end-to-end qualification of native finite-episode parameter updates."""
import argparse,hashlib,json,math,platform,struct,sys,time,traceback
from pathlib import Path
import numpy as np
from update_contract import *
from update_native_runner import NativeUpdate
from update_reference import integer_update,integer_objective
from credit_native_runner import NativeCredit
from credit_reference import integer_credit
from credit_float_reference import continuous_credit,objective,parameter_index
from reference import source_parameters
from qualify import cases as forward_cases,encode

def sha(data):return hashlib.sha256(data).hexdigest()
def targets(n):
    return [[quantize(.6*math.sin(.31*(h+1)+.19*(t+1))) for h in range(HEADS)] for t in range(n)]
def train_episodes():
    rows=forward_cases()[2][1]
    return [('reset',rows,targets(16)),('no_reset',[(0,x) for _,x in rows],targets(16))]
def held_out():
    rows=[(int(t==5),[quantize(.6*math.sin((t+2)*(j+5)*.19)+.2*math.cos((j+1)*.43)) for j in range(INPUT)]) for t in range(16)]
    target=[[quantize(.55*math.cos(.23*(h+2)+.17*(t+3))) for h in range(HEADS)] for t in range(16)]
    return rows,target
def real_parameters(parameters):return np.asarray(parameters,dtype=np.float64)/Q

def main():
    p=argparse.ArgumentParser()
    for name in ('artifact','receipt','output','protocol-dir','resource-evidence'):
        p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    (args.output/'interval_requests').mkdir();started=time.time()
    records=[];native=None;credit=None;baselines={};accepted=[];selections={}
    def record(row):
        records.append(row)
        with (args.output/'cases.jsonl').open('a') as f:f.write(json.dumps(row,sort_keys=True)+'\n')
    try:
        root=Path(__file__).parent;receipt=json.loads(args.receipt.read_text())
        digest=sha(args.artifact.read_bytes())
        if digest!=receipt['artifact_sha256']:raise ValueError('artifact identity mismatch')
        for field,directory in (('update_sources',root),('credit_sources',root.parent/'eligibility_v1'),('forward_sources',root.parent)):
            for name,expected in receipt[field].items():
                if sha((directory/name).read_bytes())!=expected:raise ValueError('compiled source mismatch '+name)
        floats,original=source_parameters();indices=[parameter_index(i) for i in range(TRAINABLE)]
        if len(set(indices))!=TRAINABLE:raise AssertionError('parameter mapping is not injective')
        index_set=set(indices);frozen=[i for i in range(PARAMETERS) if i not in index_set]
        native=NativeUpdate(args.artifact,digest);credit=NativeCredit(args.artifact,digest)
        manifest={'profile':UPDATE_PROFILE,'artifact_sha256':digest,'source_commit':SOURCE_COMMIT,
            'compiler_commit':COMPILER_COMMIT,'parameter_q40_sha256':sha(encode(original)),
            'original_parameter_f32_sha256':sha(np.asarray(floats,dtype='<f4').tobytes()),
            'rates_q40':list(CANDIDATE_RATES),'selection_order_q40':list(SELECT_RATE_ORDER),
            'minimum_decrease_q40_units':MINIMUM_DECREASE_UNITS,
            'initial_state_q40':Q//2,'initial_eligibility_q40':0,
            'continuous_semantics':'real model at exact Q40 parameters; original F32 identity recorded separately',
            'resource':json.loads(args.resource_evidence.read_text()),'platform':platform.platform(),'python':sys.version,
            'sources':{f.name:sha(f.read_bytes()) for f in root.glob('*.py')},
            'protocols':{f.name:sha(f.read_bytes()) for f in args.protocol_dir.glob('*.md')},
            'logical_buffers':{key:receipt[key] for key in ('update_output_bytes','update_main_work_bytes','update_post_work_bytes','candidate_bytes_at_max','peak_owned_logical_bytes','foreign_input_bytes_at_max')}}
        (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
        design={'training':[{'name':n,'rows':r,'targets':t} for n,r,t in train_episodes()],
                'held_out':dict(zip(('rows','targets'),held_out()))}
        (args.output/'episode_design.json').write_text(json.dumps(design,sort_keys=True)+'\n')
        def baseline(label,parameters,rows,target,reference=None):
            key=sha(encode(parameters)+encode([v for reset,features in rows for v in [reset]+list(features)])+encode([v for t in target for v in t]))
            if key in baselines:return baselines[key]
            req,_=credit.request(parameters,rows,[Q//2]*STATE_WORDS,target)
            (args.output/(label+'.credit.request.bin')).write_bytes(req)
            status,out,costs=credit.call_raw(req)
            (args.output/(label+'.credit.output.bin')).write_bytes(out)
            if status:
                record({'case':label+'_credit','ok':False,'status':status,**costs})
                raise AssertionError('baseline credit refused')
            got=credit.decode(out,len(rows),parameters)
            ref=reference if reference is not None else integer_credit(parameters,rows,[Q//2]*STATE_WORDS,target,[0]*ELIGIBILITY)
            exact=all(got[k]==ref[k] for k in ('trace','state','gradient','eligibility','loss'))
            record({'case':label+'_credit','ok':exact,'kind':'credit_diagnostic','input_sha256':sha(req),
                    'output_sha256':sha(out),'loss_q40':got['loss'],
                    'bitexact_scalar_checks':len(rows)*TRACE_WORDS+STATE_WORDS+TRAINABLE+ELIGIBILITY+1,**costs})
            if not exact:raise AssertionError('baseline credit integer mismatch')
            baselines[key]=got;return got

        def attempt(label,parameters,rows,target,rate,kind='training'):
            begin=time.perf_counter_ns();facts={};costs={};out=None;got=None
            req=native.request(parameters,rows,target,rate)
            (args.output/(label+'.request.bin')).write_bytes(req)
            try:
                ref=integer_update(parameters,rows,target,rate)
                old=baseline(label,parameters,rows,target,ref['before'])
                with (args.output/'dispatch.jsonl').open('a') as f:
                    f.write(json.dumps({'case':label,'input_sha256':sha(req),'rate_q40':rate})+'\n')
                status,out,costs=native.call_raw(req)
                (args.output/(label+'.output.bin')).write_bytes(out)
                facts.update(status=status,expected_status=ref['status'],accepted=status==0,
                    candidate_domain=ref['domain'],changed_coordinates_reference=ref['changed'],
                    before_q40_observed=old['loss'],after_q40_reference=ref['loss'])
                if status!=ref['status']:raise AssertionError('native/ref status disagreement')
                fp=real_parameters(parameters)
                real=continuous_credit(fp,rows,[Q//2]*STATE_WORDS,target,[0]*ELIGIBILITY)
                before_real=objective(fp,rows,[Q//2]*STATE_WORDS,target)
                after_real=objective(real_parameters(ref['parameters']),rows,[Q//2]*STATE_WORDS,target)
                delta=np.asarray([ref['parameters'][i]-parameters[i] for i in indices],dtype=np.float64)/Q
                prediction=float(real['gradient']@delta)
                facts.update(before_f64=before_real,after_f64=after_real,
                    f64_objective_change=after_real-before_real,first_order_prediction=prediction,
                    prediction_residual=after_real-before_real-prediction,
                    step_l2=float(np.linalg.norm(delta)),step_max_absolute=float(np.max(np.abs(delta))),
                    gradient_f64_l2=float(np.linalg.norm(real['gradient'])),
                    gradient_q40_vs_f64_max_absolute=float(np.max(np.abs(np.asarray(old['gradient'],dtype=np.float64)/Q-real['gradient']))))
                if status:
                    if out!=b'\xa5'*(UPDATE_OUTPUT_WORDS*8):raise AssertionError('refusal modified output')
                    facts['after_q40_observed']=None
                else:
                    got=native.decode(out,len(rows),parameters)
                    for key in ('trace','state','gradient','eligibility','loss'):
                        if got['before'][key]!=ref['before'][key]:raise AssertionError('old credit mismatch '+key)
                    for key in ('parameters','state','eligibility','loss','changed'):
                        if got[key]!=ref[key]:raise AssertionError('update output mismatch '+key)
                    if any(got['parameters'][i]!=parameters[i] for i in frozen):
                        raise AssertionError('frozen parameter changed')
                    if list(struct.unpack('<8q',out[:64]))!=[CREDIT_VERSION,len(rows),D,L,INPUT,HEADS,PARAMETERS,40]:
                        raise AssertionError('credit prefix header mismatch')
                    facts.update(after_q40_observed=got['loss'],
                        q40_decrease_units=old['loss']-got['loss'],changed_coordinates=got['changed'],
                        updated_parameters_sha256=sha(encode(got['parameters'])),
                        bitexact_scalar_checks=len(rows)*TRACE_WORDS+STATE_WORDS+TRAINABLE+ELIGIBILITY+1+PARAMETERS+STATE_WORDS+ELIGIBILITY+2)
                    fresh,_=credit.request(got['parameters'],rows,got['state'],target,got['restart'])
                    empty,_=credit.request(got['parameters'],rows,got['state'],target)
                    if fresh!=empty:raise AssertionError('fresh checkpoint is not zero-tangent restart')
                    blocked=None
                    if got['changed']:
                        before_calls=credit.calls;blocked=False
                        try:credit.request(got['parameters'],rows,got['before']['state'],target,got['before']['continuation'])
                        except ValueError:blocked=True
                        if not blocked or credit.calls!=before_calls:raise AssertionError('old eligibility crossed changed parameter identity')
                    facts['old_eligibility_rejected_before_dispatch']=blocked
                    facts['fresh_checkpoint_matches_zero_eligibility']=True
                    interval={'schema':'hepta.native-update.interval-request.v1','case':label,
                        'profile':UPDATE_PROFILE,'source_commit':SOURCE_COMMIT,'q_fraction_bits':40,
                        'parameter_semantics':'exact q40 integers divided by 2**40; no F32 re-rounding',
                        'parameters_before':list(parameters),'parameters_after':got['parameters'],
                        'rows':rows,'targets':target,'initial_state':[Q//2]*STATE_WORDS,
                        'request_sha256':sha(req),'output_sha256':sha(out),'native_artifact_sha256':digest,
                        'rate_q40_decimal':str(rate),'native_loss_before_q40_decimal':str(old['loss']),
                        'native_loss_after_q40_decimal':str(got['loss']),
                        'f64_loss_before':before_real,'f64_loss_after':after_real}
                    (args.output/'interval_requests'/(label+'.json')).write_text(json.dumps(interval,separators=(',',':'))+'\n')
                    accepted.append({'case':label,'kind':kind,'parameters':got['parameters'],'native':got,'rate':rate})
                    if rate>0 and not after_real<before_real:raise AssertionError('accepted positive native step failed independent F64 decrease')
                    if rate==0 and (got['parameters']!=list(parameters) or got['loss']!=old['loss'] or after_real!=before_real):
                        raise AssertionError('zero rate was not exact no-change')
                record({'case':label,'kind':kind,'ok':True,'rate_q40':rate,'input_sha256':sha(req),
                    'output_sha256':sha(out),**facts,**costs,'harness_wall_ns':time.perf_counter_ns()-begin})
                return {'accepted':status==0,'status':status,'native':got,'reference':ref}
            except BaseException:
                record({'case':label,'kind':kind,'ok':False,'rate_q40':rate,'input_sha256':sha(req),
                    'output_sha256':sha(out) if out is not None else None,'failure':traceback.format_exc(),
                    **facts,**costs,'harness_wall_ns':time.perf_counter_ns()-begin})
                return {'accepted':got is not None,'status':facts.get('status'),'native':got}

        for name,rows,target in train_episodes():
            candidates={}
            for rate in CANDIDATE_RATES:
                candidates[rate]=attempt(name+'_rate_'+str(rate),original,rows,target,rate)
            chosen=next((rate for rate in SELECT_RATE_ORDER if candidates[rate]['accepted']),None)
            if chosen is None:
                record({'case':name+'_selection','ok':False,'failure':'no positive candidate accepted'});continue
            chosen_params=candidates[chosen]['native']['parameters']
            selections[name]={'rate_q40':chosen,'parameters_sha256':sha(encode(chosen_params))}
            second=attempt(name+'_followup',chosen_params,rows,target,chosen,'followup')
            record({'case':name+'_selection','ok':bool(second['accepted']),
                    'selected_rate_q40':chosen,'followup_accepted':bool(second['accepted']),
                    'selection_inputs':'training native gate only'})
        (args.output/'selection.json').write_text(json.dumps(selections,indent=2,sort_keys=True)+'\n')
        late_refusals=0;name,rows,target=train_episodes()[0]
        bias_start=layout()[f'layer{L-1}.drive'][0]-PARAM_START+D*D
        for sign in (-1,1):
            changed=list(original);changed[bias_start:bias_start+D]=[sign*quantize(.251)]*D
            result=attempt('drive_bias_boundary_'+str(sign),changed,rows,target,Q,'boundary_probe')
            late_refusals+=result['status']==4
        record({'case':'candidate_domain_guard_exercised','ok':late_refusals>=1,'actual_domain_refusals':late_refusals})
        hrows,htarget=held_out();heldout_values={}
        entries=[{'case':'original','parameters':original}]+accepted
        for item in entries:
            label='heldout_'+item['case'];parameters=item['parameters'];identity=sha(encode(parameters))
            try:
                if identity not in heldout_values:
                    begin=time.perf_counter_ns()
                    observed=baseline(label,parameters,hrows,htarget)
                    real_loss=objective(real_parameters(parameters),hrows,[Q//2]*STATE_WORDS,htarget)
                    heldout_values[identity]=(observed['loss'],real_loss,time.perf_counter_ns()-begin)
                qloss,real_loss,elapsed=heldout_values[identity]
                base=heldout_values[sha(encode(original))]
                record({'case':label,'kind':'heldout_diagnostic','ok':True,'parameters_sha256':identity,
                    'q40_loss':qloss,'f64_loss':real_loss,'q40_change_from_original':qloss-base[0],
                    'f64_change_from_original':real_loss-base[1],
                    'selection_dependency':False,'diagnostic_scope':'fixed synthetic heldout, no unknown-task claim',
                    'first_evaluation_wall_ns':elapsed})
            except BaseException:record({'case':label,'ok':False,'failure':traceback.format_exc()})
        name,rows,target=train_episodes()[0]
        req=native.request(original,rows,target,0)
        words=list(struct.unpack('<'+'q'*(len(req)//8),req));invalid=[]
        for name,at,value in (('version',0,CREDIT_VERSION),('negative_rate',len(words)-1,-1),
            ('large_rate',len(words)-1,Q+1),('initial_state',STATE_START,Q//2+1),
            ('initial_eligibility',eligibility_input_start(len(rows)),1)):
            changed=list(words);changed[at]=value
            invalid.append((name,encode(changed),UPDATE_OUTPUT_WORDS*8))
        invalid.extend([('short_input',req[:-1],UPDATE_OUTPUT_WORDS*8),
                        ('long_input',req+b'\x00',UPDATE_OUTPUT_WORDS*8),
                        ('short_output',req,UPDATE_OUTPUT_WORDS*8-1)])
        for label,raw,extent in invalid:
            (args.output/('invalid_'+label+'.request.bin')).write_bytes(raw)
            status,out,costs=native.call_raw(raw,extent)
            record({'case':'invalid_'+label,'ok':status==1 and out==b'\xa5'*extent,
                    'status':status,'input_sha256':sha(raw),'output_sha256':sha(out),**costs})
    except BaseException:record({'case':'harness','ok':False,'failure':traceback.format_exc()})
    finally:
        if native:native.close()
        if credit:credit.close()
        steps=[r for r in records if r.get('kind') in ('training','followup','boundary_probe')]
        successful=[r for r in steps if r.get('ok') and r.get('accepted') and r.get('rate_q40',0)>0]
        summary={'ok':bool(records) and all(r['ok'] for r in records),
            'cases':len(records),'failed':[r['case'] for r in records if not r['ok']],
            'native_update_calls':native.calls if native else 0,'native_credit_diagnostic_calls':credit.calls if credit else 0,
            'accepted_positive_updates':len(successful),'native_declined_candidates':sum(r.get('accepted') is False for r in steps),
            'bitexact_scalar_checks':sum(r.get('bitexact_scalar_checks',0) for r in records),
            'minimum_accepted_q40_decrease_units':min((r['q40_decrease_units'] for r in successful),default=None),
            'minimum_accepted_f64_decrease':min((-r['f64_objective_change'] for r in successful),default=None),
            'native_wall_ns':sum(r.get('native_wall_ns',0) for r in records),
            'native_cpu_ns':sum(r.get('native_cpu_ns',0) for r in records),
            'total_wall_seconds':time.time()-started,
            'continuous_objective_scope':'exact Q40 parameter points, independent F64 measurements; interval proof separate'}
        (args.output/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
        print(json.dumps(summary))
    return 0 if summary['ok'] else 1

if __name__=='__main__':raise SystemExit(main())
