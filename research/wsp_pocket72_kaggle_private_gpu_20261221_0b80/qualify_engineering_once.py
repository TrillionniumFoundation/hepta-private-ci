"""Once-only Kaggle envelope qualification: synthetic receipts + one owned CPU pipe-overflow child."""
import copy
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent
EVENT='wsp0b80-kaggle-private-gpu-engineering-v1'


def need(value, code):
    if not value: raise ValueError(code)


def pin(raw): return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def jb(value): return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def source_read(path, expected=None):
    need(path.is_absolute() and path.parent.resolve()==path.parent,'SOURCE_PATH')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=262144,'SOURCE_EXTENT')
        chunks=[];size=0
        while True:
            block=os.read(fd,min(65536,262145-size))
            if not block:break
            chunks.append(block);size+=len(block);need(size<=262144,'SOURCE_CAP')
        after=os.fstat(fd);raw=b''.join(chunks)
        need(len(raw)==before.st_size and all(getattr(before,k)==getattr(after,k)for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'SOURCE_STABLE')
        if expected is not None:need(pin(raw)==expected,'SOURCE_PIN')
        return raw
    finally:os.close(fd)


def main(expected):
    start=time.monotonic();os.umask(0o077);sys.dont_write_bytecode=True
    resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(256<<20,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,)*2);resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});signal.alarm(8)
    raw=source_read(ROOT/'ENGINEERING_PROTOCOL_FROZEN.json')
    need(pin(raw)['sha256']==expected,'FROZEN_PROTOCOL_PIN');protocol=json.loads(raw)
    need(protocol['event']==EVENT and protocol['status']=='FROZEN_APPROVED_ONCE','ONE_APPROVED_ENGINEERING_EVENT')
    for name,wanted in protocol['sources'].items():source_read(ROOT/name,wanted)
    output=ROOT/'engineering_once';output.mkdir(mode=0o700,exist_ok=False)
    written=[]
    def save(name, body):
        need(len(body)<=1<<20 and '/'not in name and len(written)<4
             and sum(row['bytes']for row in written)+len(body)<=1<<20,'OUTPUT_CAP')
        written.append(dict(name=name,**pin(body)))
        with (output/name).open('xb')as f:f.write(body);f.flush();os.fsync(f.fileno())
        return pin(body)
    save('EVENT_LOCK.json',raw)
    owned={'pid':None,'popen_events':0};tiny_argv=None
    def hook(event,args):
        if event.startswith('socket.')or event in ('os.system','os.fork','os.posix_spawn','os.exec'):
            raise ValueError('NO_NETWORK_OR_ADHOC_PROCESS')
        if event=='import'and args[0].split('.')[0]in ('torch','numpy','transformers','huggingface_hub','kaggle'):
            raise ValueError('NO_MODEL_OR_PROVIDER_IMPORT')
        if event=='subprocess.Popen':
            need(owned['popen_events']==0 and args[0]==sys.executable and args[1]==tiny_argv,'ONE_FIXED_CPU_CHILD')
            owned['popen_events']+=1
        if event in ('os.killpg','os.kill'):
            need(event=='os.killpg' and owned['pid']is not None and args[0]==owned['pid']
                 and args[1]in (signal.SIGTERM,signal.SIGKILL),'ONLY_OWNED_CHILD_GROUP_SIGNAL')
    sys.addaudithook(hook)
    sys.path[:0]=[str(ROOT/'prepared_review_v1/framework'),str(ROOT/'prepared_review_v1/release'),str(ROOT)]
    c=importlib.import_module('kaggle_contract');gr=importlib.import_module('kaggle_resources')
    controller=importlib.import_module('kaggle_controller');result_module=importlib.import_module('kaggle_result')
    collection_module=importlib.import_module('kaggle_collection');fx=importlib.import_module('engineering_fixtures')
    records=[];child=None;monitor=None;streams=None;failure=None;actual=None
    usage_before=resource.getrusage(resource.RUSAGE_CHILDREN)
    def case(name, function, rejected=False):
        try:function()
        except ValueError as exc:
            need(rejected,'UNEXPECTED_CASE_REJECTION_'+name);records.append(dict(name=name,rejected=True,code=str(exc)))
        else:
            need(not rejected,'MISSING_REJECTION_'+name);records.append(dict(name=name,rejected=False))
    def resource_check(f):return c.resource_pass(f['resources'],f['supervision'],gr.GPU_PROFILE,f['binding'],gr.gpu_ram_policy)
    try:
        f=fx.fixture(c,gr.GPU_PROFILE)
        case('native_complete_seven_files',lambda:c.native_binding(f['native'],f['protocol'],f['protocol_pin']))
        for name,path,value in [('schema',('schema',),'wrong'),('event',('request_id',),'old-event'),
            ('dataset',('dataset_ref',),'owner/public'),('file_pin',('files',0,'sha256'),'0'*64),
            ('duplicate',('files',1),copy.deepcopy(f['native']['files'][0]))]:
            g=copy.deepcopy(f);fx.set_path(g['native'],path,value)
            case('native_reject_'+name,lambda:c.native_binding(g['native'],g['protocol'],g['protocol_pin']),True)
        case('resource_complete_synthetic_receipt',lambda:resource_check(f))
        mutations=[('return',('resources','scientific_source_returned'),False),
            ('systemexit',('resources','failure_class'),'SystemExit'),
            ('finalization',('resources','finalization_failure_class'),'ValueError'),
            ('VA',('resources','actual_rlimits','AS'),[1<<30,1<<30]),
            ('CPU_shape',('resources','actual_rlimits','CPU'),[240,241,241]),
            ('affinity',('resources','affinity'),[0,0]),('mask',('resources','child_cuda_visible_devices'),'0,1'),
            ('allocator',('resources','torch_peak_allocated_bytes'),(3<<30)+1),
            ('samples',('supervision','samples'),0),('startticks',('supervision','root_start_ticks'),None),
            ('alive',('supervision','cloud_process_group_alive'),True),
            ('wall',('supervision','child_wall_before_cleanup_seconds'),161.)]
        for name,path,value in mutations:
            g=copy.deepcopy(f);fx.set_path(g,path,value);case('resource_reject_'+name,lambda:resource_check(g),True)
        memory=dict(MemTotal=32<<30,MemAvailable=8<<30,SwapTotal=0)
        case('new_32GiB_exact_boundary',lambda:gr.gpu_ram_policy(memory,32<<30,'','',headroom=8<<30))
        case('reject_32GiB_plus_one',lambda:gr.gpu_ram_policy(memory,(32<<30)+1,'','',headroom=8<<30),True)
        case('reject_headroom_minus_one',lambda:gr.gpu_ram_policy(memory,32<<30,'','',headroom=(8<<30)-1),True)
        case('complete_six_call_bundle',lambda:result_module.science_bundle(fx.bundle(c,f['science'])))
        bad=copy.deepcopy(f['science']);bad['ledger']['full_model_returned']=5
        case('reject_incomplete_calls',lambda:result_module.science_bundle(fx.bundle(c,bad)),True)
        case('reject_manifest_pin',lambda:result_module.science_bundle(fx.bundle(c,f['science'],wrong_manifest=True)),True)
        negative=copy.deepcopy(f['science']);negative.update(science_completed=False,new_epoch_repeat_qualification_passed=False,failure={'class':'ToyMissingAPI'})
        case('negative_science_preserved',lambda:need(result_module.science_bundle(fx.bundle(c,negative))['science_completed']is False,'NEGATIVE_PRESERVED'))
        record,files=fx.collection(c,result_module,f,collection_module.WRAPPER_MANIFEST)
        case('full_original_manifest_collection',lambda:need(collection_module.qualify_saved(record,f['spec'],f['protocol'],files)['qualified'],'COLLECTION_PASS'))
        for name in ('account','intent','dataset','missing','bootstrap_failure','changed_byte','not_collected'):
            r=copy.deepcopy(record);b=copy.deepcopy(files)
            if name=='account':r['account']='other'
            elif name=='intent':r['intent']={}
            elif name=='dataset':r['private_input_receipt']['dataset_ref']='other/hepta-input-'+'a'*24
            elif name=='missing':b.pop(c.RESOURCE_NAME)
            elif name=='bootstrap_failure':b[c.BOOTSTRAP_FAILURE_NAME]=b'{}'
            elif name=='changed_byte':b[c.STREAMS[0]]=b'changed'
            else:r['state']='RUNNING'
            case('collection_reject_'+name,lambda:collection_module.qualify_saved(r,f['spec'],f['protocol'],b),True)
        need(len(records)==34,'EXACT_34_PURE_CASES')
        # This sole real child is a 65,537-byte pipe writer, not the science child.
        tiny="import os,resource,time\nresource.setrlimit(resource.RLIMIT_CPU,(1,1))\nresource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))\nv=memoryview(b'X'*65537)\nwhile v:v=v[os.write(1,v):]\ntime.sleep(5)\n"
        tiny_argv=[sys.executable,'-I','-B','-c',tiny]
        monitor=gr.gpu_monitor_initial();streams={name:dict(prefix=bytearray(),seen_bytes=0,read_calls=0,eof=False,truncated=False)for name in c.STREAMS}
        child_start=time.monotonic()
        child=subprocess.Popen(tiny_argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            start_new_session=True,close_fds=True,env={'PATH':'/usr/bin:/bin','LANG':'C','PYTHONDONTWRITEBYTECODE':'1'})
        owned['pid']=child.pid
        try:
            controller.supervise(child,monitor,streams,child_start)
            raise ValueError('MISSING_REAL_PIPE_CAP_REJECTION')
        except ValueError as exc:
            need(str(exc)=='SCIENTIFIC_STREAM_CAP','EXACT_REAL_PIPE_REJECTION')
        ending=controller.stop_owned(child,monitor)
        need(ending['cloud_execution_stopped']is True and ending['cloud_process_group_alive']is False
             and ending['child_exit_code']==-signal.SIGTERM and ending['signals_sent']==[int(signal.SIGTERM)]
             and streams[c.STREAMS[0]]['seen_bytes']==65537
             and bytes(streams[c.STREAMS[0]]['prefix'])==b'X'*65536
             and streams[c.STREAMS[0]]['truncated']is True,'OWNED_CHILD_EXACT_CLEANUP_AND_PREFIX')
        actual=dict(ending=ending,monitor=monitor,source_sha256=hashlib.sha256(tiny.encode()).hexdigest(),
            stdout=save('ACTUAL_TINY_STDOUT.bin',bytes(streams[c.STREAMS[0]]['prefix'])),
            stderr=save('ACTUAL_TINY_STDERR.bin',bytes(streams[c.STREAMS[1]]['prefix'])),
            wall_seconds=time.monotonic()-child_start)
        records.append(dict(name='one_owned_CPU_child_overflow_prefix_and_stop',rejected=True,code='SCIENTIFIC_STREAM_CAP'))
        need(len(records)==35 and owned['popen_events']==1 and 'torch'not in sys.modules,'COMPLETE_NO_GPU_QUALIFICATION')
    except BaseException as exc:failure=dict(type=type(exc).__name__,code=str(exc)[:1000])
    finally:
        if child is not None:
            if child.poll()is None:
                try:controller.stop_owned(child,monitor)
                except BaseException as exc:failure=failure or dict(type=type(exc).__name__,code='cleanup_unconfirmed')
            for stream in (child.stdout,child.stderr):stream.close()
    usage_after=resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu=sum(usage_after[:2])-sum(usage_before[:2])
    need(0<=child_cpu<=1 and time.process_time()<5 and time.monotonic()-start<8,'QUALIFICATION_BUDGET')
    result=dict(event=EVENT,complete=failure is None,protocol=pin(raw),source_files=protocol['sources'],
        checks=records,failure=failure,actual_tiny_child=actual,popen_events=owned['popen_events'],
        provider_auth_Torch_GPU_model_calls=0,actual_scientific_inputs_read=0,synthetic_receipts_not_live_evidence=True,
        parent_CPU_before_result=time.process_time(),child_CPU_seconds=child_cpu,
        parent_maxRSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        child_maxRSS_KiB=usage_after.ru_maxrss,wall_before_result=time.monotonic()-start,
        CPU_5_parent_plus_1_child_not_aggregate_hard_limit=True)
    identity=save('RESULT.json',jb(result))
    for directory in (output,ROOT):
        fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    print(json.dumps(dict(event=EVENT,complete=failure is None,checks=len(records),result=identity,
        CPU_after_fsync=time.process_time(),wall_after_fsync=time.monotonic()-start)),flush=True)
    need(time.process_time()<5 and time.monotonic()-start<8,'POSTFLUSH_BUDGET')
    return 0 if failure is None else 1


if __name__=='__main__':
    need(len(sys.argv)==2,'ONE_PROTOCOL_SHA');raise SystemExit(main(sys.argv[1]))
