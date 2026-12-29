"""One independent read-only normal admission of saved Stage A, before targets.

No scientific model, target, codec, native, optimizer or constructor replay.
This is an extra storage/readback job, not a third scientific endpoint.
"""
import argparse,gc,json,os,resource,sys,time,traceback
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True;sys.path.insert(0,str(HERE))
from actor72_io import read,write,save,identity,manifest,error_row,write_all
from mm4_archive import preserve,inventory

def main():
    ap=argparse.ArgumentParser()
    for n in ('source-manifest','executor-manifest','published-commit','publication-sha256','input-binding-sha256'):
        ap.add_argument('--'+n,required=True)
    for n in ('source-root','output','publication','input-binding'):ap.add_argument('--'+n,type=Path,required=True)
    args=ap.parse_args();source=args.source_root;out=args.output
    if (source!=HERE.parent/'source' or out!=HERE.parent/'first_generation_readback_q1'
            or not out.is_absolute() or any(p.is_symlink() for p in (out,*out.parents))):
        raise ValueError('Exact separate read-only output; no alternate profile')
    out.mkdir(parents=False,exist_ok=False);started=time.monotonic();failure=None;errors=[];passed=False
    source_files=executor_files=env=None;live=None;archive=None;spec=None
    try:
        source_files=manifest(source,'SOURCE_MANIFEST.json',args.source_manifest)
        executor_files=manifest(HERE,'EXECUTOR_MANIFEST.json',args.executor_manifest)
        sys.path[:0]=[str(source/p) for p in ('runner','research','core','vendor')]
        from mm4_contract import RESOURCES
        spec=RESOURCES['independent_A_readback']
        resource.setrlimit(resource.RLIMIT_AS,(RESOURCES['address_space_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_CPU,(spec['cpu_seconds_soft'],spec['cpu_seconds_hard']))
        resource.setrlimit(resource.RLIMIT_FSIZE,(spec['archive_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[0]})
        save(out/'LIMITS.json',{'AS':list(resource.getrlimit(resource.RLIMIT_AS)),
            'CPU':list(resource.getrlimit(resource.RLIMIT_CPU)),'affinity':sorted(os.sched_getaffinity(0)),
            'read_only_seconds':spec['work_seconds'],'new_scientific_calls':0})
        pubraw=read(args.publication,131072)
        if identity(pubraw)['sha256']!=args.publication_sha256:raise ValueError('Actual read-only authorization pin')
        write(out/'PUBLICATION.original.json',pubraw);publication=json.loads(pubraw)
        if (publication['schema']!='ndu.modal4.stage-a-readback-publication.v2'
                or publication['commit']!=args.published_commit
                or publication['source_manifest_sha256']!=args.source_manifest
                or publication['executor_manifest_sha256']!=args.executor_manifest
                or publication['authorize_once']!='first_generation_readback_q1'
                or publication['source_full_readback_passed'] is not True
                or publication['fragmentation_qualification_actual_verified'] is not True
                or publication['automatic_retry'] is not False):
            raise ValueError('Root authorized only complete original A readback')
        inputraw=read(args.input_binding,1<<20)
        if identity(inputraw)['sha256']!=args.input_binding_sha256:raise ValueError('Actual original input pins')
        write(out/'INPUT_BINDING.original.json',inputraw);binding=json.loads(inputraw)
        if binding['schema']!='ndu.modal4.stage-a-readonly-input.v2':raise ValueError('No target binding in this job')
        from mm4_environment import before,after,imported_source_files
        env=before(source,out)
        from mm4_resume import admit_stage_a,restore
        proof=admit_stage_a(binding,source_sha=args.source_manifest,executor_sha=args.executor_manifest,
            source_files=source_files,output=out,publication=publication)
        live,restoration=restore(proof,source_sha=args.source_manifest,output=out)
        save(out/'INDEPENDENT_RECOVERY_RETURN_BEFORE_TIME_ASSERT.json',restoration)
        r=restoration['restoration']
        if (r['passed'] is not True or r['constructors_called']!=0 or r['new_model_forward_seal_sampling_calls']!=0
                or r['complete_saved_word_comparison']['passed'] is not True or r['registry_types']!=27):
            raise ValueError('Every saved word, field, class and alias actually restored and compared')
        integrity=restoration['integrity_validation']
        if (integrity['existing_seal_hash_integrity_recomputed'] is not True
                or integrity['new_owner_constructions_or_identity_replacements']!=0
                or integrity['scientific_model_forward_calls']!=0):
            raise ValueError('Existing seal/hash checks are not new owner construction or scientific replay')
        result={'schema':'ndu.modal4.independent-generation-readback.v2','passed':True,
            'source_manifest_sha256':args.source_manifest,'executor_manifest_sha256':args.executor_manifest,
            'published_commit':args.published_commit,'stage_A_job_id':proof['job_id'],
            'stage_A_result_sha256':proof['stage_A_result']['sha256'],
            'generation_identity':proof['generation_identity'],
            'handoff_manifest_sha256':proof['handoff_entry']['capture']['manifest_sha256'],
            'typed_192_payload_readback_passed':True,'complete_live_saved_words_restored_and_compared':True,
            'original_observation_identities':proof['observation_identities'],
            'complete_A_authority':proof,'restoration':restoration,
            'new_target_reads':0,'new_model_codec_native_calls':0,
            'new_owner_constructions_or_identity_replacements':0,
            'existing_seal_hash_integrity_checks_recomputed':True,
            'zero_forward_seal_sampling_report_scope':'GraphView.restore_live only; post-restore integrity recomputes existing seal/hash',
            'operator_target_transfer_not_executed':True,'automatic_followup':False}
        save(out/'RESULT_RETURN_BEFORE_TIME_ASSERT.json',result)
        elapsed=time.monotonic()-started
        save(out/'ACTUAL_TIME.json',{'wall_seconds':elapsed,'limit':spec['work_seconds'],
            'separate_readonly_IO_not_added_to_3887_mathematical_calls':True})
        if elapsed>=spec['work_seconds']:raise TimeoutError('Fixed independent readback budget')
        save(out/'RESULT.json',result);passed=True
    except BaseException as e:
        failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
        try:save(out/'FAILURE.json',failure)
        except BaseException as caught:error_row(errors,'failure_retention',caught)
        try:write_all(2,(failure['traceback']+'\n').encode())
        except BaseException as caught:error_row(errors,'stderr',caught)
    finally:
        live=None;gc.collect()
        if env is not None:
            try:after(env,out)
            except BaseException as e:error_row(errors,'environment_after',e)
        for label,p,mf,wanted,before in (('source',source,'SOURCE_MANIFEST.json',args.source_manifest,source_files),
                                      ('executor',HERE,'EXECUTOR_MANIFEST.json',args.executor_manifest,executor_files)):
            try:
                observed=manifest(p,mf,wanted)
                save(out/(label.upper()+'_AFTER.json'),{'source_manifest_sha256':args.source_manifest,
                    'manifest_sha256':wanted,'files':observed,'unchanged':observed==before})
                if observed!=before:raise ValueError('Unchanged original source')
            except BaseException as e:error_row(errors,label+'_after',e)
        try:
            if source_files is not None:
                save(out/'IMPORTED_SOURCES.json',imported_source_files(source,source_files))
        except BaseException as e:error_row(errors,'imported_sources',e)
        try:save(out/'PROCESS.json',{'status':'PASSED' if passed and failure is None and not errors else 'FAILED',
            'error':failure,'finalization_errors':list(errors),'new_scientific_calls':0,
            'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'wall_before_archive':time.monotonic()-started})
        except BaseException as e:error_row(errors,'process',e)
        try:
            # The raw cap covers every completed pre-archive file, including
            # source-after and PROCESS. FILE_MANIFEST is archive bookkeeping.
            inventory(out,64<<20 if spec is None else spec['raw_output_bytes'])
        except BaseException as e:error_row(errors,'complete_raw_output_cap',e)
        try:archive=preserve(out,Path(str(out)+'.original.zip'),128<<20)
        except BaseException as e:error_row(errors,'archive',e);archive={'preservation_passed':False,'within_fixed_cap':False}
        passed=bool(passed and failure is None and not errors and archive['preservation_passed']
                    and archive['within_fixed_cap'] and archive.get('full_member_sha_and_eof_crc_checked'))
        receipt={'schema':'ndu.modal4.independent-readback-receipt.v2','passed':passed,'error':failure,
            'finalization_errors':errors,'archive':archive,'wall_seconds':time.monotonic()-started,
            'normal_complete_durable_exit0_separately_required':True,'automatic_retry':False,'new_scientific_calls':0}
        try:save(Path(str(out)+'.RECEIPT.json'),receipt)
        except BaseException as e:error_row(errors,'receipt',e);passed=False
        write_all(1,(json.dumps({'passed':passed,'archive':archive.get('archive_record'),'new_scientific_calls':0},sort_keys=True)+'\n').encode())
    return 0 if passed and not errors else 1

if __name__=='__main__':sys.exit(main())
