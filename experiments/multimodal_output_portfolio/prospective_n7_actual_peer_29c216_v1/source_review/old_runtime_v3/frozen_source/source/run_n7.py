"""One bounded authorized N7 stage; never starts the next normal stage."""
import argparse
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from n7_bootstrap import paths
ROOT=paths()
from actor72_io import read,save,write,identity,error_row
from n7_runtime_io import preserve,manifest
from pp_io import parse
from n7_contract import PROFILE,STAGES,stage_root,ADDRESS_SPACE,input_keys,actual_matrix
from n7_artifacts import require_success_archive


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--stage',choices=tuple(STAGES),required=True)
    for n in ('source-manifest','executor-manifest','published-commit','publication-sha256','input-binding-sha256'):
        ap.add_argument('--'+n,required=True)
    for n in ('output','publication','input-binding'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--native-binding',type=Path);ap.add_argument('--native-binding-sha256')
    args=ap.parse_args();spec=STAGES[args.stage];out=args.output;control=ROOT.parent
    if (out!=stage_root(args.stage)/'science' or ROOT!=stage_root(args.stage)/'control/source'
            or not out.is_absolute() or any(p.is_symlink() for p in (out,*out.parents))
            or (args.stage=='S')!=(args.native_binding is not None)
            or (args.native_binding is None)!=(args.native_binding_sha256 is None)):
        raise ValueError('Exact new output/source/native boundary')
    os.umask(0o077);out.mkdir(exist_ok=False)
    began=time.monotonic();errors=[];failure=None;envstate=None;files=None;study=None;result=None
    source_scope={};archive=None;freeze=None;entered=False
    try:
        files=manifest(ROOT,'SOURCE_MANIFEST.json',args.source_manifest)
        limits={'RLIMIT_AS':[ADDRESS_SPACE]*2,'RLIMIT_CPU':spec['cpu_seconds'],
            'RLIMIT_FSIZE':[spec['science_archive_bytes']]*2,'RLIMIT_CORE':[0,0]}
        for name,v in limits.items():resource.setrlimit(getattr(resource,name),tuple(v))
        cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[0]})
        save(out/'LIMITS.json',{'requested':limits,'actual':{n:list(resource.getrlimit(getattr(resource,n))) for n in limits},
            'affinity':sorted(os.sched_getaffinity(0)),'native_limits_separate_per_process':True,
            'work_seconds_upper_bound':spec['work_seconds'],'measured_runtime_claimed':False})
        pubraw=read(args.publication,1<<20);inputraw=read(args.input_binding,16<<20)
        write(out/'PUBLICATION.original.json',pubraw);write(out/'INPUT_BINDING.original.json',inputraw)
        if identity(pubraw)['sha256']!=args.publication_sha256 or identity(inputraw)['sha256']!=args.input_binding_sha256:
            raise ValueError('Actual full publication/input binding identity')
        pub=parse(pubraw);binding=parse(inputraw)
        if (pub['schema']!='ndu.modal4.n7.publication.v2' or pub['stage']!=args.stage
                or pub['commit']!=args.published_commit or pub['source_manifest_sha256']!=args.source_manifest
                or pub['executor_manifest_sha256']!=args.executor_manifest or pub['authorize_once']!=spec['normal_key']
                or pub['source_full_readback_passed'] is not True or pub['actual_checkpoint_export_verified'] is not True
                or pub['automatic_followup'] is not False or pub['new_compile_runs']!=0
                or set(binding)!=input_keys(args.stage) or binding['schema']!='ndu.modal4.n7.input.v2'
                or binding['stage']!=args.stage or binding['source_manifest_sha256']!=args.source_manifest
                or binding['executor_manifest_sha256']!=args.executor_manifest):
            raise ValueError('Exact reviewed immutable stage, not a template or automatic followup')
        if args.stage in ('T','S') and pub['actual_G_and_independent_R_verified'] is not True:
            raise ValueError('Actual G/R must precede any new private transfer or scoring')
        from mm4_environment import before,after,imported_source_files
        envstate=before(ROOT/'vendor_b2',out)
        def timeout(signum,frame):raise TimeoutError('Fixed N7 stage work deadline')
        signal.signal(signal.SIGALRM,timeout);signal.setitimer(signal.ITIMER_REAL,spec['work_seconds'])
        def guard():
            if time.monotonic()-began>=spec['work_seconds']:raise TimeoutError('Fixed complete N7 work bound')
        from n7_admission import checkpoint,generation,readback,run_readback,target_install
        freeze,checkpoint_proof=checkpoint(binding['checkpoint_export'],binding['model_freeze_identity'])
        save(out/'CHECKPOINT_ADMISSION.json',checkpoint_proof)
        source_scope={'source_sha':args.source_manifest,'executor_sha':args.executor_manifest,
            'source_files':files,'executor_files':manifest(control/'execution','EXECUTOR_MANIFEST.json',args.executor_manifest)}
        if args.stage=='G':
            from n7_upstream import admit_upstream
            from pe_prediction import generate
            admitted,public,plan,upstream=admit_upstream(binding['upstream'],freeze,source_root=ROOT,output=out/'upstream')
            entered=True
            study=generate(freeze,admitted,output=out/'generated',source_sha=args.source_manifest)
            extra={'public_binding':public,'preparation_plan':plan,'upstream_admission':upstream}
        else:
            gen,public,gproof,_=generation(binding['generation'],freeze,**source_scope)
            save(out/'GENERATION_ADMISSION.json',gproof)
            if args.stage=='R':
                entered=True;study=run_readback(gen,freeze,gproof);extra={}
            else:
                _,rproof,_=readback(binding['independent_readback'],freeze,binding['generation'],gen,gproof,**source_scope)
                save(out/'INDEPENDENT_READBACK_ADMISSION.json',rproof)
                if args.stage=='T':
                    from n7_install import install
                    entered=True
                    study=install(binding['operator_packet'],binding['operator_history'],public,freeze,rproof,
                        output=out/'installed',guard=guard);extra={}
                else:
                    from n7_score import run
                    native_raw=read(args.native_binding,65536)
                    if identity(native_raw)['sha256']!=args.native_binding_sha256:raise ValueError('Actual native executable copy binding')
                    write(out/'NATIVE_BINDING.original.json',native_raw);native=parse(native_raw)
                    release,release_proof,_=target_install(binding['target_release'],freeze,binding['generation'],
                        binding['independent_readback'],rproof,public,**source_scope)
                    save(out/'TARGET_RELEASE_ADMISSION.json',release_proof)
                    entered=True
                    study=run(freeze,public,gen,gproof,release,release_proof,output=out/'scored',
                        source_sha=args.source_manifest,native_binding=native,guard=guard);extra={}
        guard()
        result={'schema':'ndu.modal4.n7.actual-result.v2','profile':PROFILE,'passed':True,'stage':args.stage,
            'source_manifest_sha256':args.source_manifest,'executor_manifest_sha256':args.executor_manifest,
            'model_freeze_identity':freeze['identity'],'freeze':freeze,'matrix':actual_matrix(freeze),'study':study,
            'test_DP_LP_updates_FD_VJP_reselection':0,'automatic_adoption':False,**extra}
        from mm4_public import save as public_save
        public_save(out/'RESULT.json',result)
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        try:save(out/'FAILED.json',failure)
        except BaseException as err:error_row(errors,'failed_retention',err)
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        if envstate is not None:
            try:after(envstate,out)
            except BaseException as exc:error_row(errors,'environment_after',exc)
        try:
            current=manifest(ROOT,'SOURCE_MANIFEST.json',args.source_manifest)
            save(out/'SOURCE_AFTER.json',{'source_manifest_sha256':args.source_manifest,'files':current,'unchanged':current==files})
            if current!=files:raise ValueError('Whole source changed')
        except BaseException as exc:error_row(errors,'source_after',exc)
        try:
            if files is not None:save(out/'IMPORTED_SOURCES.json',imported_source_files(ROOT,files))
        except BaseException as exc:error_row(errors,'imported_sources',exc)
        try:save(out/'PROCESS.json',{'stage':args.stage,'passed':failure is None and not errors,'error':failure,
            'finalization_errors':list(errors),'stage_body_entered':entered,'elapsed_seconds':time.monotonic()-began,
            'automatic_retry':False,'new_encoder_calls_in_this_normal':0})
        except BaseException as exc:error_row(errors,'process_retention',exc)
        archive=preserve(out,stage_root(args.stage)/'science.original.zip',spec['science_archive_bytes'])
        try:require_success_archive(archive)
        except BaseException as exc:error_row(errors,'complete_science_archive',exc)
        receipt={'schema':'ndu.modal4.n7.science-receipt.v2','stage':args.stage,
            'passed':failure is None and not errors,'error':failure,'finalization_errors':errors,
            'archive':archive,'source_manifest_sha256':args.source_manifest,
            'executor_manifest_sha256':args.executor_manifest,'elapsed_seconds':time.monotonic()-began,
            'actual_normal_terminal_separately_required':True,'automatic_followup':False}
        save(control/'science.RECEIPT.json',receipt)
    print(json.dumps({'stage':args.stage,'passed':receipt['passed'],'archive':archive['archive_record'],
        'error':failure,'finalization_errors':errors},sort_keys=True))
    return 0 if receipt['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
