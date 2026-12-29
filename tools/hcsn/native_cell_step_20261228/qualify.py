"""Actual five-word native calls, exact integer/rational checks and prior bridge."""
import argparse
from fractions import Fraction as F
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import mpmath as mp
from inputs import fixtures
from numeric import PHI,S,Q,SYMBOL,WIDTHS,oracle
from reference import real_coefficients,rational_coefficients,advance
from runtime import Native,load,pin,save


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--native',required=True);ap.add_argument('--sha256',required=True)
    ap.add_argument('--prior-native');ap.add_argument('--out');ap.add_argument('--probe')
    args=ap.parse_args();resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if args.probe:
        values=json.loads(args.probe);fd,library,function=load(args.native,args.sha256)
        print(json.dumps(dict(native_loaded=True,arguments=values)),flush=True)
        print(function(*values),flush=True);os.close(fd);return 1
    if not args.out or not args.prior_native or sys.flags.optimize:
        raise ValueError('new output, prior native image and unoptimized Python required')
    out=Path(args.out);out.mkdir(parents=True,exist_ok=False);here=Path(__file__).resolve().parent
    data=fixtures();save(out/'INPUTS.json',data)
    sources={str(p):pin(p) for p in here.iterdir() if p.is_file()}
    for p in (Path(PHI.__file__),Path(PHI.EXP.__file__),here.parent/'native_phi_20261228/bridge.py',here.parent/'native_phi_20261228/runtime.py'):
        sources[str(p)]=pin(p)
    save(out/'FREEZE.json',dict(sources=sources,inputs=pin(out/'INPUTS.json'),native=pin(args.native),
        prior_native=pin(args.prior_native),frozen_before_native_calls=True,python=sys.version,mpmath=mp.__version__))
    mp.mp.dps=80;started=time.perf_counter();cpu=time.process_time()
    native=Native(args.native,args.sha256,out)
    rows=[];certificates=[];invalid=[];widths={name:0 for name in WIDTHS};report=dict(status='running')
    def check(values,location,reference=None,bound=F(0)):
        packed=native.call(values);spec=oracle(*values)
        if packed!=spec['packed']:raise ArithmeticError('native integer result differs from complete step oracle')
        coeff=real_coefficients(values[:4])
        for name,(lo,hi) in spec['intervals'].items():
            widths[name]=max(widths[name],hi-lo)
            if name in coeff and not mp.mpf(lo)/Q<=coeff[name]<=mp.mpf(hi)/Q:
                raise ArithmeticError('high precision coefficient escaped interval: '+name)
        if reference is None:
            reference=mp.mpf(values[4]>>32)/S,mp.mpf(values[4]&((1<<32)-1))/S
        reference=advance(reference,coeff)
        bound=F(122,125)*bound+F(spec['epsilon_words'],Q)
        error=max(abs(mp.mpf(x)/S-y) for x,y in zip(spec['state'],reference))
        if error>mp.mpf(bound.numerator)/bound.denominator:
            raise ArithmeticError('native state escaped proved error bound')
        rows.append(dict(sequence=native.durable-1,location=location,arguments=list(values),native_packed=packed,
            specification=spec,reference_state=[mp.nstr(x,82) for x in reference],
            real_coefficients={k:mp.nstr(v,82) for k,v in coeff.items()},error=mp.nstr(error,82),bound=str(bound)))
        return spec['state'],reference,bound
    try:
        for index,values in enumerate(data['cases']):check(values,dict(kind='grid',index=index))
        trajectory_start=len(rows)
        for trajectory in data['trajectories']:
            state=trajectory['initial_state'];reference=tuple(mp.mpf(x)/S for x in state);bound=F(0)
            for index,control in enumerate(trajectory['controls']):
                values=(*control,(state[0]<<32)|state[1])
                state,reference,bound=check(values,dict(kind='trajectory',name=trajectory['name'],step=index),reference,bound)
        for index in data['rational_case_indices']:
            values=data['cases'][index];spec=rows[index]['specification'];exact=rational_coefficients(values[:4])
            result={}
            for name,(lower,upper) in exact.items():
                lo,hi=spec['intervals'][name]
                if not F(lo,Q)<=lower<=upper<=F(hi,Q):raise ArithmeticError('exact rational enclosure failed')
                result[name]=dict(lower=[hex(lower.numerator),hex(lower.denominator)],
                                  upper=[hex(upper.numerator),hex(upper.denominator)])
            certificates.append(dict(case_index=index,arguments=values,coefficients=result))
        for index,values in enumerate(data['invalid']):
            command=[sys.executable,'-B',str(Path(__file__).resolve()),'--native',str(Path(args.native).resolve()),
                     '--sha256',args.sha256,'--probe',json.dumps(values)]
            child=subprocess.run(command,capture_output=True,timeout=10,check=False)
            (out/f'INVALID_{index}.stdout').write_bytes(child.stdout);(out/f'INVALID_{index}.stderr').write_bytes(child.stderr)
            prefix=(json.dumps(dict(native_loaded=True,arguments=values))+'\n').encode()
            ok=child.returncode==-signal.SIGABRT and child.stdout==prefix
            invalid.append(dict(arguments=values,returncode=child.returncode,ok=ok))
            if not ok:raise ArithmeticError('invalid input did not reach the expected native trap')
        command=[sys.executable,'-B',str(here/'prior_bridge.py'),'--inputs',str((out/'INPUTS.json').resolve()),
                 '--native',str(Path(args.prior_native).resolve()),'--out',str((out/'prior_bridge').resolve())]
        with (out/'PRIOR.stdout').open('xb') as so,(out/'PRIOR.stderr').open('xb') as se:
            baseline=subprocess.run(command,stdout=so,stderr=se,timeout=30,check=False)
        report['prior_process_exit_code']=baseline.returncode
        if baseline.returncode:raise RuntimeError('prior bridge process failed')
        prior=json.loads((out/'prior_bridge/RESULT.json').read_bytes())
        previous=json.loads((out/'prior_bridge/TRAJECTORIES.json').read_bytes())
        selected=rows[trajectory_start:]
        if len(previous)!=len(selected) or prior['status']!='passed':raise ArithmeticError('prior bridge incomplete')
        max_difference=F(0);max_prior_error=mp.mpf(0)
        for old,new in zip(previous,selected):
            location=new['location']
            if (old['name'],old['step'],old['control'])!=(location['name'],location['step'],new['arguments'][:4]):
                raise ArithmeticError('prior input alignment differs')
            distance=max(F(abs(x-y),S) for x,y in zip(old['after'],new['specification']['state']))
            prior_bound=F(old['bound']);combined=prior_bound+F(new['bound'])
            if distance>combined:raise ArithmeticError('native/prior difference exceeds both proved bounds')
            prior_error=max(abs(mp.mpf(x)/S-mp.mpf(y)) for x,y in zip(old['after'],new['reference_state']))
            if prior_error>mp.mpf(prior_bound.numerator)/prior_bound.denominator:
                raise ArithmeticError('prior bridge escaped its own bound')
            max_difference=max(max_difference,distance);max_prior_error=max(max_prior_error,prior_error)
        report.update(status='passed',prior_bridge=prior,compared_trajectory_steps=len(selected),
            maximum_native_vs_prior_difference=str(max_difference),maximum_prior_real_error=mp.nstr(max_prior_error,82))
    except BaseException as error:
        report.update(status='failed',error=repr(error),traceback=traceback.format_exc())
    finally:
        native.close(report['status']);save(out/'OBSERVATIONS.json',rows)
        save(out/'RATIONAL_CERTIFICATES.json',certificates);save(out/'INVALID.json',invalid)
        trajectory_rows=[r for r in rows if r['location']['kind']=='trajectory']
        report.update(schema='hepta.hcsn.native-cell-step-qualification.v1',native_attempted=native.attempted,
            native_returns_observed=native.observed,native_returns_durable=native.durable,
            invalid_native_attempts=len(invalid),grid_cases=len(rows)-len(trajectory_rows),trajectory_steps=len(trajectory_rows),
            exact_rational_cases=len(certificates),specified_interval_max_widths=widths,proved_interval_widths=WIDTHS,
            maximum_grid_error=max((float(r['error']) for r in rows if r['location']['kind']=='grid'),default=0),
            maximum_trajectory_error=max((float(r['error']) for r in trajectory_rows),default=0),
            maximum_propagated_bound=max((float(F(r['bound'])) for r in trajectory_rows),default=0),
            uniform_infinite_horizon_bound=str(F(109625,3*Q)),
            wall_seconds=time.perf_counter()-started,own_cpu_seconds=time.process_time()-cpu,
            children_cpu_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
            sources_unchanged=all(pin(p)==v for p,v in sources.items()),journal=pin(out/'NATIVE_RETURNS.jsonl'),
            native=pin(args.native),native_call_arguments='four Q24 channels/duration and packed state; no coefficients',
            model_training_steps=0,production_model_changed=False,independent_machine_refinement_proved=False)
        if not report['sources_unchanged']:report['status']='failed'
        save(out/'QUALIFICATION.json',report)
    print(json.dumps(report,sort_keys=True));return 0 if report['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
