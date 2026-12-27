"""Independent bounded original Runtime V3 typed/native readonly audit."""
import argparse,hashlib,json,os,resource,sys,time,traceback,zipfile
from pathlib import Path
SOURCE=Path(__file__).resolve().parent
sys.path[:0]=[str(SOURCE),str(SOURCE/'vendor')]
import rva_common as c
from rva_admission import admit
from rva_graphs import read_all
from rva_native import audit as audit_native
from rva_chain import audit as audit_chain

def main():
    p=argparse.ArgumentParser();p.add_argument('--source-manifest',required=True);p.add_argument('--input-sha256',required=True);a=p.parse_args()
    root=SOURCE.parent;out=root/'first_readback_v2';out.mkdir(exist_ok=False);c.OUT=out
    resource.setrlimit(resource.RLIMIT_CPU,(190,200));resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30));resource.setrlimit(resource.RLIMIT_FSIZE,(64<<20,64<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(256,256))
    result=None;error=None;st=time.monotonic();before=resource.getrusage(resource.RUSAGE_SELF)
    try:
        b,mf,dispatch,science,docs,accepted,registry,module_pins,prior_journal=admit(root,SOURCE,a)
        journal_pin=dispatch['artifacts']['records/RETURNS.frames']
        calls,snaps,events,native=read_all(science,docs['FINAL_CALL_INDEX.json'],docs['TYPED_READBACK.json'],registry,module_pins,journal_pin,dispatch['artifacts']['records/GROUP_CLOSE.json'],docs['RESULT.json'])
        profile=docs['PROFILE.original.json']
        outcome=audit_chain(calls,snaps,events,docs['NUMERICAL_RESULT.json'],accepted,lambda steps:audit_native(native,docs['BUILD_BINDING.json'],steps),{'owner_identity':profile['expected']['owner_identity'],'input_bindings':profile['input_bindings']})
        after=c.stream_identity(science/'records/RETURNS.frames',journal_pin);c.check('original journal immutable through audit',prior_journal==after)
        for name,pin in mf['files'].items():c.read(SOURCE/name,pin,1<<20)
        c.check('no forbidden modules imported',not any(x=='torch' or x=='transformers' or x.startswith(('natural400_','native_c0_','native_weighted_','qvi_batch','ndu_weighted_')) for x in sys.modules))
        result={'schema':'ndu.runtime-v3.independent-typed-native-readonly.v2','passed':True,'original_runtime_normal_status':'SUCCEEDED_UNCHANGED','original_runtime_normal_job':b['original_normal_job'],'inherited_root_archive_array_audit':b['local_inputs']['inputs/ROOT_SUCCESS_V3_ARCHIVE_AND_ARRAY_READBACK.json'],'original_journal':journal_pin,'original_source_manifest':profile['scientific_source_manifest'],'original_dispatch_manifest':b['local_inputs']['inputs/DISPATCH_RESULT.json'],'actual_calls':610,'typed_captures':1111,'events':322,'frames':1433,'ACK_groups':64,'array_native_result':outcome,'source_and_original_inputs_unchanged':True,'new_scientific_native_codec_target_encoder_LP_calls':0,'source_candidate_imports':0,'checks':len(c.CHECKS),'scope':'Complete original typed graphs, original wire/primal/reverse pairing, exact saved-word two-atom local consistency and48actor aggregation. Full physical adjoint not reexecuted; no hard-codec/global IEEE proof or performance claim.'}
        c.jsonout('READBACK_RESULT.json',result)
    except BaseException as e:
        error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()};c.jsonout('FAILURE.json',error)
    finally:
        c.jsonout('ALL_CHECKS.json',{'checks':c.CHECKS,'passed':error is None,'first_error':error})
        usage=resource.getrusage(resource.RUSAGE_SELF)
        process={'schema':'ndu.independent.readonly.process.v1','passed':result is not None and error is None,'error':error,'wall_seconds':time.monotonic()-st,'user_seconds':usage.ru_utime-before.ru_utime,'system_seconds':usage.ru_stime-before.ru_stime,'max_rss_KiB':usage.ru_maxrss,'audit_normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'new_scientific_calls':0}
        c.jsonout('PROCESS.json',process)
        rows={'files':{p.relative_to(out).as_posix():c.identity(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file()}}
        c.put(out/'FILE_MANIFEST.json',c.canonical(rows));archive=root/'first_readback_v2.original.zip'
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p in sorted(out.rglob('*')):
                if p.is_file():z.write(p,p.relative_to(out).as_posix())
        h=hashlib.sha256();size=0
        with archive.open('rb') as stream:
            while chunk:=stream.read(1<<20):size+=len(chunk);h.update(chunk)
        with zipfile.ZipFile(archive) as z:
            for i in z.infolist():
                raw=z.read(i)
                if i.filename=='FILE_MANIFEST.json':
                    if raw!=c.canonical(rows):raise ValueError('Audit manifest original zip')
                elif rows['files'][i.filename]!=c.identity(raw):raise ValueError('Audit compact full original zip')
        receipt={'schema':'ndu.independent.readonly.receipt.v1','passed':error is None,'archive':{'path':str(archive),'bytes':size,'sha256':h.hexdigest(),'members':len(rows['files'])+1},'whole_archive_and_all_members_verified':True,'original_archives_repeated':False,'original_journal_copied':False,'normal_terminal_separately_required':True}
        c.put(root/'RECEIPT.json',c.canonical(receipt));print(json.dumps({'passed':error is None,'checks':len(c.CHECKS),'receipt':receipt['archive']},sort_keys=True),flush=True)
    return 0 if error is None else 1
if __name__=='__main__':raise SystemExit(main())
