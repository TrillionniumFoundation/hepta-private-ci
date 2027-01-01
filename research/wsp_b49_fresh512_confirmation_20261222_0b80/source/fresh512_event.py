"""Frozen event constants and metadata joins; no numerical model at import."""
from pathlib import Path
import hashlib,os,sys,types
from fresh512_io import need,pin,parse,encode

ROOT='/home/qian-qi/wsp0b80-b49-fresh512-confirmation-v1'
KEY='wsp0b80-b49-fresh512-five-arm-confirmation-once-v1'
PHASES=('generation','actor','evaluation','statistics')
THREADS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')
LIMITS={
    'generation':dict(cpu=180,hard_cpu=181,wall=260,output=96<<20,read=32<<20,expand=64<<20,operations=1000000),
    'actor':dict(cpu=500,hard_cpu=501,wall=680,output=320<<20,read=128<<20,expand=2<<30,operations=1000000),
    'evaluation':dict(cpu=180,hard_cpu=181,wall=240,output=72<<20,read=256<<20,expand=4<<30,operations=40000000),
    'statistics':dict(cpu=25,hard_cpu=26,wall=40,output=8<<20,read=128<<20,expand=256<<20,operations=1000000)}


def resources():
    return dict(phases=LIMITS,AS_bytes=1<<30,H_memory_bytes=1<<30,single_cpu=True,nice=15,
        parent_cpu_soft=9,parent_cpu_hard=10,parent_prefork_hard=501,parent_wall=1180,
        total_cpu_soft=894,total_CPU_hard_sum=899,combined_CPU_acceptance=900,
        timeout_wall=1200,H_timeout=1230,total_output_bytes=512<<20,controller_output_bytes=16<<20,
        file_bytes=8<<20,phase_terminal_reserve=4<<20,child_log_bytes=64<<10,
        public_statistics_bytes=2<<20,top_result_bytes=128<<10,
        runtime_hash_bytes_per_numeric_phase=256<<20,bootstrap_read_cap=4<<20,
        controller_read_cap=1<<30,controller_final_scan_files=16000,
        int_max_str_digits=10000,fraction_value_bits=16384,fraction_intermediate_bits=32770)


SOURCES={'fresh512_io.py','fresh512_event.py','fresh512_actor.py','fresh512_core.py',
    'fresh512_sampler.py','fresh_interfaces_4304.py','fresh512_generation.py','fresh512_evaluation.py',
    'fresh512_statistics.py','directed_mixture_512.py','exact_budget.py','numeric_profile.py',
    'export_inputs.py','fresh512_phase.py','fresh512_run.py','run_once.sh'}


def unwrap(value):
    if type(value) is dict and 'content' in value:
        need(not value.get('isError',False),'original tool success')
        structured=value.get('structuredContent')
        return structured or parse('\n'.join(x['text'] for x in value['content'] if x['type']=='text'))
    return value


def verify_history(reader,history):
    for ref in history.values():reader.scope.admit(ref['path'],ref)
    read=lambda name:reader.json(history[name]['path'],history[name])
    request=read('request');start=unwrap(read('start'));status=unwrap(read('status'));logs=unwrap(read('logs'))
    need(request['idempotency_key']=='wsp0b80-b49-fresh512-history-membership-once-v1'
        and start['job']['idempotency_key']==request['idempotency_key'],'original history request')
    need(all(start['job'][k]==request[k] for k in ('host','executable','args','cwd')),'original history argv identity')
    job=start['job']['id'];need(status['job_id']==logs['job_id']==job,'same original history job')
    need(status['state']=='succeeded' and status['exit_code']==0 and status['output_complete']
        and status['output_durable'] and not status['cancelled'] and not status['timed_out']
        and all(status['log_synced'].values()) and not any(status['log_truncated'].values()),'durable complete history')
    stdout=bytes.fromhex(logs['stdout']['bytes_hex']);stderr=bytes.fromhex(logs['stderr']['bytes_hex'])
    need(logs['stdout']['eof'] and logs['stderr']['eof'] and not stderr and stdout.decode()==logs['stdout']['text']
        and len(stdout)==status['log_bytes']['stdout']['stored']==status['log_bytes']['stdout']['seen'],'whole history stdout')
    response=parse(stdout);result=read('result');manifest=read('manifest');membership=read('membership');hp=read('protocol')
    need(result['protocol']=={k:history['protocol'][k] for k in ('bytes','sha256')}
        and request['args'][-1]==history['protocol']['sha256'] and hp['status']=='FROZEN_REVIEWED_ONCE',
        'original frozen history protocol binding')
    need(type(membership) is list and len(membership)==177 and len({x['case_id'] for x in membership})==177
        and all(r['ordinal']==i and r['in_prior4496'] is True for i,r in enumerate(membership)),
        'complete unique177 membership metadata')
    for name in ('result','manifest'):
        need({k:response[name][k] for k in ('bytes','sha256')}=={k:history[name][k] for k in ('bytes','sha256')},'history stdout identity join')
    need(response['complete'] and result['complete'] and result['known_count']==5520
        and result['development177_members']==result['development177_in_prior4496']==177
        and result['counts']['new_worlds']==result['counts']['Actor_calls']==result['counts']['DP_calls']==0,'closed history preparation')
    rows={r['name']:r for r in manifest};need(len(rows)==len(manifest),'unique history outputs')
    for name,filename in (('known','KNOWN_VERIFIED.private.jsonl'),('mirror','KNOWN_VERIFIED.sha256.bin'),('membership','DEVELOPMENT177_MEMBERSHIP.private.json')):
        need(all(rows[filename][k]==history[name][k] for k in ('bytes','sha256')),'whole history output binding')
    raw=reader.raw(history['known']['path'],history['known'])
    signatures=[parse(line) for line in raw.splitlines()]
    need(len(signatures)==5520 and all(type(x) is str for x in signatures) and len(set(signatures))==5520,'complete semantic exclusion set')
    mirror=reader.raw(history['mirror']['path'],history['mirror'])
    need(b''.join(hashlib.sha256(x.encode()).digest() for x in signatures)==mirror,'exact history string mirror')
    return frozenset(signatures),dict(job=job,result=history['result'],manifest=history['manifest'],
        membership=history['membership'],known=history['known'],mirror=history['mirror'],count=5520,
        global_exposure_absence_claimed=False)


class Context:
    def __init__(self,reader,protocol,digest):self.reader,self.protocol,self.digest=reader,protocol,digest

    def previous_index(self,phase,reference,name):
        reader=self.reader;reader.scope.admit(reference['path'],reference)
        seal=reader.json(reference['path'],reference)
        need(seal['complete'] is True and seal['phase']==phase and seal['event_key']==KEY
            and seal['protocol_sha256']==self.digest,'exact completed predecessor')
        files={f['name']:f for f in seal['files']};need(len(files)==len(seal['files']) and name in files,'complete predecessor index')
        ref=files[name];reader.scope.admit(ref['path'],ref);value=reader.json(ref['path'],ref)
        need(value['complete'] is True and len(value['cases'])==512,'all512 predecessor cases')
        for i,c in enumerate(value['cases']):
            need(c['ordinal']==i and c['case_id']=='fresh512_'+str(i).zfill(3)
                and c['split']==('iid' if i<256 else 'ood') and 1<=c['states']<=5461,'complete canonical case axis')
        value['source_ref']=ref;return value

    def fixed_bodies(self,reader,index):
        for ref in [index['checkpoint'],*index['bodies'].values()]:reader.scope.admit(ref['path'],ref)
        model=reader.zipped(index['checkpoint']['path'],index['checkpoint'],4<<20)
        raw={name:reader.raw(ref['path'],ref) for name,ref in index['bodies'].items()}
        return model,raw


def module(name,raw,root):
    need(name not in sys.modules,'one pinned module initialization')
    out=types.ModuleType(name);out.__file__=str(Path(root)/(name+'.py'));out.__package__='';sys.modules[name]=out
    exec(compile(raw,out.__file__,'exec'),out.__dict__);return out
