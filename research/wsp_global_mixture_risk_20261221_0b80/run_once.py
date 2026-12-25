"""One bounded saved-PMF audit; qualify arithmetic before reading actual atoms."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'output_once'
EVENT='wsp0b80-fixedc305-pooled-directed-risk-once-v1'
CAP,RESERVE=4<<20,131072
WRITTEN=0


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def save(name,value,compressed=False,terminal=False):
    global WRITTEN
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',', ':'),allow_nan=False)+'\n').encode()
    if len(raw)>CAP:raise ValueError('bounded complete result JSON')
    if compressed:
        import gzip
        body=gzip.compress(raw,compresslevel=6,mtime=0)
    else:body=raw
    if WRITTEN+len(body)>CAP-(0 if terminal else RESERVE):raise ValueError('aggregate output bound')
    with (OUT/name).open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
    WRITTEN+=len(body)
    return dict(stored=pin(body),raw=pin(raw),compressed=compressed)


def setup():
    for kind,value in ((resource.RLIMIT_CPU,(90,91)),(resource.RLIMIT_AS,(512<<20,512<<20)),
                       (resource.RLIMIT_FSIZE,(CAP,CAP)),(resource.RLIMIT_NOFILE,(64,64)),
                       (resource.RLIMIT_NPROC,(1,1)),(resource.RLIMIT_CORE,(0,0))):
        resource.setrlimit(kind,value)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.nice(0)<15:os.nice(15-os.nice(0))
    os.umask(0o077)
    def alarm(_signum,_frame):raise TimeoutError('120-second wall limit')
    signal.signal(signal.SIGALRM,alarm);signal.alarm(120)
    sys.dont_write_bytecode=True
    sys.set_int_max_str_digits(20000)


def main():
    started,cpu=time.monotonic(),time.process_time()
    setup()
    raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes()
    if len(sys.argv)!=2 or pin(raw)['sha256']!=sys.argv[1]:raise ValueError('protocol SHA argument')
    protocol=json.loads(raw)
    if protocol['event']!=EVENT:raise ValueError('fixed event')
    for name,expected in protocol['sources'].items():
        if pin((ROOT/name).read_bytes())!=expected:raise ValueError('source identity: '+name)
    sys.path.insert(0,str(ROOT))
    import gzip
    import saved_inputs as si
    from directed_mixture import envelopes,compare,Q128
    from qualify_mixture import qualification
    index_ref=protocol['input_index']
    index=si.unique(si.fixed_file(index_ref,{index_ref['path']}))
    output_names=('START.json','SYNTHETIC_QUALIFICATION.json','INPUT_BINDINGS.json.gz',
                  'POOLED_BOUNDS.json','COMPARISONS.json','END.json','STOPPED.json')
    readable={index_ref['path'],protocol['original_aggregate_status']['path'],str(ROOT/'PROTOCOL_FROZEN.json')}
    readable.update(str(ROOT/name) for name in protocol['sources'])
    readable.update(row[role]['path'] for row in index['batches'] for role in ('batch','payload','audit'))
    writable={str(OUT/name) for name in output_names}
    open_log=[]
    def audit(event,args):
        if event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.posix_spawn'):
            raise RuntimeError('no network or subprocess in saved audit')
        if event!='open':return
        path,mode,flags=args
        if not isinstance(path,(str,bytes,os.PathLike)):raise ValueError('no ambient descriptor open')
        path=os.fsdecode(path)
        write=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
        if path not in (writable if write else readable):raise ValueError('fixed open allowlist: '+path)
        if len(open_log)>=256:raise ValueError('bounded open log')
        open_log.append(dict(path=path,write=write))
    OUT.mkdir(mode=0o700)
    sys.addaudithook(audit)
    stage='qualified_sources';bounds=[];comparisons=[]
    try:
        save('START.json',dict(event=EVENT,protocol=pin(raw),input_index=pin(si.fixed_file(index_ref,readable)),
            sources=protocol['sources'],model_forwards=0,neural_gradient_steps=0,
            per_world_dynamics_evaluations=0,original_candidate_modified=False))
        old=si.unique(si.fixed_file(protocol['original_aggregate_status'],readable))
        if old.get('status')=='fulfilled':old=old['value']
        si.need(old.get('isError') is not True,'original non-error status receipt')
        old=old.get('structuredContent') or si.unique(old['content'][0]['text'].encode())
        si.need(old['job_id']==protocol['original_aggregate_status']['job_id'] and
                old['state']=='succeeded' and old['exit_code']==0 and old['output_durable'] and
                old['output_complete'] and old['terminal_publication_confirmed'] and
                not old['cancelled'] and not old['timed_out'],'original complete successful aggregate')
        stage='synthetic_qualification'
        qualified=qualification()
        qualification_pin=save('SYNTHETIC_QUALIFICATION.json',qualified)
        stage='read_original_saved_PMFS'
        cases=si.load_all(index)
        bindings=save('INPUT_BINDINGS.json.gz',dict(input_index=protocol['input_index'],
            original_aggregate=index['aggregate'],source_manifest=index['source_manifest'],
            cases=[{k:v for k,v in row.items() if k!='pmfs'} for row in cases],
            input_read_log=si.OPEN_LOG),compressed=True)
        stage='directed_global_mixtures'
        for selected in ('all','iid','ood'):
            rows=[r for r in cases if selected=='all' or r['split']==selected]
            axis=[r['case_id'] for r in rows]
            si.need(bool(rows),'nonempty fixed selected world axis')
            for law in ('learned','independent'):
                local={}
                for model in ('candidate','e6','r3','C'):
                    result=envelopes([r['pmfs'][law][model] for r in rows],axis,Q128)
                    local[model]=result
                    bounds.append(dict(selection=selected,law=law,model=model,**result))
                for baseline in ('e6','r3','C'):
                    comparisons.append(dict(selection=selected,law=law,baseline=baseline,
                        candidate_world_axis_sha256=local['candidate']['world_axis_sha256'],
                        **compare(local['candidate'],local[baseline])))
        si.need(len(bounds)==24 and len(comparisons)==18,'complete fixed comparisons')
        bound_pin=save('POOLED_BOUNDS.json',dict(records=bounds,scale=str(Q128),tail_mass='1/20',
            world_weights='uniform within fixed original selection',
            number_of_loss_envelopes=48,original_distributions_not_rounded_in_place=True))
        comparison_pin=save('COMPARISONS.json',dict(records=comparisons,kappa_grid=['0','1/4','1','4'],
            candidate_selected_from_results=False,production_NDU=False,
            original_per_world_quality_failures_not_repaired=True))
        stage='final_byte_and_cost_check'
        for name,expected in protocol['sources'].items():
            si.need(pin((ROOT/name).read_bytes())==expected,'unchanged source bytes')
        result=dict(event=EVENT,complete=True,worlds=305,raw_saved_batch_input_files=60,
            input_bindings=bindings,synthetic_qualification=qualification_pin,
            bounds=bound_pin,comparisons=comparison_pin,mean_risk_pairs=18,
            joint_global_nonregression_proved=sum(x['joint_nonregression_proved'] for x in comparisons),
            new_model_forwards=0,neural_gradient_steps=0,new_worlds=0,
            per_world_dynamics_PMF_evaluations=0,DP=0,LP=0,RNG=0,
            all_original_worlds_already_exposed=True,production_changes=0,
            python=sys.version,affinity=sorted(os.sched_getaffinity(0)),
            CPU_before_END=time.process_time()-cpu,wall_before_END=time.monotonic()-started,
            peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            open_log=open_log,output_bytes_before_END=WRITTEN,
            source_only_risk_prices_unregistered=True,original_H_complete_exit_zero_required=True)
        receipt=save('END.json',result,terminal=True)
        print(json.dumps(dict(event=EVENT,complete=True,result=receipt,output_bytes=WRITTEN,
            CPU_after_fsync=time.process_time()-cpu,wall_after_fsync=time.monotonic()-started)),flush=True)
        si.need(time.process_time()-cpu<90 and time.monotonic()-started<120,'postflush resource gate')
        return 0
    except BaseException as error:
        failed=dict(event=EVENT,complete=False,stage=stage,bounds_completed=len(bounds),
            comparisons_completed=len(comparisons),error_type=type(error).__name__,reason=str(error)[:1200],
            CPU=time.process_time()-cpu,wall=time.monotonic()-started,no_retry=True,
            original_candidate_modified=False,model_forwards=0,DP=0)
        save('STOPPED.json',failed,terminal=True);print(json.dumps(failed),flush=True)
        return 1
    finally:signal.alarm(0)


if __name__=='__main__':raise SystemExit(main())
