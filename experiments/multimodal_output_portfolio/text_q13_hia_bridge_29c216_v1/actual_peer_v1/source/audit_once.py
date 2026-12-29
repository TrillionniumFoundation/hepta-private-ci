"""One local, bounded, read-only acceptance of the already completed Q13 run."""
from pathlib import Path
import json
import resource
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_io import Audit, Archive, ARCHIVE_SHA, RECEIPT_SHA, MF_SHA, pin, parse, stable, read_normal
from saved_relations import source_and_inputs, all_returns


def self_inventory():
    root=Path(__file__).resolve().parent
    mfraw=stable(root/'SOURCE_MANIFEST.json',1<<20)
    mf=parse(mfraw)
    if set(p.name for p in root.iterdir() if p.is_file()) != set(mf['files'])|{'SOURCE_MANIFEST.json'}:
        raise ValueError('auditor source namespace')
    for name, identity in mf['files'].items():
        stable(root/name,1<<20,identity)
    return {'manifest':pin(mfraw),'members':mf['files']}


def main(binding_path, output):
    resource.setrlimit(resource.RLIMIT_CPU,(45,50))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE,(20<<20,20<<20))
    a=Audit(output)
    z=None
    accepted=False
    error=None
    stats=None
    before=None
    try:
        a.stage='binding_and_reader_source'
        raw=stable(binding_path,1<<20)
        binding=parse(raw)
        a.save('BINDING.original.json',raw,raw=True)
        a.check('explicit_readonly_authorization',binding['schema']=='repo-audit.q13.actual-readonly-binding.v1' and binding['authorized_readonly'] is True and binding['new_scientific_calls_allowed'] is False)
        before=self_inventory()
        a.save('AUDITOR_SOURCE_BEFORE.json',before)
        a.check('auditor_manifest_bound',before['manifest']['sha256']==binding['auditor_source_manifest_sha256'])
        a.check('fixed_actual_archive_receipt',binding['archive']['bytes']==4244045 and binding['archive']['sha256']==ARCHIVE_SHA and binding['receipt']['bytes']==354874 and binding['receipt']['sha256']==RECEIPT_SHA)
        a.stage='normal_originals'
        originals,streams=read_normal(binding,a)
        a.stage='full_original_archive'
        z=Archive(binding['archive']['path'],binding['archive'],a)
        a.check('actual_archive2408',len(z.members)==2408 and z.total==21276552)
        receipt_raw=stable(binding['receipt']['path'],2<<20,binding['receipt'])
        a.save('RECEIPT.original.json',receipt_raw,raw=True)
        receipt=parse(receipt_raw)
        preservation=receipt['preservation']
        a.check('receipt_source_manifest',receipt['source_manifest']=={'bytes':20020,'sha256':MF_SHA})
        a.check('receipt_archive_identity',preservation['archive']=={'path':binding['output_root']+'.original.zip',**z.raw_pin} and preservation['member_count']==len(z.members) and preservation['all_member_sha_eof_crc_checked'] is True)
        expected_members=[{'path':n,**z.members[n]} for n in sorted(z.members)]
        a.check('receipt_all_member_identities',preservation['members']==expected_members)
        outer=z.json('OUTER_FILE_MANIFEST.json')
        a.check('outer_manifest_all_members',outer=={'members':[r for r in expected_members if r['path']!='OUTER_FILE_MANIFEST.json']})
        process=z.json('PROCESS.json')
        req=z.json('REQUEST.json');start=z.json('START.json')
        outroot=binding['output_root'];copy=outroot+'/frozen_package'
        expected_argv=['/usr/bin/python3.14','-I','-B',copy+'/source/qualification.py',copy,outroot+'/science']
        a.check('child_once_exact_source_args',req['argv']==start['argv']==expected_argv and start['started_once'] is True and type(start['pid']) is int and start['pid']>0 and req['cwd']==copy)
        a.check('child_original_resource_contract',req['AS_bytes_per_process']==512<<20 and req['archive_bytes']==req['complete_raw_bytes']==80<<20 and req['science_output_bytes']==64<<20 and req['child_cpu_soft_hard']==[60,75] and req['parent_cpu_soft_hard']==[20,30] and req['child_wall_seconds']==90 and req['wrapper_wall_seconds']==135 and req['stream_bytes_each']==1<<20 and req['one_child_only'] is True and req['retry'] is False and req['future_HIA_execution_is_not_part_of_this_request'] is True)
        a.check('child_source_manifest',req['source_manifest']==receipt['source_manifest'])
        for label in ['stdout','stderr']:
            b=z.read(label+'.original')
            a.check('child_complete_stream:'+label,pin(b)==process[label])
            a.save('child_'+label+'.original',b,raw=True)
        a.check('child_and_outer_original_success',process==receipt['normal'] and process['exit_code']==0 and process['timed_out'] is False and process['stream_exceeded'] is False and process['stderr']['bytes']==0 and process['wall_seconds']<=90 and receipt['total_wall_seconds']<=135)
        a.check('receipt_original_success',receipt['schema']=='ndu.text-q13-hia.once-receipt.v1' and receipt['passed'] is True and receipt['science_result'] is True and receipt['error'] is None and receipt['retry'] is False and all(receipt[k]==0 for k in ['HIA_calls','codec_calls','model_calls','native_calls','new_target_source_reads']))
        a.check('normal_original_success',originals['status']['state']=='succeeded' and originals['status']['exit_code']==0 and streams['stderr']==b'')
        a.check('normal_stdout_receipt_relation',parse(streams['stdout'])=={'passed':True,'normal':process,'archive':preservation['archive']})
        inventory,input_pins,core=source_and_inputs(z,a)
        sq=z.json('science/REQUEST.json')
        a.check('child_saved_request_scope',sq=={'schema':'ndu.text-q13-hia.qualification-request.v1','root':copy,'fixed_classes':752,'fixed_groups':8,'competitors':744,'top_level_calls':763,'rounding_returns':26320,'local_core_opcode_returns':130848,'workloads':[376,376],'model_codec_target_native_HIA_calls':0,'auto_retry':False,'scope':'new exact arithmetic on retained development words'})
        stats=all_returns(z,a,inventory,input_pins,core)
        a.stage='final_identities'
        z.close();z=None
        after=self_inventory()
        a.save('AUDITOR_SOURCE_AFTER.json',after)
        a.check('auditor_source_unchanged',before==after)
        for label in ['request','start','status','logs']:
            d=binding['normal'][label];stable(d['path'],2<<20,d)
        stable(binding['receipt']['path'],2<<20,binding['receipt'])
        accepted=True
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc(),'stage':a.stage,'last_check':a.last}
        a.save('FAILURE.json',error)
    finally:
        if z is not None:
            try:
                z.close()
            except BaseException as exc:
                accepted=False
                a.save('ARCHIVE_FINALIZATION_ERROR.json',{'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()})
        result={'schema':'repo-audit.q13.saved-actual-readback.v1','passed':accepted,'error':error,
            'check_count':a.count,'wall_seconds':time.monotonic()-a.started,'stats':stats,
            'candidate_imports':0,'quantizer_calls':0,'Core_or_new_reference_evaluations':0,
            'H_Git_model_codec_target_calls':0,'actual_HIA_admission_granted':False,
            'scope':'Original bytes, manifests, normal, saved exact-word/certificate/margin/workload relationships only; no experiment repeated.'}
        a.save('READBACK_RESULT.json',result)
        a.close()
    print(json.dumps({'passed':accepted,'checks':a.count,'wall_seconds':result['wall_seconds'],'new_scientific_calls':0},sort_keys=True))
    return 0 if accepted else 1


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('usage: audit_once.py PINNED_BINDING NEW_OWNED_OUTPUT')
    raise SystemExit(main(sys.argv[1],sys.argv[2]))
