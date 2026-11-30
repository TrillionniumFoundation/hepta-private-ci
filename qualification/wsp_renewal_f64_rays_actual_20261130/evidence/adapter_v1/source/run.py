"""One fixed parent, four frozen rays, one bounded owned GEN search; no retries."""
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback


def main():
    begun=time.monotonic()
    protocol_path,protocol_sha,config_path,output_path=sys.argv[1:]
    source=Path(protocol_path).resolve().parent;output=Path(output_path)
    output.mkdir(mode=0o700,exist_ok=False)
    result=dict(schema='hepta-four-frozen-rays-actual-v1',status='FAILED',error=None,
        work={},source_work=None,fit=None,search=None,production_adoption=False,fresh_generalization=False,
        neural_training_calls=0,numerical_fitting_solver_calls=0,new_worlds=0,entropy_calls=0)
    work=result['work'];store=vg=frontier=None
    def budget():
        if time.process_time()>110 or time.monotonic()-begun>130:
            raise TimeoutError('fixed scientific body reserve; no continuation/retry')
    def alarm(_sig,_frame):raise TimeoutError('fixed scientific wall alarm')
    signal.signal(signal.SIGALRM,alarm);signal.alarm(135)
    try:
        raw=Path(protocol_path).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=protocol_sha:raise ValueError('complete frozen protocol')
        p=json.loads(raw)
        if p['status']!='FROZEN_FOR_ONE_LOCAL_STUDY' or p['numeric_source_contract'] is None:
            raise ValueError('unfrozen source/numerical/owned study')
        for name,pin in p['source_files'].items():
            relative=Path(name)
            if relative.is_absolute() or '..' in relative.parts:raise ValueError('relative source closure')
            body=(source/relative).read_bytes()
            if dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())!=pin:
                raise ValueError('complete source identity')
        local=('records','ray_records','ray_inputs','ray_trial','ray_interval','ordered_dp','ray_search','numeric_contract')
        refs=('data_contract','value_graph','exact_dag_certificate','fresh_io')
        if any(n in sys.modules for n in local+refs):raise ValueError('foreign preloaded study module')
        sys.path.insert(0,str(source/'reference'))
        import numpy as np
        import records
        import ray_records
        import ray_inputs
        import ray_trial
        import ray_interval
        import ordered_dp
        import ray_search
        import numeric_contract
        import data_contract as dc
        import value_graph as vg
        import exact_dag_certificate as exact
        import fresh_io
        for name in local+refs:
            module=sys.modules[name];expected=source if name in local else source/'reference'
            if Path(module.__file__).resolve().parent!=expected:raise ValueError('authenticated module origin')
        config=records.parsed(Path(config_path).read_bytes())
        if set(config)!={'fit','original_root','calibration'} or type(config['fit'])is not int or config['fit'] not in ray_inputs.FITS:
            raise ValueError('frozen fit with location-only private inputs')
        fit=config['fit'];result['fit']=fit
        if (p['fit_order']!=list(ray_inputs.FITS) or p['endpoint_order']!=list(ray_inputs.ARMS[1:])
                or p['search_caps']!={'points':16,'interval_bounds':24}):
            raise ValueError('fixed five-parent/four-direction search scope')
        if (np.__version__!='2.3.5' or sys.version_info[:2]!=(3,12) or sys.byteorder!='little'
                or len(os.sched_getaffinity(0))!=1 or not sys.dont_write_bytecode
                or any(os.environ.get(k)!='1' for k in p['threadpool_variables'])
                or len(list(Path('/proc/self/task').iterdir()))!=1):
            raise ValueError('fixed owned single-thread numerical process')
        store=ray_records.RayRecords(output,np,fit,work,vg.WORK,budget)
        root=Path(config['original_root'])
        numeric=numeric_contract.capsule(root/'numerical/mxcsr.so',p)
        store.put('NUMERIC_BEFORE.json',numeric)
        original,members,bases=ray_inputs.original_inputs(root,p['original_protocol'],work,budget)
        cached=ray_inputs.load_calibration(config['calibration'],p['calibration_prior'],original,bases,fit,np,dc,work,budget)
        if (records.parsed(ray_inputs.checked(config['calibration']['protocol'],p['calibration_prior']['protocol']))['original_protocol']
                !=p['original_protocol']):raise ValueError('same original170 family')
        store.put('CUSTODY.json',cached['custody'])
        store.put('INPUTS.json',dict(original_protocol=p['original_protocol'],
            members=[{k:x[k] for k in ('path','bytes','sha256')} for x in members],
            fit=fit,prior_models_authenticated=work['prior_saved_models_verified']))
        worlds=ray_inputs.worlds(root,original,fit,cached,np,dc,work,budget)
        if len(worlds)!=32 or sum(len(x['h']) for x in worlds)>20000:raise ValueError('bounded complete32 GEN worlds')
        if cached['heads']['KEEP'].tobytes()!=dc.head(bases[fit]).tobytes():raise ValueError('incumbent endpoint word identity')
        problem=ray_trial.ActualProblem(fit,bases[fit],[cached['heads'][n] for n in ray_inputs.ARMS[1:]],
            worlds,(dc,vg,exact),store,work,budget,numeric_contract.StrictCall(vg,work,budget))
        frontier=ray_trial.ActualFrontier(problem,**dict(max_points=p['search_caps']['points'],max_bounds=p['search_caps']['interval_bounds']))
        result['search_outcome']=frontier.advance()
        result['search']=ray_records.jsonable(frontier.snapshot())
        result['best_complete_arrays_archive']=store.best
        result['mean_best_retention_gate']=frontier.best['quality']
        result['declared_GEN_route']='MEAN_BEST' if frontier.best['quality']['passes_declared_GEN_gate'] else 'KEEP'
        result['route_scope']='GEN optimization and explicit32-world acceptance only; no deployment or fresh evidence'
        points=work.get('actual_points_completed',0);rows=sum(len(x['h']) for x in worlds)
        expected={k:0 for k in vg.WORK};expected.update(readout_forward_calls=(1+points)*32,
            readout_forward_rows=(1+points)*rows,complete_policy_DPs=(1+points)*32)
        if (vg.WORK!=expected or points!=problem.point_count or points!=frontier.point_attempts
                or work.get('point_exact_certificate_completed',0)!=points*32
                or work.get('point_exact_DPs_completed',0)!=points*64
                or work.get('point_exact_occupancy_passes_completed',0)!=points*32
                or work['original_sum_rows_verified']!=(1+points)*rows):
            raise ArithmeticError('actual complete original call accounting')
        after=numeric_contract.capsule(root/'numerical/mxcsr.so',p)
        store.put('NUMERIC_AFTER.json',after)
        if {k:v for k,v in after['capsule'].items() if k!='mxcsr_hex'}!={k:v for k,v in numeric['capsule'].items() if k!='mxcsr_hex'}:
            raise ValueError('actual numerical mode/source changed')
        for item in members:
            budget();ray_inputs.checked(root/item['path'],{k:item[k] for k in ('bytes','sha256')})
        work['closing_original_file_checks_completed']=170
        result['frame_index']=store.finish();budget();result['status']='COMPLETE'
    except BaseException:
        result['error']=traceback.format_exc()
    finally:
        signal.alarm(0)
        if frontier is not None:
            result['search']=ray_records.jsonable(frontier.snapshot())
        if store is not None and 'frame_index' not in result:
            try:
                result['failed_prefix_index']=store.put('FRAME_PREFIX_INDEX.json',dict(frames=store.frames,
                    frame_write_unknown=store.blocked,raw_write_unknown=store.raw_write_unknown,
                    current=dict(store.current),best=store.best,science_resume_permitted=False),final=True)
            except BaseException:result['prefix_index_error']=traceback.format_exc()
        result.update(source_work=dict(vg.WORK) if vg is not None else None,
            phase_costs=store.phase_costs if store is not None else None,
            process_cpu_seconds=time.process_time(),wall_seconds=time.monotonic()-begun,
            cost_scope='Absolute science process before final save; owned wait4 and external exit additionally include saves/exit. Inclusive phase costs are not summed again.')
        if store is None:
            body=(json.dumps(result,sort_keys=True,allow_nan=False)+'\n').encode()
            with (output/'RESULT.json').open('xb') as stream:stream.write(body);stream.flush();os.fsync(stream.fileno())
        else:store.put('RESULT.json',result,final=True)
    return 0 if result['status']=='COMPLETE' else 1


if __name__=='__main__':raise SystemExit(main())
