"""Two real pipe sessions; new wire calls are not in-memory test calls."""
import hashlib,os,resource,selectors,signal,subprocess,time,traceback
from pathlib import Path
from qio import canonical,parse,save,identity,write,read
from qtests import word_fraction

def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU,(20,25));resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
def append(f,raw):
    view=memoryview(raw)
    while view:
        n=f.write(view)
        if not n:raise OSError('Nonprogressing stream retention')
        view=view[n:]
    f.flush();os.fsync(f.fileno())
def maps(pid):
    with (Path('/proc')/str(pid)/'maps').open('rb') as f:raw=f.read((512<<10)+1)
    if len(raw)>512<<10:raise ValueError('Bounded actual maps')
    paths=set()
    for line in raw.decode().splitlines():
        parts=line.split(maxsplit=5)
        if len(parts)==6 and parts[5].startswith('/'):
            if parts[5].endswith(' (deleted)'):raise ValueError('Deleted mapped image')
            paths.add(parts[5])
    if not 1<=len(paths)<=64:raise ValueError('Actual loaded image count')
    return {'maps_text':raw.decode(),'files':{p:identity(Path(p),512<<20) for p in sorted(paths)},
        'scope':'Actually mapped regular files at this retained idle protocol boundary.'}

def run(binary,expected_artifact,source_sha,profile_sha,kind,fixture,out,job,global_deadline):
    out.mkdir();start=time.monotonic();deadline=min(global_deadline,start+30)
    request_count=0;complete_responses=0;numeric_responses=0;child=None;error=None;passed=False;ledger=[];code=None;cleanup=[]
    env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TZ':'UTC','HEPTA_RUNTIME_JOB_ID':job}
    save(out/'REQUEST.json',{'argv':[str(binary)],'environment':env,'CPU_soft_hard':[20,25],
        'AS':128<<20,'wall_seconds':30,'risk_kind':kind,'same_saved_test_input':fixture['source_case'],
        'planned_new_C0_STEP':2,'planned_new_VJP':2,'planned_MAX_SELECT':1,'planned_protocol_requests':7})
    if identity(binary)!=expected_artifact:raise ValueError('Actual admitted worker ELF changed')
    with (out/'stdin.original').open('xb') as stdin_original,(out/'stdout.original').open('xb') as stdout_original,(out/'stderr.original').open('xb') as stderr:
        selector=selectors.DefaultSelector();buffer=bytearray();seen=0;read_calls=0
        def receive():
            nonlocal seen,read_calls
            while b'\n' not in buffer:
                remaining=deadline-time.monotonic()
                if remaining<=0:raise TimeoutError('Fixed wire response boundary')
                if not selector.select(remaining):raise TimeoutError('Fixed wire response deadline')
                chunk=os.read(child.stdout.fileno(),32769)
                read_calls+=1;seen+=len(chunk)
                if chunk:
                    append(stdout_original,chunk);buffer.extend(chunk)
                else:raise EOFError('Worker EOF before complete response')
                if seen>2<<20 or len(buffer)>32768:raise ValueError('Bounded raw response')
            index=buffer.index(10)+1;line=bytes(buffer[:index]);del buffer[:index]
            return line
        def exchange(op,extra):
            nonlocal request_count,complete_responses,numeric_responses
            if time.monotonic()>=deadline:raise TimeoutError('Before-next-wire request boundary')
            n=request_count+1
            value={'schema':'ndu.multinoise.request.v1','operation':op,'sequence':n,**extra}
            if op!='QUIT':value.update(source_manifest_sha256=source_sha,profile_sha256=profile_sha)
            raw=canonical(value)
            if len(raw)>32768:raise ValueError('Request line cap')
            write(out/('%02d_REQUEST.json'%n),raw);append(stdin_original,raw)
            entry={'sequence':n,'operation':op,'request_sha256':hashlib.sha256(raw[:-1]).hexdigest(),
                'request_retained':True,'stdin_write_returned':False,'response_retained':False}
            ledger.append(entry);request_count=n
            child.stdin.write(raw);child.stdin.flush();entry['stdin_write_returned']=True
            returned=receive();write(out/('%02d_RESPONSE.original.json'%n),returned)
            entry['response_retained']=True;entry['response_sha256']=hashlib.sha256(returned).hexdigest();complete_responses+=1
            answer=parse(returned)
            if canonical(answer)!=returned or answer.get('schema')!='ndu.multinoise.response.v1' or answer.get('operation')!=op or answer.get('sequence')!=n:
                raise ValueError('Original canonical response protocol')
            if (answer.get('request_sha256')!=entry['request_sha256'] or answer.get('source_manifest_sha256')!=source_sha
                or answer.get('profile_sha256')!=profile_sha or answer.get('authority')!='DENY_ALL'):
                raise ValueError('Actual issued request/source/authority binding')
            if op in ('C0_STEP','C0_VJP','MAX_VJP'):
                numeric_responses+=1
                if answer.get('numerical_admitted') is not True or answer.get('admission_errors')!=[]:raise ValueError('Actual numerical return rejected')
            return answer,entry['request_sha256']
        try:
            child=subprocess.Popen([str(binary)],cwd=out,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=stderr,start_new_session=True,preexec_fn=child_limits)
            save(out/'START.json',{'pid':child.pid,'normal_job_id':job})
            selector.register(child.stdout,selectors.EVENT_READ)
            hello,_=exchange('HELLO',{})
            if (hello.get('status')!='HELLO_ACCEPTED' or hello.get('HIA_float_kernel') is not False
                or hello.get('max_commands')!=4096 or hello.get('max_contexts')!=1024 or hello.get('max_line_bytes')!=32768
                or hello.get('derivative_semantics')!=fixture['base_return']['derivative_semantics']):raise ValueError('Actual standalone compiled handshake')
            before=maps(child.pid);save(out/'MAPPED_BEFORE.json',before)
            saved=fixture['base_request'];conditioning=hashlib.sha256(canonical({'case':fixture['source_case'],'original_request':saved})).hexdigest()
            handles=[];digests=[]
            for _ in range(2):
                answer,sha=exchange('C0_STEP',{**saved,'conditioning_sha256':conditioning})
                for name,v in fixture['base_return'].items():
                    if answer.get(name)!=v:raise ValueError('Cross-binary original primal word '+name)
                if answer.get('conditioning_sha256')!=conditioning or type(answer.get('session_handle')) is not int:raise ValueError('Issued original handle')
                handles.append(answer['session_handle']);digests.append(sha)
            if len(set(handles))!=2:raise ValueError('Two actually issued contexts')
            answer,_=exchange('C0_VJP',{'session_handle':handles[1],'original_primal_request_sha256':digests[1],
                'seed_word':fixture['base_vjp']['seed_word']})
            if (answer.get('session_handle')!=handles[1] or answer.get('original_primal_request_sha256')!=digests[1]
                or answer.get('conditioning_sha256')!=conditioning):raise ValueError('Returned actual primal VJP binding')
            for name,v in fixture['base_vjp'].items():
                if answer.get(name)!=v:raise ValueError('Actual C0_VJP vs retained test VJP '+name)
            chosen,max_sha=exchange('MAX_SELECT',{'primal_handles':handles})
            if (chosen.get('chosen_index')!=0 or chosen.get('active_mask')!=[True,True]
                or chosen.get('primal_handles')!=handles or chosen.get('primal_request_sha256')!=digests
                or chosen.get('root_words')!=[fixture['base_return']['root_word']]*2
                or chosen.get('root_word')!=fixture['base_return']['root_word'] or chosen.get('outside_fees_included') is not False
                or type(chosen.get('session_handle')) is not int or chosen['session_handle'] in handles):raise ValueError('Real pipe tied max receipt')
            answer,_=exchange('MAX_VJP',{'session_handle':chosen['session_handle'],'original_max_request_sha256':max_sha,
                'seed_word':fixture['base_vjp']['seed_word']})
            if (answer.get('session_handle')!=chosen['session_handle'] or answer.get('original_max_request_sha256')!=max_sha
                or answer.get('selected_primal_handle')!=handles[0] or answer.get('chosen_index')!=0
                or answer.get('active_mask')!=[True,True] or answer.get('selected_vjp')!=fixture['base_vjp']):raise ValueError('One fresh selected branch VJP')
            if answer['children_bar_words'][0]!=fixture['base_vjp']['children_bar_words'] or answer['coefficient_bar_words'][0]!=fixture['base_vjp']['coefficient_bar_words']:raise ValueError('Full selected action gradient words')
            child_bars=answer['children_bar_words'];coef_bars=answer['coefficient_bar_words']
            if len(child_bars)!=2 or len(coef_bars)!=2 or len(child_bars[1])!=saved['m'] or any(len(x)!=2 for x in child_bars[1]) or len(coef_bars[1])!=4:raise ValueError('Complete max gradient shapes')
            if any(word_fraction(x)!=0 for pair in child_bars[1] for x in pair) or any(word_fraction(x)!=0 for x in coef_bars[1]):raise ValueError('Unselected action zeros')
            after=maps(child.pid);save(out/'MAPPED_AFTER.json',after)
            if before['files']!=after['files']:raise ValueError('Actual loaded image words changed')
            answer,_=exchange('QUIT',{})
            want={'commands_received':7,'forward_attempts':2,'forward_complete_returns':2,'vjp_attempts':2,
                'vjp_complete_returns':2,'max_selection_returns':1,'primal_contexts':2,'max_contexts':1,'counts_are_not_durable_ACKs':True}
            if answer.get('status')!='QUIT_ACCEPTED' or answer.get('counts')!=want:raise ValueError('Actual external wire counts')
            child.stdin.close();code=child.wait(timeout=max(0.001,deadline-time.monotonic()))
            # Read every remaining stdout byte before interpreting EOF/success.
            tail=child.stdout.read(32769);seen+=len(tail);read_calls+=1
            if tail:append(stdout_original,tail)
            if buffer or tail or code!=0:raise ValueError('Actual QUIT/EOF/exit boundary')
            stderr.flush();os.fsync(stderr.fileno())
            if identity(out/'stderr.original')['bytes']!=0:raise ValueError('Unexpected actual worker stderr')
            if identity(binary)!=expected_artifact:raise ValueError('Worker ELF changed')
            passed=True
        except BaseException as e:error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
        finally:
            if child is not None and child.poll() is None:
                try:
                    try:os.killpg(child.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    code=child.wait(timeout=5)
                except BaseException as e:cleanup.append({'stage':'kill_wait','error':repr(e)})
            elif child is not None:code=child.returncode
            if child is not None and child.stdout is not None and child.poll() is not None:
                try:
                    rest=child.stdout.read((2<<20)+1);seen+=len(rest);read_calls+=1
                    if rest:append(stdout_original,rest)
                except BaseException as e:cleanup.append({'stage':'remaining_stdout','error':repr(e)})
            for label,f in [('stdin',stdin_original),('stdout',stdout_original),('stderr',stderr)]:
                try:f.flush();os.fsync(f.fileno())
                except BaseException as e:cleanup.append({'stage':label+'_flush','error':repr(e)})
            selector.close()
            if child is not None:
                for label,f in [('child_stdin',child.stdin),('child_stdout',child.stdout)]:
                    if f is not None:
                        try:f.close()
                        except BaseException as e:cleanup.append({'stage':label+'_close','error':repr(e)})
            result={'passed':passed and error is None and not cleanup,'error':error,'exit_code':code,'request_attempts':request_count,
                'complete_retained_responses':complete_responses,'complete_numeric_responses':numeric_responses,
                'ledger':ledger,'wall_seconds':time.monotonic()-start,'finalization_errors':cleanup,
                'stdout_read_calls_returned':read_calls,'stdout_bytes_returned_to_parent':seen,
                'streams':{n:identity(out/(n+'.original'),4<<20) for n in ('stdin','stdout','stderr')}}
            save(out/'PROCESS.json',result)
    if not result['passed']:raise RuntimeError('Actual external wire session failed: '+kind)
    return result
