"""One saved-array exact reduction; no optimizer, model or new data generation."""
from pathlib import Path
import os,sys
sys.path.insert(0,str(Path(__file__).resolve(strict=True).parent))
import base64,encodings.ascii,encodings.utf_8,hashlib,json,math,resource,signal,stat,struct,time,types,zlib
from fractions import Fraction
import reduction_common as common

ARTIFACTS=tuple('EVIDENCE_PART_%02d.bin'%i for i in range(28))+('EVIDENCE_INDEX.json','RESULT.json')

class BudgetExceeded(RuntimeError):pass

def main():
    common.need(len(sys.argv)==3,'manifest path and SHA')
    path=Path(sys.argv[1]);digest=sys.argv[2]
    manifest,manifest_raw=common.manifest(path,digest)
    root=Path(manifest['source_root']);output=Path(manifest['execution_root'])/'artifacts'
    common.need(Path(__file__).resolve(strict=True)==root/'reduction_entry.py','actual child source')
    common.check_sources(manifest)
    resources=common.current_resources()
    child_start=float(os.environ['HEPTA_AFTER_ONLY_CHILD_START'])
    common.need(math.isfinite(child_start) and 0<=time.monotonic()-child_start<60,'owner child clock')
    process=resources['process'];reserve=False;state={'phase':'admission','latest_observed_prefix':None}
    def budget(phase=None,value=None):
        cpu=time.process_time();wall=time.monotonic()-child_start
        if cpu>(44 if reserve else 40) or wall>(58 if reserve else 55):
            raise BudgetExceeded('fixed final reserve' if reserve else 'fixed cooperative budget')
    def interrupted(signum,frame):raise BudgetExceeded('signal '+str(signum))
    for signum in (signal.SIGTERM,signal.SIGINT,signal.SIGXCPU,signal.SIGALRM):
        signal.signal(signum,interrupted)
    # The parent also kills the original process group at 60 seconds from Popen.
    signal.alarm(max(1,min(60,math.ceil(60-(time.monotonic()-child_start)))))
    common.write_new(output/'host-process-resources.json',common.canonical(resources))
    loaded={}
    for filename in ('evidence_packets.py','saved_array_inputs.py','reduction_reference.py','independent_row_verify.py'):
        raw=common.read(root/filename,65536,manifest['sources'][filename]);name=filename[:-3]
        module=types.ModuleType(name);module.__file__=str(root/filename)
        exec(compile(raw,str(root/filename),'exec'),module.__dict__)
        loaded[name]=module
    packets=loaded['evidence_packets'];inputs=loaded['saved_array_inputs']
    reducer=loaded['reduction_reference'];verifier=loaded['independent_row_verify']
    read_paths={str(root/name) for name in manifest['sources']}
    read_paths.update(str(Path(manifest['input_root'])/item['name']) for item in manifest['inputs'])
    read_paths.update((str(path),manifest['interpreter']['path'],'/proc/'+str(os.getpid())+'/stat'))
    output_paths={str(output/name) for name in ARTIFACTS+('host-process-resources.json','host-input-attestation.json')}
    read_paths.update(output_paths);read_paths.add(str(output))
    def audit(event,args):
        if event=='open':
            target,mode,flags=args
            if isinstance(target,int):return
            target=os.path.abspath(os.fsdecode(target));writing=bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            if target not in (output_paths if writing else read_paths):raise PermissionError('undeclared file access')
        elif event=='import':raise PermissionError('late import denied')
        elif event in ('exec','compile','subprocess.Popen','os.system','os.fork','os.forkpty','os.posix_spawn') or event.startswith('socket.'):
            raise PermissionError('after-only effect denied')
        elif event in ('os.remove','os.rename','os.rmdir','os.mkdir','os.link','os.symlink','os.chmod','os.chown'):
            raise PermissionError('after-only mutation denied')
    sys.addaudithook(audit)
    sink=None;reduction=None;verification=None;contract=None;reduced_arrays=None;failure=None
    before_inputs=None;after_inputs=None;index_pin=None;index=None;success=False
    def emit(name,obj):budget();return sink.emit(name,obj)
    def progress(label,item):
        state['latest_observed_prefix']={'phase':label,**item}
        count=item.get('completed_input_rows',item.get('completed_original_rows'))
        if count is not None and (count%1024==0 or count==18251):
            emit(label+'_PREFIX_%05d.json'%count,item)
    def retain_array(label,raw,shape,dtype='<f8'):
        parts=[]
        for number,offset in enumerate(range(0,len(raw),262144)):
            budget();chunk=raw[offset:offset+262144]
            compressor=zlib.compressobj(1,zlib.DEFLATED,31)
            compressed=compressor.compress(chunk)+compressor.flush()
            common.need(inputs.bounded_gunzip(compressed,len(chunk))==chunk,'output gzip round trip')
            name=label+'_SLICE_%03d.json'%number
            record={'schema':'original-row-copy-gzip-v97','offset':offset,'raw':common.pin(chunk),
                    'gzip':common.pin(compressed),'gzip_base64':base64.b64encode(compressed).decode('ascii')}
            emitted=emit(name,record)
            parts.append({'logical_name':name,'offset':offset,'raw':common.pin(chunk),'gzip':common.pin(compressed),
                          'packet_record':emitted})
        return {'dtype':dtype,'shape':shape,**common.pin(raw),'original_word_copy_only':True,'parts':parts}
    try:
        budget();sink=packets.PacketSink(str(output),budget)
        emit('BOOT_INTENT.json',{'schema':'after-only-exact-row-v97','execution_id':manifest['execution_id'],
             'manifest':common.pin(manifest_raw),'process':process,'resources':resources,
             'new_solver_calls':0,'new_model_calls':0,'new_entropy_calls':0,
             'no_previous_scientific_job_replayed':True,'scientific_runtime_libraries_imported':False})
        before_inputs=common.check_inputs(manifest)
        state['phase']='original_arrays'
        problem,problem_raw,a,b,c=inputs.load_arrays(manifest['input_root'],manifest['inputs'],budget,emit)
        contract=inputs.verify_numeric_contract(problem,a,b,c,budget)
        emit('ORIGINAL_NUMERIC_CONTRACT.json',contract)
        state['phase']='directed_exact_reduction'
        reduction=reducer.reduce_comparisons(a,b,c,budget,lambda item:progress('REDUCTION',item))
        proofs=reduction['reduction_records']
        for first in range(0,len(proofs),64):
            emit('IMPLICATIONS_%05d.json'%first,{'first':first,'last':min(first+64,len(proofs)),
                 'records':proofs[first:first+64]})
        state['phase']='independent_original_word_replay'
        verification=verifier.verify_every_original_row(a,b,reduction,budget,lambda item:progress('REPLAY',item))
        emit('INDEPENDENT_ROW_REPLAY.json',verification)
        kept=reduction['kept_original_row_indices'];aa=[];bb=[]
        for row in kept:
            budget();aa.append(a[row*2488:(row+1)*2488]);bb.append(b[row*8:(row+1)*8])
        reduced_a,reduced_b=b''.join(aa),b''.join(bb)
        common.need(len(reduced_a)==len(kept)*2488 and len(reduced_b)==len(kept)*8,'all copied extents')
        # This replay checks every retained output row independently of grouping.
        for number,row in enumerate(kept):
            budget();common.need(reduced_a[number*2488:(number+1)*2488]==a[row*2488:(row+1)*2488]
                and reduced_b[number*8:(number+1)*8]==b[row*8:(row+1)*8],'each output row is its original bytes')
        state['phase']='original_word_retention'
        reduced_arrays={'A':retain_array('REDUCED_A',reduced_a,[len(kept),311]),
            'b':retain_array('REDUCED_b',reduced_b,[len(kept)]),
            'objective':retain_array('UNCHANGED_OBJECTIVE',c,[311]),
            'original_problem':retain_array('ORIGINAL_PROBLEM_JSON',problem_raw,[len(problem_raw)],'raw UTF-8 JSON bytes')}
        summary={k:v for k,v in reduction.items() if k!='reduction_records'}
        summary.update(independent_replay=verification,reduced_arrays=reduced_arrays,
            bounds_and_objective_unchanged=True,original_row_byte_copy_verified=len(kept),
            original_numeric_contract=contract,new_optimizer_run=False,
            floating_solver_tolerance_or_pivot_equivalence_claimed=False)
        emit('REDUCTION_SUMMARY.json',summary)
        after_inputs=common.check_inputs(manifest);common.need(before_inputs==after_inputs,'unchanged original inputs')
        common.check_sources(manifest);budget();success=True;state['phase']='packet_closeout'
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc)[:800]};success=False
    # No failure causes a second analysis attempt. The reserve only retains bytes.
    reserve=True
    if sink is not None:
        if failure is not None and not sink.poisoned:
            try:emit('FAILURE_PREFIX.json',{'failure':failure,'state':state,'process':process})
            except BaseException as exc:failure['retention_error']=type(exc).__name__
        try:
            budget();index=sink.finish_parts()
            index_pin=packets.write_control(str(output),'EVIDENCE_INDEX.json',index)
            # Success must still satisfy original cooperation after full readback.
            if success:
                reserve=False;budget();reserve=True
            common.need(index['all_part_prefix_bytes_read_back'] and not index['poisoned'],'whole packet retention')
        except BaseException as exc:
            success=False
            if failure is None:failure={'type':type(exc).__name__,'message':str(exc)[:800]}
    else:success=False
    reserve=True
    result={'schema':'after-only-exact-row-result-v97','execution_id':manifest['execution_id'],
        'completed':bool(success),'process':process,'manifest':common.pin(manifest_raw),
        'failure':failure,'state':state,'source':manifest['sources'],
        'original_archive':manifest['original_archive'],'input_before':before_inputs,'input_after':after_inputs,
        'original_numeric_contract':contract,'index':index_pin,
        'status':None if reduction is None else reduction['status'],
        'counts':None if reduction is None else reduction['counts'],
        'independent_replay':verification,
        'kept_rows':None if reduction is None else len(reduction['kept_original_row_indices']),
        'reduction_success_does_not_promise_compression_or_LP_convergence':True,
        'raw_model_or_full_original_goal_infeasibility_proved':False,
        'solver_calls':0,'model_calls':0,'candidate_calls':0,'feature_or_target_dots':0,'entropy_calls':0,
        'cpu_seconds_before_small_result':time.process_time(),
        'owner_child_wall_before_small_result':time.monotonic()-child_start,
        'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'completion_scope':'40 CPU / 55 owner wall checked after index and packet readback; final RESULT uses 44/58 reserve, owner checks actual exit and 45/60 whole-child bounds'}
    try:
        budget();packets.write_control(str(output),'RESULT.json',result);budget()
        print(json.dumps({'completed':success,'phase':state['phase'],'result_written':True},sort_keys=True))
    except BaseException:return 2
    return 0 if success else 2

if __name__=='__main__':raise SystemExit(main())
