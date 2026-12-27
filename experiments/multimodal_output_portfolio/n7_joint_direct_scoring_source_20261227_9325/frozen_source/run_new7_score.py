"""One separately published bounded S normal; never releases T or retries."""
from pathlib import Path
import argparse,json,os,resource,shutil,signal,sys,time,traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from new7_s_common import *
from new7_s_admission import (validate_publication,admit_generation_and_readback,
    admit_original_T,prepare_native)
from n7_runtime_io import preserve
from n7_artifacts import require_success_archive
from mm4_environment import before,after,imported_source_files


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--stage',choices=('S',),required=True)
    for n in ('source-sha','publication-sha','input-sha','published-commit'):
        ap.add_argument('--'+n,required=True)
    for n in ('output','publication','input'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();sha=a.source_sha;out=a.output
    if (Path(__file__).resolve()!=SOURCE/'run_new7_score.py'
            or out!=ROOT/SPEC['output'] or any(x.is_symlink() for x in (out,*out.parents))
            or sys.executable!='/usr/bin/python3.14' or tuple(sys.version_info[:3])!=(3,14,4)
            or any(os.environ.get(k)!='1' for k in
                ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'))):
        raise ValueError('Exact newS source/output/Python and single-thread environment')
    os.umask(0o077);out.mkdir(mode=0o700,exist_ok=False)
    control=out/'control';science=out/'science';control.mkdir();science.mkdir()
    began=time.monotonic();cpu=time.process_time()
    failure=None;errors=[];env=None;state=None;study=None;entered=False;readback=None
    try:
        state=source_state(sha)
        copy_members(SOURCE,control/'source',state['own'],'SOURCE_MANIFEST.json')
        reg,raw_registration=registration();rid=digest(reg)
        write(control/'REGISTRATION.original.json',raw_registration)
        pubraw=read(a.publication,1<<20);inputraw=read(a.input,1<<20)
        if identity(pubraw)['sha256']!=a.publication_sha or identity(inputraw)['sha256']!=a.input_sha:
            raise ValueError('Exact immutable scoring publication and input')
        write(control/'PUBLICATION.original.json',pubraw)
        write(control/'INPUT_BINDING.original.json',inputraw)
        pub=parse(pubraw);inp=parse(inputraw)
        qualification,review=validate_publication(pub,inp,sha=sha,commit=a.published_commit,reg=reg)
        save(control/'SOURCE_QUALIFICATION_RETURN.json',qualification)
        write(control/'SOURCE_REVIEW.original',review)
        free=shutil.disk_usage(out).free
        if free<SPEC['minimum_free_bytes']:
            raise ValueError('Fixed newS disk reserve before private data admission')
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_AS,(SPEC['address_space_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_CPU,SPEC['cpu_seconds'])
        resource.setrlimit(resource.RLIMIT_FSIZE,(SPEC['science_archive_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        save(control/'LIMITS.json',{'free_bytes_before':free,'spec':SPEC,
            'actual':{'RLIMIT_AS':list(resource.getrlimit(resource.RLIMIT_AS)),
                'RLIMIT_CPU':list(resource.getrlimit(resource.RLIMIT_CPU)),
                'RLIMIT_FSIZE':list(resource.getrlimit(resource.RLIMIT_FSIZE))},
            'affinity':sorted(os.sched_getaffinity(0)),
            'upper_bounds_not_runtime_or_hardware_price_claims':True})
        env=before(gr.DEPENDENCY/'vendor_b2',control)
        def timeout(signum,frame):
            raise TimeoutError('Fixed complete newS work deadline')
        signal.signal(signal.SIGALRM,timeout)
        signal.setitimer(signal.ITIMER_REAL,SPEC['work_seconds'])
        def guard():
            if time.monotonic()-began>=SPEC['work_seconds']:
                raise TimeoutError('Fixed complete newS wall bound')
        admitted=admit_generation_and_readback(inp,reg,state,guard=guard)
        save(control/'COMPLETE_NEW_AND_ORIGINAL_G_R_ADMISSION.json',admitted['proof'])
        save(control/'COHORT_DERIVATION_BEFORE_TARGET.json',admitted['proof']['cohort_conversion'])
        guard()
        release,release_proof,full_T_proof=admit_original_T(inp['target_release'],admitted)
        save(control/'ORIGINAL_TARGET_INSTALL_ADMISSION.json',release_proof)
        save(control/'ORIGINAL_TARGET_INSTALL_COMPLETE_PROOF.json',full_T_proof)
        native_binding,native_proof=prepare_native(control)
        guard()
        from new7_s_run import run
        entered=True
        study=run(admitted,reg,release,release_proof,output=science/'scored',
            sha=sha,native_binding=native_binding,guard=guard)
        guard()
        from new7_s_readback import verify
        readback=verify(study,root=science/'scored',sha=sha,reg=reg,guard=guard)
        save(control/'SAVED_SCORING_READBACK_RETURN.json',readback)
        save(science/'RESULT.json',{'schema':'ndu.new7.S.actual-stage-result.v1','passed':True,
            'stage':'S','source_manifest_sha256':sha,'generation_source_manifest_sha256':GR_SHA,
            'registration_identity':rid,'study':study,'saved_scoring_readback':readback,
            'new_generation_training_encoder_DP_FD_VJP_calls':0,
            'automatic_adoption_or_followup':False})
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        try:save(science/'FAILED.json',failure)
        except BaseException as err:errors.append({'stage':'failure_retention','error':repr(err)})
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        if env is not None:
            try:after(env,control)
            except BaseException as exc:errors.append({'stage':'environment_after','error':repr(exc)})
        try:
            current=source_state(sha)
            save(control/'SOURCE_STATE_AFTER.json',{'source_manifest_sha256':sha,
                'state':current,'unchanged':current==state})
            if current!=state:raise ValueError('Whole own/G-R/original dependency source changed')
        except BaseException as exc:errors.append({'stage':'source_after','error':repr(exc)})
        if state is not None:
            try:
                dep=state['generation_and_original_dependencies']
                imports={'scoring':imported_source_files(SOURCE,state['own']),
                    'generation':imported_source_files(GR_SOURCE,dep['own']),
                    'original':imported_source_files(gr.DEPENDENCY,dep['dependency'])}
                save(control/'IMPORTED_SOURCES.json',imports)
            except BaseException as exc:errors.append({'stage':'imported_sources','error':repr(exc)})
        try:
            save(science/'PROCESS.json',{'passed':failure is None and not errors,
                'error':failure,'finalization_errors':list(errors),'stage':'S',
                'stage_body_entered':entered,'elapsed_seconds':time.monotonic()-began,
                'CPU_seconds':time.process_time()-cpu,
                'resource_usage':list(resource.getrusage(resource.RUSAGE_SELF)),
                'native_children_resource_usage':list(resource.getrusage(resource.RUSAGE_CHILDREN)),
                'automatic_retry':False,'saved_readback_passed':readback is not None})
        except BaseException as exc:errors.append({'stage':'process_retention','error':repr(exc)})
        ar=preserve(science,out/'science.original.zip',SPEC['science_archive_bytes'])
        try:require_success_archive(ar)
        except BaseException as exc:errors.append({'stage':'science_archive','error':repr(exc)})
        try:save(control/'SCIENCE_ARCHIVE_RETURN.json',ar)
        except BaseException as exc:errors.append({'stage':'science_archive_receipt','error':repr(exc)})
        outer=preserve(control,out/'control.original.zip',SPEC['control_archive_bytes'])
        try:require_success_archive(outer)
        except BaseException as exc:errors.append({'stage':'control_archive','error':repr(exc)})
        receipt={'schema':'ndu.new7.S.actual-artifact-receipt.v1','stage':'S',
            'source_manifest_sha256':sha,'generation_source_manifest_sha256':GR_SHA,
            'passed':failure is None and not errors,'error':failure,'finalization_errors':errors,
            'science_archive':ar,'control_archive':outer,'normal_terminal_still_required':True,
            'automatic_followup_or_adoption':False,'elapsed_seconds':time.monotonic()-began}
        save(out/'ARTIFACT_RECEIPT.json',receipt)
    print(json.dumps({'passed':receipt['passed'],'stage':'S',
        'science_archive':ar.get('archive_record'),'control_archive':outer.get('archive_record'),
        'error':failure,'finalization_errors':errors},sort_keys=True,separators=(',',':')),flush=True)
    return 0 if receipt['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
