"""One bounded new synthetic qualification; reviewed cleanup helper unchanged."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import types

ROOT=Path(__file__).resolve().parent
HELPER_SHA='64ca23e486dfe3ab7c3f23d34f7324a830064b22beb50149d6af1ea61bdc601c'
OLD_SHA='628d80375cd7e9c25de9efd1cf1642cca9a76faefe43654dabc4490025592b9e'
NAMES=['interval_arithmetic.py','interval_point_oracle.py','interval_solver.py',
       'independent_reference.py','test_interval_point_oracle.py','reference_point_oracle.py',
       'frozen_cleanup_helper.py','THEORY_ZH.md','API_V1.md','qualification_operator.py','independent_reference_v2.py',
       'test_interval_reference_completion_v2.py','qualification_operator_v2.py',
       'qualification_v1/CONTROLS.json','qualification_v1/OPERATOR_RECEIPT.json','QUALIFICATION_PROTOCOL_V1.json']
PROFILE=dict(cpus=1,threads=1,address_space_bytes=536870912,file_bytes=67108864,cpu_seconds=30,wall_seconds=40)


def identity(data):
    return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())


def identities():
    result={name:identity((ROOT/name).read_bytes()) for name in NAMES}
    if result['frozen_cleanup_helper.py']['sha256']!=HELPER_SHA:
        raise ValueError('reviewed cleanup helper identity changed')
    if result['reference_point_oracle.py']['sha256']!=OLD_SHA:
        raise ValueError('old reference core identity changed')
    return result


def constrain():
    os.setsid()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    for kind,value in ((resource.RLIMIT_AS,536870912),(resource.RLIMIT_FSIZE,67108864),
                       (resource.RLIMIT_CPU,30),(resource.RLIMIT_CORE,0)):
        resource.setrlimit(kind,(value,value))


def main():
    output=ROOT/'qualification_v2'
    output.mkdir(exist_ok=False)
    start=time.monotonic()
    self0,child0=resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt=dict(schema='hepta.interval-point.qualification-operator.v2',status='starting',profile=PROFILE,
        qualification_identity='pft971240-interval-point-supplement-20261231-v2',
        subprocess_attempted=0,subprocess_started=0,subprocess_completed=0,
        automatic_science_retry=False,real_NPZ_reads=0,model_forwards=0,
        actual_candidate_constructions=0,actual_bound_instantiations=0,
        physical_network_measured=False,initial_distribution_measured=False)
    process,helper,child_start,protocol_data=None,None,None,None
    before=None
    try:
        before=identities()
        receipt['source_before']=before
        protocol_data=(ROOT/'QUALIFICATION_PROTOCOL_V2.json').read_bytes()
        protocol=json.loads(protocol_data)
        if protocol['schema']!='hepta.interval-point.qualification-protocol.v2' or protocol['sources']!=before:
            raise ValueError('qualification source/protocol mismatch')
        if protocol['profile']!=PROFILE:
            raise ValueError('qualification profile mismatch')
        receipt['protocol_identity']=identity(protocol_data)
        helper=types.ModuleType('frozen_cleanup_helper')
        helper.__file__=str(ROOT/'frozen_cleanup_helper.py')
        exec(compile((ROOT/'frozen_cleanup_helper.py').read_bytes(),helper.__file__,'exec'),helper.__dict__)
        environment={k:v for k,v in os.environ.items() if k in ('PATH','LANG','LC_ALL','TZ')}
        environment.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0',OMP_NUM_THREADS='1',
                           OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
        receipt['subprocess_attempted']+=1
        child_start=time.monotonic()
        with (output/'STDOUT.private.txt').open('wb') as stdout, (output/'STDERR.private.txt').open('wb') as stderr:
            process=subprocess.Popen([sys.executable,'-B',str(ROOT/'test_interval_reference_completion_v2.py'),
                                      str(output/'CONTROLS.json')],stdout=stdout,stderr=stderr,
                                     env=environment,preexec_fn=constrain)
            receipt['subprocess_started']+=1
            try:
                code=process.wait(timeout=40)
                receipt['subprocess_completed']+=1
            except subprocess.TimeoutExpired:
                receipt['wall_timeout_observed']=True
                raise TimeoutError('qualification child wall limit exceeded')
        receipt['exit_code']=code
        controls=json.loads((output/'CONTROLS.json').read_text())
        receipt['controls_attempted']=controls['attempts']
        receipt['controls_passed']=controls['passed']
        receipt['counts']=controls['counts']
        receipt['status']='passed' if code==0 and controls['passed']==controls['attempts'] else 'failed'
    except BaseException as error:
        receipt.update(status='failed',error_type=type(error).__name__,error=str(error))
    finally:
        if helper is not None:
            helper.cleanup_child(process,receipt)
        else:
            receipt.update(cleanup_attempted=False,terminal_unknown=False,
                           child_handle_available=False,child_terminal_confirmed=False)
        child_end=time.monotonic()
        if receipt['terminal_unknown']:
            receipt['status']='failed'
        try:
            after=identities()
            receipt['source_after']=after
            receipt['sources_unchanged']=before==after and protocol_data==(ROOT/'QUALIFICATION_PROTOCOL_V2.json').read_bytes()
            if not receipt['sources_unchanged']: receipt['status']='failed'
        except BaseException as error:
            receipt.update(status='failed',source_after_check_error=type(error).__name__,sources_unchanged=False)
        child1,self1=resource.getrusage(resource.RUSAGE_CHILDREN),resource.getrusage(resource.RUSAGE_SELF)
        measured=child_start is not None and not receipt['terminal_unknown']
        receipt['whole_child_cost']=dict(
            wall_seconds=None if child_start is None else child_end-child_start,
            cpu_user_seconds=child1.ru_utime-child0.ru_utime if measured else None,
            cpu_system_seconds=child1.ru_stime-child0.ru_stime if measured else None,
            peak_rss_kib=child1.ru_maxrss if measured else None,
            complete_child_cost_available=measured,
            scope='entire new controls child including conversion, imports, old small references, serialization and bounded reap')
        receipt['operator_main_cost']=dict(wall_seconds=time.monotonic()-start,
            cpu_user_seconds=self1.ru_utime-self0.ru_utime,cpu_system_seconds=self1.ru_stime-self0.ru_stime,
            scope='operator main excluding own interpreter startup; child CPU excluded')
        receipt['artifacts']={}
        for name in ('CONTROLS.json','STDOUT.private.txt','STDERR.private.txt'):
            p=output/name
            if p.exists(): receipt['artifacts'][name]=identity(p.read_bytes())
        (output/'OPERATOR_RECEIPT.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    print(json.dumps(receipt,sort_keys=True))
    return 0 if receipt['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
