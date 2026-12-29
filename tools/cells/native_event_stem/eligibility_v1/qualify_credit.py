"""Immutable native temporal-credit qualification and independent F64 differences."""
import argparse
from dataclasses import replace
from fractions import Fraction
import hashlib,json,math,platform,struct,sys,time,traceback
from pathlib import Path
import numpy as np
from contract import *
from reference import source_parameters
from qualify import cases as forward_cases,compare as compare_forward,encode
from credit_native_runner import NativeCredit
from credit_reference import integer_credit
from credit_float_reference import continuous_credit,objective,parameter_index

def digest(data):return hashlib.sha256(data).hexdigest()
def target_rows(n):
    return [[quantize(.6*math.sin(.31*(h+1)+.19*(t+1))) for h in range(HEADS)] for t in range(n)]
def selected_cases():
    base=forward_cases()
    return [('mixed_1',base[0][1],base[0][2],True),
            ('mixed_4',base[1][1],base[1][2],True),
            ('mixed_16_reset',base[2][1],base[2][2],True),
            ('mixed_16_no_reset',[(0,f) for _,f in base[2][1]],base[2][2],True),
            ('zero_4',[(0,[0]*INPUT) for _ in range(4)],[Q//2]*STATE_WORDS,False)]
def difference_design():
    coordinates=[]
    for family in range(2):
        for j in range(16):
            row=(11*j+5)%D
            for column in ((7*j+3)%D,D):
                index=family*PER_FAMILY+row*FEATURES+column
                coordinates.append({'kind':'coordinate','index':index,'family':family,
                                    'row':row,'column':column,'parameter_index':parameter_index(index)})
    rng=np.random.default_rng(2026122708320);directions=[]
    for number in range(16):
        bits=rng.integers(0,2,size=TRAINABLE,dtype=np.uint8)
        signs=2*bits.astype(np.int16)-1
        directions.append(({'kind':'dense_direction','number':number,'normalization':math.sqrt(TRAINABLE),
            'positive_bits_little_endian_hex':np.packbits(bits,bitorder='little').tobytes().hex()},
            signs.astype(np.float64)/math.sqrt(TRAINABLE)))
    return coordinates,directions

def main():
    parser=argparse.ArgumentParser()
    for name in ('artifact','receipt','output','resource-evidence','protocol-dir'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    started=time.time();records=[];native=None;fd_records=[];cache={}
    def record(row):
        records.append(row)
        with (args.output/'cases.jsonl').open('a') as f:f.write(json.dumps(row,sort_keys=True)+'\n')
    def fd_record(row):
        fd_records.append(row)
        with (args.output/'finite_differences.jsonl').open('a') as f:f.write(json.dumps(row,sort_keys=True)+'\n')
    try:
        root=Path(__file__).parent;receipt=json.loads(args.receipt.read_text())
        artifact_hash=digest(args.artifact.read_bytes())
        if artifact_hash!=receipt['artifact_sha256']:raise ValueError('build artifact identity mismatch')
        for base,field in ((root,'credit_sources'),(root.parent,'forward_sources')):
            for name,expected in receipt[field].items():
                if digest((base/name).read_bytes())!=expected:raise ValueError('compiled source identity mismatch: '+name)
        floats,parameters=source_parameters();native=NativeCredit(args.artifact,artifact_hash)
        coordinates,directions=difference_design()
        design={'coordinates':coordinates,'directions':[x[0] for x in directions],
                'steps':list(FD_STEPS),'episodes':['mixed_16_reset','mixed_16_no_reset']}
        (args.output/'finite_difference_design.json').write_text(json.dumps(design,indent=2,sort_keys=True)+'\n')
        manifest={'profile':CREDIT_PROFILE,'forward_profile':PROFILE,'source_commit':SOURCE_COMMIT,
            'compiler_commit':COMPILER_COMMIT,'artifact_sha256':artifact_hash,
            'parameters_q40_sha256':digest(encode(parameters)),
            'parameters_f32_sha256':digest(np.asarray(floats,dtype='<f4').tobytes()),
            'parameter_count':len(parameters),'trainable_count':TRAINABLE,'eligibility_words':ELIGIBILITY,
            'credit_output_bytes':CREDIT_OUTPUT_WORDS*8,'credit_work_bytes':CREDIT_WORK_WORDS*8,
            'request_bytes_at_16':(targets_input_start(16)+16*HEADS)*8,
            'gradient_absolute_target':GRAD_ABSOLUTE_TARGET,'gradient_relative_target':GRAD_RELATIVE_TARGET,
            'finest_fd_absolute_target':2e-9,'family_relative_l2_target':1e-3,
            'resource':json.loads(args.resource_evidence.read_text()),'platform':platform.platform(),'python':sys.version,
            'protocols':{f.name:digest(f.read_bytes()) for f in args.protocol_dir.glob('*.md')},
            'credit_sources':{f.name:digest(f.read_bytes()) for f in root.glob('*.py')},
            'forward_sources':receipt['forward_sources'],
            'finite_difference_design_sha256':digest((args.output/'finite_difference_design.json').read_bytes())}
        (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
        def valid(label,rows,state,targets,strong,continuation=None):
            start=time.perf_counter_ns();facts={};costs={};out=None
            req,initial=native.request(parameters,rows,state,targets,continuation)
            (args.output/(label+'.request.bin')).write_bytes(req)
            with (args.output/'dispatch.jsonl').open('a') as f:
                f.write(json.dumps({'case':label,'input_sha256':digest(req),'events':len(rows)})+'\n')
            try:
                status,out,costs=native.call_raw(req)
                (args.output/(label+'.output.bin')).write_bytes(out)
                if status:raise AssertionError('native refused declared valid case status='+str(status))
                got=native.decode(out,len(rows),parameters)
                integer=integer_credit(parameters,rows,state,targets,initial)
                for key in ('trace','state','gradient','eligibility','loss'):
                    if got[key]!=integer[key]:
                        if key in ('gradient','eligibility','state'):
                            at=next(i for i,(a,b) in enumerate(zip(got[key],integer[key])) if a!=b)
                            raise AssertionError(f'bit mismatch {key}[{at}]: native={got[key][at]} reference={integer[key][at]}')
                        raise AssertionError('bit mismatch '+key)
                real=continuous_credit(floats,rows,state,targets,initial)
                cache[label]=(got,real,rows,state,targets)
                facts=compare_forward(integer['trace'],integer['state'],(got['trace'],got['state']),real['trace'],real['state'])
                facts['bitexact_scalar_checks']+=TRAINABLE+ELIGIBILITY+1
                errors={};ratios={};violations=[]
                for key in ('gradient','eligibility','loss'):
                    actual=np.asarray(got[key],dtype=np.float64)/Q;expected=np.asarray(real[key],dtype=np.float64)
                    if not np.all(np.isfinite(expected)):raise AssertionError('nonfinite continuous '+key)
                    delta=np.abs(actual-expected);tolerance=GRAD_ABSOLUTE_TARGET+GRAD_RELATIVE_TARGET*np.abs(expected)
                    errors[key]=float(np.max(delta));ratios[key]=float(np.max(delta/tolerance))
                    if np.any(delta>tolerance):violations.append(key+' continuous tolerance')
                family_checks=[]
                if strong:
                    for family in range(2):
                        begin=family*PER_FAMILY;end=begin+PER_FAMILY;expected=real['gradient'][begin:end]
                        actual=np.asarray(got['gradient'][begin:end],dtype=np.float64)/Q
                        norm=float(np.linalg.norm(expected));relative=float(np.linalg.norm(actual-expected)/norm) if norm else float('inf')
                        nonzero=bool(np.any(actual!=0))
                        family_checks.append({'family':family,'continuous_gradient_l2':norm,'relative_l2_error':relative,'native_nonzero':nonzero})
                        if norm<=1e-8 or relative>1e-3 or not nonzero:violations.append('family '+str(family)+' false-zero/l2')
                facts.update(credit_max_absolute_errors=errors,credit_max_acceptance_ratios=ratios,
                    family_checks=family_checks,loss_native=got['loss']/Q,loss_continuous=real['loss'],
                    maximum_local_partial=integer['max_partial'],maximum_readout_adjoint=integer['max_adjoint'],
                    maximum_eligibility=integer['max_eligibility'])
                if violations:raise AssertionError('; '.join(violations))
                record({'case':label,'ok':True,'input_sha256':digest(req),'output_sha256':digest(out),**costs,**facts,
                        'harness_wall_ns':time.perf_counter_ns()-start})
                return got
            except BaseException:
                record({'case':label,'ok':False,'input_sha256':digest(req),'output_sha256':digest(out) if out is not None else None,
                        'failure':traceback.format_exc(),**costs,**facts,'harness_wall_ns':time.perf_counter_ns()-start})
                return None
        for label,rows,state,strong in selected_cases():valid(label,rows,state,target_rows(len(rows)),strong)
        for whole_label in ('mixed_16_reset','mixed_16_no_reset'):
            if whole_label not in cache:
                record({'case':whole_label+'_split','ok':False,'failure':'whole-case reference unavailable'});continue
            whole,_,rows,state,targets=cache[whole_label]
            first=valid(whole_label+'_first7',rows[:7],state,targets[:7],True)
            second=valid(whole_label+'_last9',rows[7:],first['state'],targets[7:],True,first['continuation']) if first else None
            try:
                if second is None:raise AssertionError('split call failed')
                if second['state']!=whole['state'] or second['eligibility']!=whole['eligibility']:
                    raise AssertionError('same-parameter split final state or eligibility differs')
                gradient_units=max(abs(Fraction(7*a+9*b,16)-c) for a,b,c in zip(first['gradient'],second['gradient'],whole['gradient']))
                loss_units=abs(Fraction(7*first['loss']+9*second['loss'],16)-whole['loss'])
                if gradient_units>2 or loss_units>2:raise AssertionError('weighted segment means exceeded two Q40 units')
                record({'case':whole_label+'_split','ok':True,'maximum_gradient_q40_units':float(gradient_units),
                        'loss_q40_units':float(loss_units),'final_state_and_eligibility_exact':True})
            except BaseException:record({'case':whole_label+'_split','ok':False,'failure':traceback.format_exc()})
        indices=np.asarray([parameter_index(i) for i in range(TRAINABLE)])
        for label in design['episodes']:
            if label not in cache:
                fd_record({'episode':label,'ok':False,'failure':'reference unavailable'});continue
            got,real,rows,state,targets=cache[label];tests=[(item,None) for item in coordinates]+directions
            for item,direction in tests:
                ref=float(real['gradient'][item['index']]) if direction is None else float(real['gradient']@direction)
                nat=got['gradient'][item['index']]/Q if direction is None else float((np.asarray(got['gradient'],dtype=np.float64)/Q)@direction)
                for step in FD_STEPS:
                    start=time.perf_counter_ns();row={'episode':label,**item,'step':step,'continuous_derivative':ref,'native_derivative':nat}
                    try:
                        plus=np.asarray(floats,dtype=np.float64).copy();minus=plus.copy()
                        if direction is None:
                            at=item['parameter_index'];plus[at]+=step;minus[at]-=step
                        else:plus[indices]+=step*direction;minus[indices]-=step*direction
                        upper=objective(plus,rows,state,targets);lower=objective(minus,rows,state,targets);observed=(upper-lower)/(2*step)
                        absolute=2e-9 if step==FD_STEPS[-1] else GRAD_ABSOLUTE_TARGET
                        tolerance=absolute+GRAD_RELATIVE_TARGET*abs(ref);ae=abs(ref-observed);ne=abs(nat-observed)
                        row.update(ok=bool(math.isfinite(observed) and ae<=tolerance and ne<=tolerance),
                            finite_difference=observed,upper_objective=upper,lower_objective=lower,
                            analytic_absolute_error=ae,native_absolute_error=ne,tolerance=tolerance)
                    except BaseException:row.update(ok=False,failure=traceback.format_exc())
                    row['harness_wall_ns']=time.perf_counter_ns()-start;fd_record(row)
        record({'case':'finite_difference_suite','ok':len(fd_records)==480 and all(r['ok'] for r in fd_records),
                'comparisons':len(fd_records),'failed_comparisons':sum(not r['ok'] for r in fd_records),'objective_evaluations_expected':960})
        if 'mixed_4' in cache:
            got,_,rows,_,targets=cache['mixed_4'];continuation=got['continuation'];state=got['state']
            changed=list(parameters);changed[parameter_index(0)]+=1
            altered=list(state);altered[0]=max(0,altered[0]-1) if altered[0] else 1
            negatives=[('parameter',changed,state,continuation),('primal',parameters,altered,continuation),
                ('checkpoint',parameters,state,replace(continuation,checkpoint_sha256='0'*64)),
                ('artifact',parameters,state,replace(continuation,artifact_sha256='0'*64))]
            for label,pp,ss,cc in negatives:
                before=native.calls;refused=False
                try:native.request(pp,rows,ss,targets,cc)
                except ValueError:refused=True
                record({'case':'continuation_identity_'+label,'ok':refused and native.calls==before,'native_dispatches':native.calls-before})
        label,rows,state,_=selected_cases()[0]
        req,_=native.request(parameters,rows,state,target_rows(1));words=list(struct.unpack('<'+'q'*(len(req)//8),req));invalid=[]
        for name,at,value in (('version',0,2),('eligibility',eligibility_input_start(1),ELIG_BOUND+1),
                              ('target',targets_input_start(1),Q+1)):
            bad=list(words);bad[at]=value;invalid.append((name,encode(bad),CREDIT_OUTPUT_WORDS*8))
        invalid.extend([('short_input',req[:-1],CREDIT_OUTPUT_WORDS*8),('short_output',req,CREDIT_OUTPUT_WORDS*8-1)])
        for name,raw,extent in invalid:
            status,out,costs=native.call_raw(raw,extent)
            record({'case':'invalid_'+name,'ok':bool(status and out==b'\xa5'*extent),'status':status,'input_sha256':digest(raw),**costs})
    except BaseException:record({'case':'harness','ok':False,'failure':traceback.format_exc()})
    finally:
        if native:native.close()
        summary={'ok':bool(records) and all(r['ok'] for r in records),'cases':len(records),
            'failed':[r['case'] for r in records if not r['ok']],'native_calls':native.calls if native else 0,
            'finite_difference_comparisons':len(fd_records),'failed_finite_differences':sum(not r['ok'] for r in fd_records),
            'bitexact_scalar_checks':sum(r.get('bitexact_scalar_checks',0) for r in records),
            'native_wall_ns':sum(r.get('native_wall_ns',0) for r in records),
            'native_cpu_ns':sum(r.get('native_cpu_ns',0) for r in records),
            'finite_difference_wall_ns':sum(r.get('harness_wall_ns',0) for r in fd_records),'total_wall_seconds':time.time()-started}
        (args.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))
    return 0 if summary['ok'] else 1

if __name__=='__main__':raise SystemExit(main())
