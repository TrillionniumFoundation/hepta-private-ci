"""One explicit desktop F or R. The reviewed scientific implementation is inherited."""
import os
import time
ENTRY=time.monotonic()
os.environ['HEPTA_PROJECTION_SCIENCE_START']=str(ENTRY)
import argparse
import json
from pathlib import Path
import resource
import sys
import traceback
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'controls'))
import desktop_io as io
import desktop_contract as dc
import desktop_admission as admission
import desktop_performance as performance
from desktop_placement import select as select_placement


def main():
    budget=io.Budget(1200,180,start=ENTRY)
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS,(16 << 30,16 << 30))
    resource.setrlimit(resource.RLIMIT_CPU,(1260,1320))
    resource.setrlimit(resource.RLIMIT_FSIZE,(96 << 20,96 << 20))
    initial_affinity=sorted(os.sched_getaffinity(0))
    # No implicit first-core placement; selection follows the actual root binding.
    if os.nice(0)<15:os.nice(15-os.nice(0))
    unit=None; claimed=False;dispatched=False
    control_samples=[performance.snapshot('desktop_entry',ENTRY)]
    try:
        parser=argparse.ArgumentParser();parser.add_argument('--binding',required=True);parser.add_argument('--binding-sha256',required=True)
        a=parser.parse_args()
        raw=io.read(a.binding,1 << 20,check=budget.work_check)
        io.need(io.pin(raw)['sha256']==a.binding_sha256,'Exact complete root-authored unit binding')
        cfg=dc.unit_config(raw)
        placement=select_placement(cfg['placement'],cfg['source_manifest_sha256'],initial_affinity,budget.work_check)
        control_samples.append(performance.snapshot('explicit_cpu_selected',ENTRY))
        io.need(ROOT==dc.SOURCE and sys.executable==dc.PYTHON and Path(sys.executable).resolve()==Path(dc.PYTHON),
                'Actual independent desktop entry, with the one prepared interpreter')
        io.source(ROOT,cfg['source_manifest_sha256'],budget.work_check)
        control_samples.append(performance.snapshot('source_admission_complete',ENTRY))
        wanted,request_raw=dc.request_input(cfg,raw,a.binding,cfg['stage'],budget.work_check)
        c,unused=dc.contract(ROOT,budget.work_check)
        control_samples.append(performance.snapshot('preparation_admission_begin',ENTRY))
        prep=admission.preparation(cfg['preparation'],cfg['source_manifest_sha256'],budget.work_check)
        control_samples.append(performance.snapshot('preparation_admission_complete',ENTRY))
        unit=Path.cwd().resolve()
        marker=unit/(cfg['stage']+'.ENTRY_CLAIM.json')
        io.write(marker,io.canonical({'schema':'ndu.desktop-projection.once-claim.v1',
                 'binding':{'path':a.binding,**io.pin(raw)},'normal_request':io.pin(request_raw)}),1 << 20,budget.work_check)
        claimed=True
        fproof=None
        if cfg['stage']=='replay':
            fproof=admission.completed_unit(cfg['forward_actual'],cfg['source_manifest_sha256'],
                                           'forward',cfg['unit_id'],budget.work_check)
            io.need(io.canonical(fproof['unit_binding']['preparation'])==io.canonical(cfg['preparation']),
                    'F and R use the same actual shared preparation')
            froot=dc.work_root('forward',cfg['unit_id'])/'forward_once_v1'
            fr={'path':str(froot/'FORWARD_REPORT.json'),
                **io.whole(froot/'FORWARD_REPORT.json',cap=1 << 20,check=budget.work_check)}
            io.need(cfg['input']['forward_store']==str(froot/'returns')
                    and cfg['input']['forward_report']==fr
                    and cfg['input']['forward_journal']==fproof['original_complete_typed_report']['whole_journal'],
                    'Original F full store/report/journal selected by its successful normal and archive')
        available=io.resources(c['limits']['minimum_mem_available_bytes'])
        preflight={'schema':'ndu.desktop-projection.preflight.v1','passed':True,'host':'desktop',
                   'unit_binding':{'path':a.binding,**io.pin(raw)},'normal_request':io.pin(request_raw),
                   'source_manifest_sha256':cfg['source_manifest_sha256'],
                   'preparation_normal_job':prep['normal_job'],'actual_meminfo':available,
                   'actual_rlimits':{'AS':list(resource.getrlimit(resource.RLIMIT_AS)),
                                    'CPU':list(resource.getrlimit(resource.RLIMIT_CPU)),
                                    'FSIZE':list(resource.getrlimit(resource.RLIMIT_FSIZE))},
                   'actual_affinity':sorted(os.sched_getaffinity(0)),'initial_allowed_affinity':initial_affinity,
                   'row_cpu_selection':'explicit root CPU;one core per process;not exclusive',
                   'actual_placement':placement,'control_stage_samples':control_samples,
                   'invoked_executable':sys.executable,
                   'forward_archive_admission':fproof,'current_unit_normal_not_yet_completed':True,
                   'provider_attestation_claimed':False,'model_calls_before_this_point':0}
        pp=io.write(unit/(cfg['stage']+'.DESKTOP_ADMISSION.json'),io.canonical(preflight),2 << 20,budget.work_check)
        context={'schema':'ndu.desktop-projection.environment-context.v1',
                 'unit_binding':{'path':a.binding,**io.pin(raw)},
                 'normal_request':{'path':cfg['normal_request_path'],**io.pin(request_raw)},
                 'preparation':cfg['preparation'],'preflight':pp}
        context_raw=io.canonical(context)
        io.need(len(context_raw)<=65536,'Bounded complete desktop context')
        os.environ['NDU_DESKTOP_PROJECTION_CONTEXT']=context_raw.decode()
        for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS',
                    'VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS','RAYON_NUM_THREADS'):
            os.environ[key]='1'
        os.environ.update(PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
                          HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
        scientific=io.write(unit/(cfg['stage']+'.SCIENCE_BINDING.json'),io.canonical(dc.science_binding(cfg)),1 << 20,budget.work_check)
        sys.path.insert(0,str(ROOT/'source'))
        sys.argv=[str(ROOT/'source/ep_entry.py'),'--binding',scientific['path'],
                  '--binding-sha256',scientific['sha256']]
        budget.work_check()
        from ep_entry import main as inherited_main
        dispatched=True
        inherited_main()
        raise RuntimeError('Inherited ep_entry must terminate inside its original deadline')
    except BaseException as error:
        budget.close()
        record={'schema':'ndu.desktop-projection.preflight-failure.v1','passed':False,
                'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc(),
                'no_automatic_retry':True,'model_entry_dispatched':dispatched}
        if claimed:
            io.write(unit/(cfg['stage']+'.PREFLIGHT_FAILURE.json'),io.canonical(record),1 << 20,budget.check)
        print(json.dumps(record,sort_keys=True),flush=True)
        budget.check();os._exit(1)


if __name__=='__main__':
    main()
