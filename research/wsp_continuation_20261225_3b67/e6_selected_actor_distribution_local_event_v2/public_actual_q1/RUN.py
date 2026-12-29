"""One independent graph traversal of the already observed fixed Actor policy."""
from collections import Counter
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import types
import zipfile
import zlib

HERE = Path(__file__).resolve().parent
OPERATION = 'wsp-3b67-e6-selected-actor-distribution-v1-q1'
LIMITS = {'CPU_soft_seconds':45, 'CPU_hard_seconds':50, 'alarm_seconds':60,
          'outer_seconds':75, 'address_space_bytes':536870912,
          'file_bytes':4194304, 'total_output_bytes':8388608}
MODULES = ('evidence_io', 'bound_io', 'source_graph', 'antichain_exact', 'adapter_io', 'verify_distribution')
WORLDS = tuple(f'{i:04}' for i in range(128))
META_INPUTS = {'event_result','events','event_input_archive','input_binding','actor_result',
               'actor_actions','frontier_result','candidate','event_terminal','event_collection',
               'actor_terminal','actor_collection','frontier_terminal','frontier_outer'}
DATA_ARCHIVE = {'bytes':2225206,'sha256':'1fc5ff7789b9b2a4b85b34cb926222e3eb1fd686db79afb13dab0a380cd9d4cd'}
DATA_MANIFEST = {'bytes':93582,'sha256':'1ede3729cba873b2d06aa49ec8d19abe37267688c470ac5040e811ed662302cc'}
FRONTIER_SOURCE = {'bytes':18602,'sha256':'d834973c02240f594907c3b32631942b93f5bfe3b6edd099a892b651e527c15e'}
ACTOR_SOURCE = {'bytes':25954,'sha256':'1f7e2abc653bff460ae09260bef759a856ed890463e7d943e3a480d49f3f3b17'}


def need(ok, message):
    if not ok: raise ValueError(message)


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def load(name, raw):
    need(name not in sys.modules,'FRESH_SOURCE_MODULE')
    module=types.ModuleType(name);module.__file__=str(HERE/(name+'.py'));sys.modules[name]=module
    exec(compile(raw,module.__file__,'exec'),module.__dict__)
    return module


def no_models():
    need(not any(n.split('.')[0] in {'numpy','torch','scipy','jax','tensorflow'} for n in sys.modules),
         'NO_MODEL_OR_FIT_LIBRARY')


def lines(raw, row_cap, byte_cap, document):
    decoder=zlib.decompressobj(31);expanded=decoder.decompress(raw,byte_cap+1)
    need(len(expanded)<=byte_cap and decoder.eof and not decoder.unconsumed_tail
         and not decoder.unused_data and expanded.endswith(b'\n'),'ONE_COMPLETE_BOUNDED_GZIP')
    rows=expanded.splitlines()
    need(0<len(rows)<=row_cap and all(0<len(x)<=1<<20 for x in rows),'COMPLETE_JSONL_EXTENT')
    return (document(x) for x in rows)


def archive(raw, document, manifest_pin=None):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist();need(len(names)==len(set(names)) and 'MANIFEST.json' in names,'CLOSED_ZIP')
        need(all(not x.is_dir() and not x.flag_bits&1 and x.file_size<=4<<20 for x in z.infolist())
             and sum(x.file_size for x in z.infolist())<=16<<20,'BOUNDED_ZIP')
        mraw=z.read('MANIFEST.json')
        if manifest_pin is not None:need(pin(mraw)==manifest_pin,'ORIGINAL_ARCHIVE_MANIFEST')
        manifest=document(mraw);need(set(manifest['files'])==set(names)-{'MANIFEST.json'},'MANIFEST_NAMESPACE')
        payload={n:z.read(n) for n in sorted(manifest['files'])}
        need(all(pin(b)==manifest['files'][n] for n,b in payload.items()),'ALL_MEMBER_CRC_AND_SHA')
    return manifest,payload


def main():
    need(len(sys.argv)==3 and all(len(x)==64 and all(c in '0123456789abcdef' for c in x)
                                 for x in sys.argv[1:]),'REQUEST_AND_APPROVAL_SHA')
    need(sys.platform=='linux' and sys.flags.isolated and sys.flags.no_site
         and sys.dont_write_bytecode and not sys.flags.optimize,'ISOLATED_FIXED_ENTRY')
    rr=(HERE/'REQUEST.json').read_bytes();ar=(HERE/'ROOT_APPROVAL.json').read_bytes()
    need(len(rr)<=1<<20 and len(ar)<=1<<20 and pin(rr)['sha256']==sys.argv[1]
         and pin(ar)['sha256']==sys.argv[2],'ORIGINAL_CONTROL_HASHES')
    request,approval=json.loads(rr),json.loads(ar)
    need(request['schema']=='hepta.e6.selected-actor-distribution.request.v1'
         and request['operation_key']==OPERATION and request['limits']==LIMITS,'FIXED_REQUEST')
    need(approval['schema']=='hepta.e6.selected-actor-distribution.root-approval.v1'
         and approval['operation_key']==OPERATION and approval['request']==pin(rr)
         and approval['entry']==request['entry'] and approval['authorized'] is True
         and type(approval['allowed_runs']) is int and approval['allowed_runs']==1
         and approval['original_producers_and_complete_collections_independently_verified'] is True
         and approval['production_adoption'] is False,'ONE_INDEPENDENTLY_APPROVED_RESEARCH_RUN')
    out=HERE/'run_q1';out.mkdir(mode=0o700,exist_ok=False)
    started,cpu=time.monotonic(),time.process_time();guard=artifacts=None;counts,state=Counter(),{}
    result={'schema':'hepta.e6.selected-actor-distribution.result.v1','operation_key':OPERATION,
            'passed':False,'phase':'preflight','component_started':False,'checkpoint_writes':0,
            'new_model_calls':0,'new_worlds':0,'TEST_queries':0,'fit_calls':0,'candidate_selections':0,
            'automatic_retry':False,'decision':None,'production_adoption':False}
    try:
        no_models();allowed=os.sched_getaffinity(0);need(allowed,'CPU_AFFINITY')
        os.sched_setaffinity(0,{min(allowed)})
        for k,a,b in ((resource.RLIMIT_CPU,45,50),(resource.RLIMIT_AS,512<<20,512<<20),
                       (resource.RLIMIT_FSIZE,4<<20,4<<20)):
            old=resource.getrlimit(k);need((old[0]==resource.RLIM_INFINITY or old[0]>=a)
                 and (old[1]==resource.RLIM_INFINITY or old[1]>=b),'NO_LIMIT_WEAKENING')
            resource.setrlimit(k,(a,b))
        def expired(*_):raise TimeoutError('FIXED_DISTRIBUTION_BUDGET')
        signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(60)
        sys.set_int_max_str_digits(100000)
        need(set(request['sources'])=={n+'.py' for n in MODULES},'EXACT_SIX_SOURCE_MODULES')
        bootstrap={}
        for name in MODULES[:2]:
            raw=(HERE/(name+'.py')).read_bytes();need(pin(raw)==request['sources'][name+'.py'],'BOOTSTRAP_BYTES')
            bootstrap[name]=raw;load(name,raw)
        bio=sys.modules['bound_io'];guard=bio.Guard();doc=bio.document
        need(guard.checked_file(HERE/'REQUEST.json',pin(rr))==rr
             and guard.checked_file(HERE/'ROOT_APPROVAL.json',pin(ar))==ar,'SAME_ORIGINAL_CONTROLS')
        guard.checked_file(HERE/'RUN.py',request['entry'])
        source={n:guard.checked_file(HERE/n,p,2<<20) for n,p in request['sources'].items()}
        need(all(source[n+'.py']==b for n,b in bootstrap.items()),'SAME_EXECUTED_BOOTSTRAP')
        for name in MODULES[2:]:guard.load_checked_module(name,source[name+'.py'],HERE/(name+'.py'))
        artifacts=sys.modules['evidence_io'].Artifacts(out,total=8<<20,per_file=4<<20)
        need(set(request['inputs'])==META_INPUTS|{'actor_rows/'+w for w in WORLDS},'CLOSED_INPUT_SET')
        data={};input_bytes=0
        for name,spec in sorted(request['inputs'].items()):
            need(type(spec) is dict and set(spec)=={'path','identity'},'EXACT_INPUT_SPEC')
            data[name]=guard.checked_file(Path(spec['path']),spec['identity'],4<<20)
            input_bytes+=len(data[name]);need(input_bytes<=32<<20,'TOTAL_INPUT_BYTE_CAP')
        event,actor,frontier=(doc(data[n]) for n in ('event_result','actor_result','frontier_result'))
        need(event['passed'] is True and event['source_and_inputs_after_equal'] is True
             and event['after_errors']==[] and event['artifacts_before_result']['EVENTS.private.zip']==pin(data['events']),
             'ORIGINAL_COMPLETE_EVENT_RESULT')
        need(actor['passed'] is True and actor['full_Actor_equivalence_verified'] is True
             and actor['source_and_inputs_after_equal'] is True and actor['after_errors']==[]
             and actor['original_checkpoint_unchanged'] is True and actor['complete_rows']==1386
             and actor['complete_worlds']==128 and actor['candidate']==pin(data['candidate'])
             and actor['event_result']==pin(data['event_result']) and actor['frontier_result']==pin(data['frontier_result'])
             and actor['artifacts_before_result']['CANDIDATE_ACTIONS.u8']==pin(data['actor_actions']),
             'ORIGINAL_COMPLETE_ACTOR_AND_ACTUAL_ACTIONS')
        need([v['identity'] for k,v in actor['source_and_inputs_before'].items()
              if k.endswith('/RUN.py')]==[ACTOR_SOURCE],'ORIGINAL_FULL_ACTOR_SOURCE')
        need(frontier['passed'] is True and frontier['source_and_inputs_after_equal'] is True
             and frontier['after_errors']==[] and frontier['proposal_emitted'] is True
             and frontier['proposal_identity']==pin(data['candidate']) and len(data['candidate'])==32
             and frontier['event_result']==pin(data['event_result']) and len(data['actor_actions'])==1386,
             'EXACT_PRESELECTED_CANDIDATE')
        need([v['identity'] for k,v in frontier['source_and_inputs_before'].items()
              if k.endswith('/SELECT_ACTUAL.py')]==[FRONTIER_SOURCE],'ORIGINAL_FRONTIER_SOURCE')
        for name in ('event_terminal','event_collection','actor_terminal','actor_collection','frontier_terminal','frontier_outer'):
            need(type(doc(data[name])) is dict,'ROOT_AUTHENTICATED_ORIGINAL_RECEIPT')
        need(doc(data['frontier_outer'])['passed'] is True,'ORIGINAL_FRONTIER_OUTER')
        need(pin(data['event_input_archive'])==DATA_ARCHIVE,'ORIGINAL_EVENT_INPUT_ARCHIVE')
        manifest,payload=archive(data['event_input_archive'],doc,DATA_MANIFEST)
        binding=doc(data['input_binding'])
        need(manifest['files']==binding['files'] and len(payload)==644
             and event['summary']['input_binding']==pin(data['input_binding']),'ORIGINAL_EVENT_INPUT_BINDING')
        _,retained=archive(data['events'],doc)
        need(set(retained)=={'WORLD_EVENTS.jsonl.gz','POOLED_EVENTS.jsonl.gz','WORLD_DIAGNOSTICS.json','INPUT_BINDING.json'}
             and retained['INPUT_BINDING.json']==data['input_binding'],'COMPLETE_EVENT_EVIDENCE')
        rows={};actions=bytearray()
        for world in WORLDS:
            raw=data['actor_rows/'+world]
            need(actor['artifacts_before_result']['rows/'+world+'.jsonl.gz']==pin(raw),'ACTUAL_ACTOR_RETURN_BYTES')
            rows[world]=list(lines(raw,5461,8<<20,doc));actions.extend(x['candidate_action'] for x in rows[world])
        need(bytes(actions)==data['actor_actions'],'FULL_ACTOR_ACTION_VECTOR')
        chosen=frontier['selection']['selected'];selected=dict(chosen,cell=dict(chosen['cell']))
        for key in ('mean','risk','calls','J'):
            selected['cell'][key]=sys.modules['adapter_io'].rational_object(selected['cell'][key],262144)
        names={f'worlds/{w}.{ext}' for w in WORLDS for ext in ('json.gz','fees.json')}
        names|={f'actions/{w}.e6_actions.npy' for w in WORLDS}|{f'baseline/{w}.json' for w in WORLDS}
        result.update(phase='independent_forward',component_started=True)
        def emit(world,record):artifacts.gzip_lines('worlds/'+world+'.jsonl.gz',[record])
        report=sys.modules['verify_distribution'].run({n:payload[n] for n in names},rows,
            lines(retained['WORLD_EVENTS.jsonl.gz'],600000,64<<20,doc),selected,counts,state,emit)
        artifacts.put_json('POOLED_RESULT.json',report)
        result.update(phase='pending_after',component=report,candidate=pin(data['candidate']),
                      event_result=pin(data['event_result']),actor_result=pin(data['actor_result']),
                      frontier_result=pin(data['frontier_result']))
    except BaseException as exc:
        result['failure']={'type':type(exc).__name__,'message':str(exc)[:8192],
                           'traceback':traceback.format_exc(limit=16)[-16384:]}
    finally:
        remaining=signal.alarm(0);after,errors=({},[]) if guard is None else guard.after()
        try:no_models()
        except BaseException as exc:errors.append({'gate':'imports','message':str(exc)})
        equal=guard is not None and not errors and guard.json_bytes(guard.records)==guard.json_bytes(after)
        complete=result['phase']=='pending_after' and 'failure' not in result and equal
        result.update(passed=complete,phase='completed' if complete else 'NOT_COMPLETED',counts=dict(counts),
            component_state=state,source_and_inputs_before={} if guard is None else guard.records,
            source_and_inputs_after=after,source_and_inputs_after_equal=equal,after_errors=errors,
            cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,
            maxrss_KiB_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            actual_python=sys.version,actual_executable=sys.executable,alarm_remaining_when_cancelled=remaining,
            finalization_excluded_from_inner_alarm=True,original_outer_terminal_and_dependency_gate_required=True)
        if artifacts is not None:
            result['artifacts_before_result']=artifacts.finish();artifacts.put_json('RESULT.json',result)
        else:
            raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode();need(len(raw)<=4<<20,'FAILURE_OUTPUT_CAP')
            with (out/'RESULT.json').open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        print(json.dumps({'operation_key':OPERATION,'passed':complete,
                          'root_forward_returns':counts['independent_selected_root_forward_returns']}))
    return 0 if complete else 1


if __name__=='__main__':raise SystemExit(main())
