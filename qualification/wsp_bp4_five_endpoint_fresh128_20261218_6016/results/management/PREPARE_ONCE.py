"""One bounded input/source qualification; no scientific driver or entropy."""
from pathlib import Path
import base64,bz2,gzip,hashlib,io,json,lzma,os,resource,signal,subprocess,sys,tarfile,time,zipfile
ROOT=Path('/tmp/wsp601614-bp4-pair-fresh128-20261218-v1')
PYTHON='/tmp/wsp2a7-matched161-environment-v1/venv/bin/python'
EXPECTED='b0d005d365ebef700715adcc0ec7d0d17d7fce4aa3fa8d2ea7cbdc28109335b0'
def sha(b):return hashlib.sha256(b).hexdigest()
def put(name,obj):
    b=(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
    with (ROOT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {'path':name,'bytes':len(b),'sha256':sha(b)}
def main():
    start=time.monotonic();raw=Path(sys.argv[1]).read_bytes()
    if sha(raw)!=EXPECTED:raise ValueError('exact preparation bundle SHA')
    b=json.loads(raw)
    if b['execution_root']!=str(ROOT) or set(b['files'])!=set(b['pins']):raise ValueError('frozen preparation roles')
    ROOT.mkdir(mode=0o700,exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(90,90));resource.setrlimit(resource.RLIMIT_AS,(1610612736,1610612736))
    resource.setrlimit(resource.RLIMIT_FSIZE,(67108864,67108864))
    def expired(*_):raise TimeoutError('whole preparation wall120s')
    signal.signal(signal.SIGALRM,expired);signal.alarm(120)
    steps=[];child=None;error=None
    try:
        put('PREPARATION_CLAIM.json',{'bundle_sha256':EXPECTED,'pid':os.getpid(),'single_preparation':True,'Actor':0,'entropy':0})
        for name,text in b['files'].items():
            p=Path(name);data=text.encode();pin=b['pins'][name]
            if p.is_absolute() or '..' in p.parts or len(data)!=pin['bytes'] or sha(data)!=pin['sha256']:raise ValueError('source envelope')
            f=ROOT/p;f.parent.mkdir(parents=True,exist_ok=True)
            with f.open('xb') as out:out.write(data)
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
        for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[key]='1'
        tasks=[('prepare_inputs.py',['--previous-root','/tmp/wsp2a7-fit53-matched161-heldout128-v1','--history-root','/tmp/wsp601614-exposure-ledger-3952-20261218-v1','--audit-root','/tmp/wsp601614-original-actor-audit-pair-20261218-v1','--output-root',str(ROOT)]),('prepare_metadata.py',[]),('qualify_synthetic.py',[]),('qualify_parent_death.py',[])]
        for name,args in tasks:
            begin=time.monotonic()
            with (ROOT/(name+'.stdout')).open('xb') as out,(ROOT/(name+'.stderr')).open('xb') as err:
                child=subprocess.Popen([PYTHON,'-B',str(ROOT/'source'/name),*args],cwd=ROOT,env=env,stdout=out,stderr=err,start_new_session=True)
                code=child.wait(timeout=min(35,120-(time.monotonic()-start)))
            steps.append({'name':name,'exit_code':code,'wall_seconds':time.monotonic()-begin})
            if code:raise RuntimeError('preparation step failed '+name)
        paths=[p for folder in ('inputs','provenance','source','support','transport') for p in sorted((ROOT/folder).rglob('*')) if p.is_file() and '__pycache__' not in p.parts]
        stream=io.BytesIO()
        with tarfile.open(fileobj=stream,mode='w') as tar:
            for p in paths:
                raw=p.read_bytes();info=tarfile.TarInfo(str(p.relative_to(ROOT)));info.size=len(raw);info.mode=0o600;info.mtime=0;tar.addfile(info,io.BytesIO(raw))
        raw=stream.getvalue();measures={}
        for name,packed in [('gzip9',gzip.compress(raw,compresslevel=9,mtime=0)),('bz2_9',bz2.compress(raw,compresslevel=9)),('lzma6',lzma.compress(raw,preset=6))]:
            measures[name]={'bytes':len(packed),'sha256':sha(packed),'base85_bytes':len(base64.b85encode(packed))}
        put('PAYLOAD_SIZE_ESTIMATE.json',{'schema':'complete-five-arm-input-lossless-payload-measurement-v1','complete_file_count':len(paths),'complete_file_bytes':sum(p.stat().st_size for p in paths),'tar_bytes':len(raw),'tar_sha256':sha(raw),'measured_lossless_candidates':measures,'historical_Colab_source_cap':262144,'all_measured_source_encodings_exceed_historical_cap':all(x['base85_bytes']>262144 for x in measures.values()),'scope':'Complete25 scientific files plus provenance and original/new sources. These measured codecs do not prove an information-theoretic lower bound. Declaration and runtime wrapper overhead is additional. No discarded inputs or reduced precision.','Actor':0,'worlds':0,'entropy':0})
        begin=time.monotonic()
        with (ROOT/'freeze_protocol.stdout').open('xb') as out,(ROOT/'freeze_protocol.stderr').open('xb') as err:
            child=subprocess.Popen([PYTHON,'-B',str(ROOT/'source/freeze_protocol.py')],cwd=ROOT,env=env,stdout=out,stderr=err,start_new_session=True)
            code=child.wait(timeout=min(15,120-(time.monotonic()-start)))
        steps.append({'name':'freeze_protocol.py','exit_code':code,'wall_seconds':time.monotonic()-begin})
        if code:raise RuntimeError('freeze failed')
    except BaseException as exc:
        error=type(exc).__name__+': '+str(exc)
        if child is not None and child.poll() is None:
            os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=5)
    finally:signal.alarm(0)
    protocol=ROOT/'PROTOCOL_FROZEN.json'
    result={'status':'FROZEN_NOT_LAUNCHED' if error is None else 'PREPARATION_FAILED','steps':steps,'error':error,'bundle_sha256':EXPECTED,'protocol_sha256':sha(protocol.read_bytes()) if protocol.exists() else None,'wall_seconds':time.monotonic()-start,'Actor':0,'worlds':0,'entropy':0,'solver':0,'training':0,'automatic_retry':False}
    put('PREPARATION_RESULT.json',result)
    review=[]
    for p in sorted(ROOT.rglob('*')):
        if not p.is_file() or '__pycache__' in p.parts:continue
        rel=str(p.relative_to(ROOT))
        if rel.startswith('inputs/') and not rel.startswith(('inputs/original_sources/','inputs/vendor/')):continue
        raw=p.read_bytes();review.append({'path':rel,'bytes':len(raw),'sha256':sha(raw)})
    put('FROZEN_REVIEW_MANIFEST.json',{'schema':'five-endpoint-frozen-review-v1','files':review,'scientific_inputs_omitted_but_complete_manifests_included':True,'Actor':0,'entropy':0})
    archive=Path(str(ROOT)+'.review.private.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for item in review:z.write(ROOT/item['path'],item['path'])
        z.write(ROOT/'FROZEN_REVIEW_MANIFEST.json','FROZEN_REVIEW_MANIFEST.json')
    print(json.dumps({**result,'review_archive':str(archive),'review_bytes':archive.stat().st_size,'review_sha256':sha(archive.read_bytes())}),flush=True)
    return 0 if error is None else 1
if __name__=='__main__':sys.exit(main())
