"""Root-only metadata preparation. It never calls H or any saved worker."""
from pathlib import Path
import argparse,json,os,resource,signal,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'vendor/r1/source'));sys.path.insert(0,str(HERE))
import h2_saved_contract as C
import h2_saved_io as io
import recovery_contract as R
from recovery_admission import expected_binding,binding as admit_binding
from recovery_requests import normal_request
from h2_saved_completion import normal_request as old_request
from recovery_source import inventory as source_inventory


def pin_file(path,cap=C.FILE_CAP):
    return dict(io.stream_pin(path,cap),path=str(Path(path).absolute()))


def completion(service,ident,owned,expected):
    d=Path(service)/ident
    row={k:pin_file(d/name,1<<20) for k,name in {
        'normal_request':'NORMAL_REQUEST.original.json','normal_start':'NORMAL_START.original.json',
        'normal_status':'NORMAL_STATUS.original.json'}.items()}
    req=io.read_json(row['normal_request']['path'],1<<20,row['normal_request'])
    io.require(io.exact(req,expected),'actual request original, never substitute a generated request')
    pages=sorted(d.glob('LOGS_*.original.json'))
    io.require(0<len(pages)<=256 and [x.name for x in pages]==[
        'LOGS_%04d.original.json'%i for i in range(len(pages))],'whole contiguous original normal page names')
    row['normal_pages']=[pin_file(x,4<<20) for x in pages]
    row['receipt']=pin_file(Path(owned)/(ident+'.RECEIPT.json'))
    start=io.tool_object(io.read(row['normal_start']['path'],1<<20,row['normal_start']))
    status=io.tool_object(io.read(row['normal_status']['path'],1<<20,row['normal_status']))
    receipt=io.read_json(row['receipt']['path'],C.FILE_CAP,row['receipt'])
    io.require(status['job_id']==start['job']['id'] and status['state']=='succeeded'
        and type(status['exit_code']) is int and status['exit_code']==0 and receipt['passed'] is True,
        'only actual complete success; the full original normal/ZIP join still remains')
    return row


def prepare(a):
    root=Path(a.root).resolve(strict=True);io.require(str(root)==R.SOURCE_ROOT,'fixed installed R2 source')
    before=source_inventory(root,a.source_sha)
    raw=io.read(R.PLAN_PATH,C.PLAN_CAP,R.PLAN_PIN)
    io.require(raw==io.read(root/'provenance/PLAN.original.json',C.PLAN_CAP,R.PLAN_PIN),'exact saved complete PLAN')
    p=io.decode(raw,C.PLAN_CAP);tasks=p['tasks']
    io.require(tuple(t['id'] for t in tasks)==R.ALL_IDS,'all160 original fixed task identities')
    out=Path(a.output)
    expected_output=Path(R.ROOT)/('metadata_requests_once_v2' if a.mode=='requests' else 'metadata_completions_once_v2')
    io.require(out==expected_output,'one fresh fixed metadata output namespace')
    out=io.exclusive_dir(out);used=0
    def save(name,value,cap=C.OUTPUT_CAP):
        nonlocal used
        b=io.encoded(value);used+=len(b);io.require(used<=C.OUTPUT_CAP,'complete finite metadata output cap')
        return io.write(out/name,b,cap)
    save('REQUEST.json',vars(a));save('SOURCE_BEFORE.json',before)
    if a.mode=='requests':
        io.require(a.binding is None and a.binding_sha is None and a.old_service_root is None
            and a.new_service_root is None,'request preparation does not consume invented actuals')
        bp=save('ROOT_BINDING.json',expected_binding(a.source_sha),1<<20)
        request_pins={}
        for t in tasks:
            if t['id'] in R.REUSED_IDS:continue
            value=normal_request(a.source_sha,bp['path'],bp['sha256'],t['kind'],task=t['id'])
            request_pins[t['id']]=save(t['id']+'.NORMAL_REQUEST.json',value,1<<20)
        result={'schema':'ndu.H2.recovery-root-request-plan.v2','root_binding':bp,'requests':request_pins,
            'order':list(R.FRESH_IDS),'do_not_start_original_tasks':list(R.REUSED_IDS)+[R.INTERRUPTED_ID],
            'old_cas30_do_not_start_means_original_key_only':True,'new_cas30_request_is_explicit_independent_read':True,
            'plan_not_rerun':True,'max_parallel':1,'automatic_retry':False,'resources':R.RESOURCE,
            'each_launch_requires_root_live_admission':True,'science_replay':False,
            'worker_normal_wall_upper_seconds':sum(R.RESOURCE[t['kind']]['work_wall']+
                R.RESOURCE[t['kind']]['close_wall']+60 for t in tasks if t['id'] in R.FRESH_IDS),
            'service_file_names':{'request':'NORMAL_REQUEST.original.json','start':'NORMAL_START.original.json',
                'status':'NORMAL_STATUS.original.json','logs':'LOGS_0000.original.json, LOGS_0001.original.json, ...'}}
    else:
        io.require(all(type(v) is str for v in (a.binding,a.binding_sha,a.old_service_root,a.new_service_root)),
            'root supplies actual old/new original custody directories')
        admit_binding(a.binding,a.binding_sha,a.source_sha)
        oldout=Path(C.NEW_ROOT)/'first_saved_readback_v1r1'
        preq=old_request(R.OLD_SOURCE_ROOT,R.OLD_SOURCE_SHA,R.OLD_BINDING_PATH,R.OLD_BINDING_SHA,'plan',oldout/'plan')
        pc=completion(a.old_service_root,'plan',oldout,preq);table={}
        for t in tasks:
            ident=t['id']
            if ident in R.REUSED_IDS:
                req=old_request(R.OLD_SOURCE_ROOT,R.OLD_SOURCE_SHA,R.OLD_BINDING_PATH,R.OLD_BINDING_SHA,t['kind'],
                    oldout/ident,plan_path=R.PLAN_PATH,plan_sha=R.PLAN_PIN['sha256'],task=ident)
                original=completion(a.old_service_root,ident,oldout,req)
            else:
                req=normal_request(a.source_sha,a.binding,a.binding_sha,t['kind'],task=ident)
                original=completion(a.new_service_root,ident,R.OUTPUT_ROOT,req)
            table[ident]={'lineage':R.lineage(ident),'completion':original}
        comp={'schema':R.NEW_SCHEMA['completions'],'source_manifest_sha256':a.source_sha,
            'plan':pc,'tasks':table,'interrupted_original_job':R.INTERRUPTED_JOB}
        cp=save('COMPLETIONS.json',comp,C.PLAN_CAP)
        req=normal_request(a.source_sha,a.binding,a.binding_sha,'join',
            completions_path=cp['path'],completions_sha=cp['sha256'])
        rp=save('JOIN.NORMAL_REQUEST.json',req,1<<20)
        result={'schema':'ndu.H2.recovery-root-completions.v2','completions':cp,'join_request':rp,
            'original_completed_tasks':30,'new_saved_proof_tasks':130,'original_cas30_outcome':'unknown',
            'all_original_160_normals_succeeded':False,'full_join_executed':False}
    after=source_inventory(root,a.source_sha);io.require(io.exact(before,after),'source unchanged in metadata preparation')
    save('SOURCE_AFTER.json',after);save('RESULT.json',result)
    return result


def main():
    resource.setrlimit(resource.RLIMIT_CPU,(120,150));resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_FSIZE,(C.OUTPUT_CAP,C.OUTPUT_CAP))
    cpus=sorted(os.sched_getaffinity(0));io.require(bool(cpus),'one allowed metadata CPU');os.sched_setaffinity(0,{cpus[0]})
    def expired(*unused):os._exit(124)
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(180)
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=('requests','completions'),required=True)
    for name in ('root','source-sha','output'):p.add_argument('--'+name,required=True)
    for name in ('binding','binding-sha','old-service-root','new-service-root'):p.add_argument('--'+name)
    a=p.parse_args();value=prepare(a)
    print(json.dumps({'metadata_only':True,'output':a.output,'schema':value['schema']},sort_keys=True),flush=True)
    os._exit(0)


if __name__=='__main__':main()
