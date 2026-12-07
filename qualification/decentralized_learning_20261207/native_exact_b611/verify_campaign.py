"""Actual native/Python exact-relation replay, tamper refusals and paired costs."""
import argparse
import copy
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()
def read(path):return json.loads(Path(path).read_bytes())
def save(path,value):
    with Path(path).open('x') as f:json.dump(value,f,sort_keys=True,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
def frac(row):return Fraction(int(row['numerator']),int(row['denominator']))

def child(command,out):
    out.mkdir(parents=True,exist_ok=False);result_path=out/'RELATION.json';command=command+[str(result_path)]
    save(out/'INTENT.json',dict(command=command,timeout_seconds=60))
    start=time.perf_counter_ns();before=resource.getrusage(resource.RUSAGE_CHILDREN);timeout=False
    with (out/'stdout.txt').open('xb') as so,(out/'stderr.txt').open('xb') as se:
        p=subprocess.Popen(command,stdout=so,stderr=se,start_new_session=True)
        try:code=p.wait(timeout=60)
        except subprocess.TimeoutExpired:timeout=True;os.killpg(p.pid,signal.SIGKILL);code=p.wait()
    wall=time.perf_counter_ns()-start;after=resource.getrusage(resource.RUSAGE_CHILDREN)
    result=dict(returncode=code,timed_out=timeout,whole_child_observed_wall_ns=wall,
                cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                result_present=result_path.exists(),stdout_sha256=sha(out/'stdout.txt'),stderr_sha256=sha(out/'stderr.txt'))
    save(out/'EXECUTION.json',result);return result,read(result_path) if result_path.exists() else None

def main():
    p=argparse.ArgumentParser()
    for name in ['binary','binary-pin','prior-root','prior-manifest','protocol','python-reference','out']:p.add_argument('--'+name,required=True)
    args=p.parse_args();base=Path(args.prior_root);out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    protocol=read(args.protocol);assert protocol['profile']=='native-exact-relation-replay-and-cost-v1'
    assert sha(args.binary)==args.binary_pin and sha(args.prior_manifest)==protocol['prior_manifest_sha256']
    assert sha(args.python_reference)==protocol['prior_python_reference_sha256']
    entries={row['path']:row for row in read(args.prior_manifest)['files']}
    cases=[]
    numerical=base/'numerical-campaign-01'
    for row in read(numerical/'RESULT.json')['rows']:
        if 'relation' not in row:continue
        root=numerical/row['case'];native=root/'native'
        cases.append(dict(name='numerical/'+row['case'],paths=[native/'INPUT.json',native/'PARENT.json',native/'CANDIDATE.json',native/'RESULT.json',native/'RESULT.json'],mode='native_successor',expected=root/'EXACT_RELATION.json'))
    optimizer=base/'optimizer-diagnosis-01'
    for ridge in [.01,.1,1.0,10.0]:
        root=optimizer/('lambda-'+str(ridge));native=root/'native'
        cases.append(dict(name='optimizer/'+root.name+'/native_dual',paths=[root/'INPUT.json',native/'PARENT.json',native/'CANDIDATE.json',native/'RESULT.json',native/'RESULT.json'],mode='native_successor',expected=root/'NATIVE_EXACT_RELATION.json'))
        for method in ['sgd-8','sgd-32','sgd-128','sgd-512','lbfgs']:
            case=root/method
            cases.append(dict(name='optimizer/'+root.name+'/'+method,paths=[root/'INPUT.json',native/'PARENT.json',case/'native/PARENT.json',native/'RESULT.json',case/'native/MAP.json'],mode='standalone_parameter_readback',expected=case/'EXACT_RELATION.json'))
    assert len(cases)==36
    for case in cases:
        for path in case['paths']+[case['expected']]:
            pin=entries['runs/'+str(path.relative_to(base))];assert path.stat().st_size==pin['bytes'] and sha(path)==pin['sha256']
    save(out/'INTENT.json',dict(protocol=protocol,protocol_sha256=sha(args.protocol),binary_sha256=args.binary_pin,
        script_sha256=sha(__file__),all_prior_input_files_match_original_manifest=True,
        cases=[dict(name=c['name'],paths=[str(p) for p in c['paths']],mode=c['mode'],expected=str(c['expected'])) for c in cases]))
    def command(case,method):
        lead=[str(args.binary)] if method=='A' else [sys.executable,str(Path(__file__).with_name('python_reference.py')),args.python_reference]
        return lead+[str(p) for p in case['paths']]+[case['mode']]
    def equal(actual,expected):
        assert actual['integer_kernel_all_rows_equal'] and actual['full_head_output_bounds_checked']
        assert all(frac(actual[k])==frac(expected[k]) for k in protocol['exact_fraction_keys'])
        assert actual['absolute_gap_le_one_millionth']==expected['absolute_gap_le_one_millionth']
    results=[]
    for i,case in enumerate(cases):
        execution,value=child(command(case,'A'),out/('positive-%02d'%i));assert execution['returncode']==0 and not execution['timed_out']
        equal(value,read(case['expected']));results.append(dict(case=case['name'],status='passed',execution=execution,verify_ns=value['verify_nanos'],exact_fractions_equal=True))
    paired=[]
    for case_name in protocol['paired_cases']:
        case=next(v for v in cases if v['name']==case_name)
        for order in protocol['paired_orders']:
            for index,method in enumerate(order):
                target=out/'paired'/case_name.replace('/','_')/(order+'-'+str(index)+'-'+method)
                execution,value=child(command(case,method),target);assert execution['returncode']==0 and not execution['timed_out'];equal(value,read(case['expected']))
                paired.append(dict(case=case_name,order=order,index=index,method=method,execution=execution,
                    internal_verify_ns=value.get('verify_nanos',value.get('elapsed_ns')),exact_fractions_equal=True))
    control_base=cases[0]
    expected_errors={'score_numeric':'integer kernel mismatch','score_boolean':'integer kernel mismatch',
        'declared_parent':'declared parent','ridge_zero':'positive bounded ridge','label_boolean':'expected usize',
        'wrong_generation_mode':'same generation only','canonical_artifact_tamper':'Head(',
        'oversized_input':'bounded regular input','output_range':'native output range refusal'}
    controls=[]
    for name in protocol['negative_controls']:
        folder=out/'controls'/name;folder.mkdir(parents=True);case=copy.deepcopy(control_base)
        if name in ['score_numeric','score_boolean']:
            value=read(case['paths'][4]);value['candidate_validation'][0][0]=value['candidate_validation'][0][0]+1 if name=='score_numeric' else False
            path=folder/'scores.json';save(path,value);case['paths'][4]=path
        elif name in ['declared_parent','ridge_zero','label_boolean']:
            value=read(case['paths'][0])
            if name=='declared_parent':value['parent_action_weights_q24'][0]+=1
            elif name=='ridge_zero':value['ridge']=0.0
            else:value['train'][0]['action']=False
            path=folder/'input.json';save(path,value);case['paths'][0]=path
        elif name=='wrong_generation_mode':case['mode']='standalone_parameter_readback'
        elif name=='canonical_artifact_tamper':
            value=read(case['paths'][2]);value['head_digest'][0]^=1;path=folder/'candidate.json';save(path,value);case['paths'][2]=path
        elif name=='oversized_input':
            path=folder/'oversized.json'
            with path.open('xb') as f:f.truncate(32*1024*1024+1)
            case['paths'][0]=path
        elif name=='output_range':
            root=numerical/'native_output_range';case['paths'][0]=root/'INPUT.json';case['paths'][1]=root/'native/PARENT.json';case['paths'][2]=case['paths'][1];case['mode']='standalone_parameter_readback'
        execution,value=child(command(case,'A'),folder/'execution');stderr=(folder/'execution/stderr.txt').read_text()
        assert execution['returncode']!=0 and not execution['timed_out'] and value is None and expected_errors[name] in stderr
        controls.append(dict(case=name,status='passed',execution=execution,actual_error=stderr))
    result=dict(status='passed',positive_cases=results,negative_controls=controls,paired=paired,
                new_fits=0,new_backward_calls=0,new_model_forwards=0,new_fresh_evaluations=0,
                authority_or_usefulness_issued=False)
    save(out/'RESULT.json',result);print(json.dumps(dict(status='passed',positive_cases=len(results),negative_controls=len(controls),paired_children=len(paired))))

if __name__=='__main__':main()
