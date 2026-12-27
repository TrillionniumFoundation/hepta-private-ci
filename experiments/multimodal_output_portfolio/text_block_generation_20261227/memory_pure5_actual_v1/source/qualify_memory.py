"""M01--M05 only. Synthetic stored words, no models/LP/native/targets."""
import sys,os,time,resource,json,hashlib,traceback,io,struct,gc
from pathlib import Path
from dataclasses import dataclass,fields,is_dataclass
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'source'
sys.dont_write_bytecode=True
sys.path.insert(0,str(SOURCE))
resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
resource.setrlimit(resource.RLIMIT_CPU,(90,90))
resource.setrlimit(resource.RLIMIT_FSIZE,(64<<20,64<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[0]})
for n in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[n]='1'
from actor72_io import save,write,read,record,identity,manifest,preserve

BLOCKED=('natural400','initial_walsh','learned_mass','text_block','memory_codec',
         'neural_media_codecs','qvi_batch','ndu_weighted','native_','scipy')
IMPORT_ATTEMPTS=[]
class BlockModels:
    def find_spec(self,fullname,path=None,target=None):
        if fullname.startswith(BLOCKED):
            IMPORT_ATTEMPTS.append(fullname)
            raise ImportError('Pure memory qualification forbids '+fullname)
sys.meta_path.insert(0,BlockModels())
np=typed=artifacts=None

def npy(a):
    b=io.BytesIO();np.save(b,a,allow_pickle=False);return b.getvalue()
def descriptor(raw,a):
    return {'content':'npy:'+hashlib.sha256(raw).hexdigest(),'bytes':len(raw),
            'dtype':a.dtype.str,'shape':list(a.shape)}
def plain(x):
    if x is None or type(x) in (str,bool,int):return x
    if type(x) is float:return {'F64_le_hex':struct.pack('<d',x).hex()}
    if type(x) is bytes:return {'bytes_hex':x.hex(),**identity(x)}
    if type(x) is np.ndarray:return {'npy_original':plain(npy(x)),'writeable':bool(x.flags.writeable)}
    if type(x) in (tuple,list):return {type(x).__name__:[plain(v) for v in x]}
    if type(x) is dict:return {'dict_items':[[plain(k),plain(v)] for k,v in x.items()]}
    if is_dataclass(x):return {'class':type(x).__module__+'.'+type(x).__qualname__,
                            'fields':[[f.name,plain(getattr(x,f.name))] for f in fields(x)]}
    raise TypeError('No opaque fixture return '+type(x).__name__)

class Recorder:
    def __init__(self,out):
        self.f=(out/'OBSERVATIONS.jsonl').open('xb');self.seq=0;self.requested=self.returned=self.raised=0
    def row(self,kind,value):
        self.seq+=1
        raw=(json.dumps({'sequence':self.seq,'kind':kind,'value':plain(value)},sort_keys=True,allow_nan=False)+'\n').encode()
        self.f.write(raw)
    def call(self,label,fn,inputs=None):
        self.requested+=1;self.row('request',{'label':label,'inputs':inputs})
        try:v=fn()
        except BaseException as e:
            self.raised+=1;self.row('raised',{'label':label,'type':type(e).__name__,
                'message':str(e),'notes':getattr(e,'__notes__',[])})
            raise
        self.returned+=1;self.row('returned',{'label':label,'return':v});return v
    def flush(self):self.f.flush();os.fsync(self.f.fileno())
    def close(self):self.flush();self.f.close()

def reject(rec,label,fn,inputs=None,kinds=(ValueError,TypeError)):
    try:rec.call(label,fn,inputs)
    except kinds as e:return {'type':type(e).__name__,'message':str(e),'notes':getattr(e,'__notes__',[])}
    raise AssertionError('Required rejection absent: '+label)

def m01(rec,out):
    cache=typed.ImmutableNPYCache();results=[]
    try:
        for order in ('C','F'):
            a=np.array([[0.,-0.,1.],[2.,3.,4.]],dtype='<f8',order=order)
            raw=npy(a);row=descriptor(raw,a)
            x=rec.call('M01 first '+order,lambda:cache.array(raw,row),{'raw':raw,'row':row})
            y=rec.call('M01 repeated '+order,lambda:cache.array(raw,row),{'raw':raw,'row':row})
            rec.call('M01 exact '+order,lambda:typed.assert_original_words(x,a),{'saved':x,'actual':a})
            err=reject(rec,'M01 immutable '+order,lambda:x.setflags(write=True))
            assert x is y and x.tobytes()==a.tobytes() and not x.flags.writeable
            assert struct.pack('<d',float(x[0,1])).hex()=='0000000000000080'
            assert bool(x.flags.f_contiguous)==(order=='F')
            results.append({'order':order,'same_object':x is y,'write_rejection':err,'raw':identity(raw)})
        cap={'value':{'object_id':0,'dict_items':[
            ['first',{'object_id':1,'array':row}],['other',{'object_id':2,'array':row}],
            ['alias',{'object_ref':1}]]},'array_bytes':{row['content']:raw},'byte_values':{}}
        decoded=rec.call('M01 distinct descriptors and object_ref',
            lambda:typed.decode_capture(cap,array_cache=cache),cap)
        assert decoded['first'] is decoded['other'] is decoded['alias']
    finally:closed=rec.call('M01 close',cache.close)
    assert closed['held_entries']==0 and closed['cache_hits']==4 and closed['unique_contents']==2
    return {'passed':True,'variants':results,'closed':closed}

def m02(rec,out):
    a=np.array([1.,-0.],dtype='<f8');raw=npy(a);row=descriptor(raw,a);cache=typed.ImmutableNPYCache()
    bad=[('hash',raw,dict(row,content='npy:'+'0'*64)),
         ('dtype',raw,dict(row,dtype='<i8')),('shape',raw,dict(row,shape=[1,2])),
         ('length',raw,dict(row,bytes=len(raw)+1)),
         ('trailing',raw+b'!',dict(row,bytes=len(raw)+1,content='npy:'+hashlib.sha256(raw+b'!').hexdigest()))]
    errors=[]
    try:
        for label,data,desc in bad:
            errors.append(reject(rec,'M02 '+label,lambda d=data,r=desc:cache.array(d,r),{'raw':data,'row':desc}))
            assert not cache.entries
        errors.append(reject(rec,'M02 mutable backing',lambda:cache.array(bytearray(raw),row),{'raw':raw,'row':row}))
    finally:closed=rec.call('M02 close',cache.close)
    assert closed['unique_contents']==0
    return {'passed':True,'rejections':errors,'closed':closed}

def m03(rec,out):
    a=np.array([5.,-0.],dtype='<f8');raw=npy(a);row=descriptor(raw,a);cache=typed.ImmutableNPYCache()
    value=rec.call('M03 first',lambda:cache.array(raw,row),{'raw':raw,'row':row})
    closed=rec.call('M03 close',cache.close)
    error=reject(rec,'M03 after close',lambda:cache.array(raw,row),{'raw':raw,'row':row})
    error2=reject(rec,'M03 no live owner restore',lambda:typed.decode_capture({},actual_actor24_classes=True,array_cache=cache),
                  {'capture':{},'actual_actor24_classes':True,'cache':cache.report()})
    assert closed['closed'] and closed['held_entries']==closed['held_NPY_bytes']==0
    assert value.tobytes()==a.tobytes() and not value.flags.writeable and not IMPORT_ATTEMPTS
    return {'passed':True,'closed':closed,'existing_view_stays_valid_and_immutable':True,
            'new_use_rejected':error,'live_model_restore_rejected_before_import':error2}

@dataclass(frozen=True)
class Fixture:
    items:object
    word:float

def m04(rec,out):
    a=np.array([[1.,-0.],[3.,4.]],dtype='<f8',order='F')
    actual=Fixture({(1,2):[a,a],():b'pure'},-0.)
    saved={typed.INERT:Fixture.__module__+'.'+Fixture.__qualname__,
           'items':{(1,2):[a,a],():b'pure'},'word':-0.}
    good=rec.call('M04 complete',lambda:typed.assert_original_words(saved,actual),{'saved':saved,'actual':actual})
    variants=[('signed zero',dict(saved,word=0.)),
              ('field order',{'word':-0.,typed.INERT:saved[typed.INERT],'items':saved['items']}),
              ('tuple list',dict(saved,items={(1,2):(a,a),():b'pure'})),
              ('mapping order',dict(saved,items={():b'pure',(1,2):[a,a]})),
              ('payload',dict(saved,items={(1,2):[a,a],():b'Pure'}))]
    errors=[reject(rec,'M04 '+name,lambda v=value:typed.assert_original_words(v,actual),
                   {'saved':value,'actual':actual}) for name,value in variants]
    altered=a.copy();altered[1,1]=5.
    bad=dict(saved,items={(1,2):[altered,a],():b'pure'})
    errors.append(reject(rec,'M04 array word',lambda:typed.assert_original_words(bad,actual),{'saved':bad,'actual':actual}))
    assert good['passed'] and good['memoized_pair_hits']>=1
    return {'passed':True,'complete':good,'rejections':errors,'synthetic_model_class':False}

def m05(rec,out):
    # Explicit in-memory fault injection at the consumer boundary. These are
    # one-capture fixture counters, never claimed scientific/3063-frame counts.
    a=np.array([1.],dtype='<f8');raw=npy(a);row=descriptor(raw,a)
    cap={'manifest':{'frame':{'manifest_sha256':'0'*64,'sha256':'1'*64},
        'frame_sequence':1,'capture_sequence':1,'computation_returned':None},
        'value':{'object_id':0,'array':row},'array_bytes':{row['content']:raw},'byte_values':{}}
    class Iterator:
        def __init__(self):self.used=False;self.closed=False
        def __iter__(self):return self
        def __next__(self):
            if self.used:raise StopIteration
            self.used=True;return 'result',cap
        def close(self):self.closed=True;raise OSError('expected injected close failure')
    iterator=Iterator();caches=[]
    def cache_factory():
        cache=typed.ImmutableNPYCache();caches.append(cache);return cache
    class Store:
        names={'result'};root=out/'no_journal_read'
    class Meter:
        def record(self):return {'fixture_only':True}
    close={'status':'ACKNOWLEDGED_COMPLETE','error':None,'storage_failed':False,
      'captures_recorded':1,'captures_durable':1,'events_recorded':0,'events_durable':0,
      'frontier':{'completed_frames':1,'durable_frames':1},'pending_capture_names':[],
      'pending_content_records':0,'pending_array_cache_entries':0,
      'failed_frames_recorded':0,'failed_frames_durable':0}
    overrides={'CAPTURES':1,'EVENTS':0,'FRAMES':1,'assert_actual':lambda x:{'fixture_only':True},
      'read_captures':lambda *args:iterator,'ImmutableNPYCache':cache_factory}
    previous={k:getattr(artifacts,k) for k in overrides}
    try:
        for k,v in overrides.items():setattr(artifacts,k,v)
        error=reject(rec,'M05 original comparison failure',lambda:artifacts.readback(
            Store(),Meter(),np.array([2.],dtype='<f8'),'result',close,out),
            {'in_memory_fixture_counts_only':[1,0,1],'saved_capture':cap,
             'actual_result':np.array([2.],dtype='<f8'),'close':close})
    finally:
        for k,v in previous.items():setattr(artifacts,k,v)
    states=[c.report() for c in caches]
    rec.row('M05 cleanup observation',{'cache_states':states,'iterator_closed':iterator.closed})
    assert error['type']=='ValueError' and error['message']=='Original array raw words differ'
    assert any('Additional reader close failure' in n for n in error['notes'])
    assert iterator.closed and len(states)==1 and states[0]['closed'] and states[0]['held_entries']==0
    assert not (out/'COMPLETE_RETURN_READBACK.json').exists()
    return {'passed':True,'first_failure':error,'iterator_closed':iterator.closed,'cache_states':states,
            'fixture_overrides_restored':True,'producer_success_claimed':False,
            'scientific_count_or_whole_journal_qualification_claimed':False}

def main():
    global np,typed,artifacts
    started=time.monotonic();out=ROOT/'first_qualification_v1';out.mkdir(exist_ok=False)
    failure=None;result=None;rec=None;rows=[];source_files=None;errors=[]
    try:
        expected=json.loads((ROOT/'INPUT_BINDING.json').read_text())
        assert expected['pure_execution_authorized'] is True and expected['scientific_execution_authorized'] is False
        write(out/'INPUT_BINDING.original.json',read(ROOT/'INPUT_BINDING.json',65536))
        write(out/'SOURCE_PACKET.original.json',read(ROOT/'SOURCE_PACKET.original.json',1<<20))
        source_files=manifest(SOURCE,'SOURCE_MANIFEST.json',expected['source_manifest_sha256'])
        env=json.loads((SOURCE/'ENVIRONMENT_LOCK.json').read_text())
        before={'python':record(Path(env['python']['path']),16<<20),
          'dependency_files':{k:record(Path(v['path']),16<<20) for k,v in env['dependency_files'].items()},
          'job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),
          'affinity':sorted(os.sched_getaffinity(0)),
          'limits':{k:list(resource.getrlimit(getattr(resource,k))) for k in ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_FSIZE')}}
        save(out/'ENVIRONMENT_BEFORE.json',before)
        assert before['python']=={k:env['python'][k] for k in ('bytes','sha256')}
        assert all(before['dependency_files'][k]=={n:v[n] for n in ('bytes','sha256')} for k,v in env['dependency_files'].items())
        import numpy as np
        import a72g_typed as typed
        import tb2_artifacts as artifacts
        save(out/'NUMPY_IMPORT_RETURN.json',{'version':np.__version__,'origin':np.__file__})
        assert np.__version__==env['numpy_version'] and np.__file__==env['numpy_origin']
        assert type(before['job_id']) is str and before['job_id'] and len(before['affinity'])==1
        rec=Recorder(out)
        for name,function in (('M01',m01),('M02',m02),('M03',m03),('M04',m04),('M05',m05)):
            if time.monotonic()-started>=100:raise TimeoutError('Pure qualification work bound100s')
            case=out/name;case.mkdir()
            returned=function(rec,case)
            # Whole actual case return is saved and the observation prefix is
            # durably flushed before interpreting its success flag.
            save(case/'CASE_RETURN.json',returned);rec.flush()
            rows.append({'case':name,'complete_return':returned})
            assert returned['passed'] is True
        assert not IMPORT_ATTEMPTS and not any(n.startswith(BLOCKED) for n in sys.modules)
        assert (rec.requested,rec.returned,rec.raised)==(29,12,17)
        after={k:record(Path(v['path']),16<<20) for k,v in env['dependency_files'].items()}
        save(out/'ENVIRONMENT_AFTER.json',after)
        assert after==before['dependency_files']
        result={'schema':'ndu.T.pure-memory-qualification.v1','passed':True,'cases':rows,
          'actual_case_count':5,'observations':{'requested':rec.requested,'returned':rec.returned,'raised':rec.raised},
          'forbidden_import_attempts':IMPORT_ATTEMPTS,'new_model_LP_native_codec_target_calls':0,
          'new_scientific_job':False,'test_source_sha256':expected['source_manifest_sha256'],
          'model_producer_success_not_claimed':True}
        save(out/'RESULT.json',result)
    except BaseException as e:
        failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
        save(out/'FAILURE.json',failure)
        sys.stderr.write(failure['traceback']);sys.stderr.flush()
    finally:
        if rec is not None:
            try:rec.close()
            except BaseException as e:errors.append({'stage':'observation_close','type':type(e).__name__,'message':str(e)})
        if source_files is not None:
            try:
                after=manifest(SOURCE,'SOURCE_MANIFEST.json',expected['source_manifest_sha256'])
                save(out/'SOURCE_AFTER.json',{'files':after,'unchanged':after==source_files})
                if after!=source_files:raise ValueError('Source changed')
            except BaseException as e:errors.append({'stage':'source_after','type':type(e).__name__,'message':str(e)})
        usage=resource.getrusage(resource.RUSAGE_SELF)
        save(out/'PROCESS.json',{'passed_before_archive':failure is None and result is not None and not errors,
          'error':failure,'finalization_errors':errors,'completed_cases':len(rows),
          'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,
          'wall_seconds':time.monotonic()-started,'new_model_LP_native_codec_target_calls':0})
        gc.collect();archive=preserve(out,ROOT/'first_qualification_v1.original.zip',32<<20)
        passed=failure is None and result is not None and not errors and archive['preservation_passed']
        receipt={'passed':passed,'archive':archive,'error':failure,'finalization_errors':errors,
                 'normal_complete_durable_exit0_required':True,'automatic_retry':False}
        save(ROOT/'RECEIPT.json',receipt)
        print(json.dumps({'passed':passed,'cases':len(rows),'archive':archive['archive_record'],
                          'new_model_LP_native_codec_target_calls':0},sort_keys=True),flush=True)
    return 0 if passed else 1

if __name__=='__main__':sys.exit(main())
