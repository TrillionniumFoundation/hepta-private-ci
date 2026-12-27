"""Read saved LP words and losslessly wrap the completed independent audit ZIP.
No model, solver, codec, scoring, native call, or target-source file is opened.
The original science and prior failed audit remain unchanged.
"""
import gzip, hashlib, json, os, resource, struct, sys, time, traceback, zipfile
from fractions import Fraction
from pathlib import Path

ROOT=Path('/home/qian-qi/work/ndu-text-block-readonly-29c21622-20261227-v2')
OWN=ROOT/'diagnostic_transport_v1'
OUT=OWN/'first_readonly'
AUDIT=ROOT/'first_readback_v2'
SCI=Path('/home/qian-qi/work/ndu-text-block-development-n2-29c21622-20261226-v2/first_t_block_q1/science')
SOURCE=ROOT/'source'
SOURCE_SHA='faeff63cc7949a8d144b6c6382e2eab54272559c624ff520597ae4fd04d3caef'
ZIP_PIN={'bytes':10068504,'sha256':'8d4f6d0c9b773c3eb58df3b2ed81ce890fef668415baef6d1aea27ec10efd170'}
FRAME_PIN={'bytes':84296986,'sha256':'b1d3fcd9b7b3a021b714adc9d497901a1e4233745361d870dfee35c033829a17'}
RESULT_SHA='0b123196e0ab7413137430b009057672c222f7006d5c317f8c4f9a2a1071a980'
RECEIPT_SHA='a707d01627e4d805187bd718e1375ab2bce9692b34faa94476dacfc7f0b65139'
START=time.monotonic()
def gate():
    if time.monotonic()-START>75:raise TimeoutError('Read-only diagnostic and lossless transport boundary75s')
def identity(path,cap=128<<20):
    h=hashlib.sha256();n=0
    with path.open('rb') as f:
        while True:
            b=f.read(1<<20)
            if not b:break
            n+=len(b)
            if n>cap:raise ValueError('Bounded existing file')
            h.update(b);gate()
    return {'bytes':n,'sha256':h.hexdigest()}
def write(path,raw):
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if identity(path)!= {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}:raise ValueError('Complete readback differs')
def save(name,value):write(OUT/name,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode())
def source_identity():
    raw=(SOURCE/'SOURCE_MANIFEST.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SOURCE_SHA:raise ValueError('Frozen independent reader source')
    mf=json.loads(raw)['files'];actual={p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob('*') if p.is_file()}
    if actual!=set(mf)|{'SOURCE_MANIFEST.json'}:raise ValueError('Independent source membership')
    for n,pin in mf.items():
        if identity(SOURCE/n,2<<20)!=pin:raise ValueError('Independent source bytes')
    return mf
def word(value):
    f=float(value);q=Fraction.from_float(f)
    return {'float_hex':f.hex(),'ieee754_le_hex':struct.pack('<d',f).hex(),'numerator':str(q.numerator),'denominator':str(q.denominator)}
def main():
    os.umask(0o077);OUT.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(80,85));resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30));resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
    sys.dont_write_bytecode=True;error=None;report=None;passed=False
    try:
        before=source_identity();save('SOURCE_BEFORE.json',before)
        rr=(AUDIT/'READBACK_RESULT.json').read_bytes();rc=(ROOT/'first_readback_v2.RECEIPT.json').read_bytes()
        if hashlib.sha256(rr).hexdigest()!=RESULT_SHA or hashlib.sha256(rc).hexdigest()!=RECEIPT_SHA:raise ValueError('Exact completed independent result/receipt')
        result=json.loads(rr);receipt=json.loads(rc)
        if not (result['passed'] and receipt['passed'] and result['checks']==10166 and result['original_status']=='FAILED' and result['independent_audit_new_job']=='1a2b6285272-d253-3ac95'):raise ValueError('Actual independent result gate')
        write(OUT/'READBACK_RESULT.original.json',rr);write(OUT/'READBACK_RECEIPT.original.json',rc)
        if identity(SCI/'records/RETURNS.frames')!=FRAME_PIN:raise ValueError('Full original frame identity before readonly projection')
        sys.path[:0]=[str(SOURCE),str(SOURCE/'vendor')]
        import numpy as np
        import tba_typed as inert
        from n4_return_reader import read_capture
        cap=read_capture(SCI/'records','snapshot_001855_complete_T_study_return')
        if cap['manifest']['frame']['sha256']!='016793389f2b7a024685494346be28ac836036550d5f5abe957e6f6e4a4fa389' or cap['manifest']['frame']['manifest_sha256']!='4d1f843aa3c8d257a36f71e400a01e68827b6ab709b8a92894444811ec406b42':raise ValueError('Original complete result capture')
        visits=inert.count_capture_nodes(cap);value=inert.decode_capture(cap,actual_actor24_classes=False)
        rows={}
        for kind in ('shared_T','strong_direct_T'):
            p=value['new_T_proposals'][kind];raw=p['complete_solver_return'];x=raw.get('x')
            flags={'status_equals_zero':raw.get('status')==0,'success_is_true':raw.get('success') is True,'is_exact_ndarray':type(x) is np.ndarray,'dtype_is_F64LE':getattr(getattr(x,'dtype',None),'str',None)=='<f8','shape_is_6393':getattr(x,'shape',None)==(6393,)}
            if not all(flags.values()):raise ValueError('Previously verified LP primitive descriptor differs')
            flags['all_words_finite']=bool(np.isfinite(x).all())
            if not flags['all_words_finite']:raise ValueError('Finite saved LP array required for exact diagnostic')
            flags['all_6392_parameter_words_within_closed_minus4_plus4']=bool(np.max(np.abs(x[:6392]))<=4)
            flags['gamma_strictly_positive_and_at_most4']=bool(0<float(x[-1])<=4)
            violates=[]
            for j,z in enumerate(x[:6392]):
                q=Fraction.from_float(float(z))
                if q < -4 or q > 4:
                    excess=abs(q)-4
                    violates.append({'index':j,'slot':j//(94*17),'class_index':(j//17)%94,'component':j%17,'word':word(z),'exact_excess_over_abs4':{'numerator':str(excess.numerator),'denominator':str(excess.denominator)}})
            keys=[k for k,a in inert.ARRAY_CACHE.items() if a is x]
            if len(keys)!=1 or keys[0] not in cap['array_bytes']:raise ValueError('Original saved NPY content identity')
            npy=cap['array_bytes'][keys[0]];filename=kind+'_LP_X.original.npy';write(OUT/filename,npy)
            rows[kind]={'status':raw.get('status'),'success':raw.get('success'),'message':raw.get('message'),'nit':raw.get('nit'),'raw_gate_checks':flags,'raw_gate_passed':all(flags.values()),'failed_raw_gate_checks':[k for k,b in flags.items() if not b],'parameter_max_abs_word':word(np.max(np.abs(x[:6392]))),'parameter_min_word':word(np.min(x[:6392])),'parameter_max_word':word(np.max(x[:6392])),'gamma_word':word(x[-1]),'number_of_parameter_bound_violations':len(violates),'all_parameter_bound_violations':violates,'saved_supported':p['proposal_check']['supported'],'saved_fallback_to_zero':p['fallback_to_zero'],'saved_exact_margin_count':len(p['proposal_check']['exact_margin_values']),'original_x_content_key':keys[0],'original_x_NPY':{'file':filename,**identity(OUT/filename)},'original_x_raw_F64_sha256':hashlib.sha256(x.tobytes(order='C')).hexdigest(),'not_LP_reoptimization_or_feasibility_claim':True}
            if kind=='strong_direct_T' and (p['proposal_check']['supported'] or not p['fallback_to_zero'] or all(flags.values())):raise ValueError('Expected exact saved Direct rejection changed')
        projection={'schema':'ndu.T.saved-LP-eligibility-readonly.v1','source_capture':result['complete_result_capture'],'original_job':result['original_job'],'original_status':'FAILED','independent_full_readback_result_sha256':RESULT_SHA,'rows':rows,'descriptor_visits':visits,'old_scientific_source_changed':False,'new_scientific_or_LP_or_target_calls':0,'interpretation':'Closed parameter box eligibility is distinct from solver tolerance and from actual optimal achievable Direct quality. The original zero fallback is preserved.'}
        save('SAVED_LP_ELIGIBILITY_PROJECTION.json',projection)
        archive=ROOT/'first_readback_v2.original.zip'
        if identity(archive)!=ZIP_PIN:raise ValueError('Whole completed independent archive')
        member_pins={}
        with zipfile.ZipFile(archive) as z:
            names=z.namelist();mfraw=z.read('FILE_MANIFEST.json');mf=json.loads(mfraw)
            if len(names)!=69 or len(set(names))!=69 or mf['inventory_errors'] or set(names)!=set(mf['files'])|{'FILE_MANIFEST.json'}:raise ValueError('Original69 audit archive members')
            for n in names:
                h=hashlib.sha256();size=0
                with z.open(n) as f:
                    while True:
                        b=f.read(1<<20)
                        if not b:break
                        h.update(b);size+=len(b);gate()
                pin={'bytes':size,'sha256':h.hexdigest()}
                expected=mf['files'].get(n,{'bytes':len(mfraw),'sha256':hashlib.sha256(mfraw).hexdigest()})
                if pin!=expected:raise ValueError('Complete original audit member byte identity')
                member_pins[n]=pin
        wrapper=OUT/'first_readback_v2.original.zip.gz'
        with wrapper.open('xb') as target:
            with gzip.GzipFile(filename='',mode='wb',compresslevel=9,fileobj=target,mtime=0) as gz,archive.open('rb') as src:
                while True:
                    b=src.read(1<<20)
                    if not b:break
                    gz.write(b);gate()
            target.flush();os.fsync(target.fileno())
        h=hashlib.sha256();size=0
        with gzip.open(wrapper,'rb') as src:
            while True:
                b=src.read(1<<20)
                if not b:break
                h.update(b);size+=len(b);gate()
        if {'bytes':size,'sha256':h.hexdigest()}!=ZIP_PIN:raise ValueError('Lossless gzip original archive roundtrip')
        if identity(SCI/'records/RETURNS.frames')!=FRAME_PIN:raise ValueError('Original frame identity after readonly projection')
        after=source_identity();save('SOURCE_AFTER.json',after)
        if before!=after:raise ValueError('Frozen readonly reader changed')
        report={'schema':'ndu.T.audit-lossless-transport.v1','passed':True,'original_archive':{'path':str(archive),**ZIP_PIN},'wrapper':{'path':str(wrapper),**identity(wrapper)},'wrapper_format':'gzip; filename empty; mtime0; compression9','original_archive_remains_authority':True,'decompressed_whole_sha_matches':True,'all69_original_members_SHA_and_CRC':True,'member_identities':member_pins,'full_source_unchanged':True,'full_original_frame_unchanged':True,'new_scientific_or_LP_or_native_or_codec_or_target_calls':0}
        save('TRANSPORT_REPORT.json',report);passed=True
    except BaseException as e:
        error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
        save('FAILURE.json',error)
    usage=resource.getrusage(resource.RUSAGE_SELF)
    save('PROCESS.json',{'passed':passed,'error':error,'job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'wall_seconds':time.monotonic()-START,'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,'original_science_status':'FAILED','new_scientific_calls':0,'new_target_source_reads':0})
    members={p.name:identity(p) for p in OUT.iterdir() if p.is_file()};save('FILE_MANIFEST.json',{'files':members,'inventory_errors':[]})
    print(json.dumps({'passed':passed,'error':error,'wrapper':None if report is None else report['wrapper'],'LP_projection':identity(OUT/'SAVED_LP_ELIGIBILITY_PROJECTION.json') if (OUT/'SAVED_LP_ELIGIBILITY_PROJECTION.json').exists() else None},sort_keys=True),flush=True)
    return 0 if passed else 1
if __name__=='__main__':sys.exit(main())
