"""Saved JSON/normal identity and exact-rational presentation only.

Never import a producer, reader, interval kernel, model, codec or native module.
No archived exp/log/cubic computation or candidate objective is evaluated.
"""
from pathlib import Path
from fractions import Fraction
import hashlib
import json

BASE=Path('/workspace/library-files/hepta_private_ci_29c21622_work')
ACTUAL=BASE/'root_preference_two_cut_execution_v1'
SOURCE=BASE/'runtime_hia/state_preference_two_cut_outer_v1'
OUT=Path(__file__).resolve().parent
PINS={}
CHECKS=[]

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def read(path):
    b=path.read_bytes();PINS[str(path)]=pin(b);return b

def parse(raw):
    return json.loads(raw)

def need(x,label):
    if not x:raise AssertionError(label)
    CHECKS.append(label)

def unwrap(raw):
    v=parse(raw)
    if type(v.get('structuredContent')) is dict:
        return v['structuredContent']
    if 'content' in v:
        need(v.get('isError') is not True,'normal.tool_not_error')
        texts=[x['text'] for x in v['content'] if x['type']=='text']
        need(len(texts)==1,'normal.one_complete_original_text')
        return parse(texts[0])
    return v

def normal(names,terminal_raw):
    raw={k:read(ACTUAL/n) for k,n in names.items()}
    values={k:unwrap(b) for k,b in raw.items()}
    req,start,status,logs=(values[k] for k in ('request','start','status','logs'))
    j=start['job'];jid=j['id']
    need(jid==status['job_id']==logs['job_id'],'normal.shared_job')
    need(start['audit_recorded'] is True and start['launch']['ok'] is True
         and j['launch_state']=='launched' and j['launch_error'] is None and j['env_keys']==[],
         'normal.actual_launch')
    for k in ('host','executable','args','cwd','idempotency_key'):
        need(j[k]==req[k],'normal.exact_'+k)
    need(status['state']=='succeeded' and type(status['exit_code']) is int and status['exit_code']==0,
         'normal.succeeded_exit0')
    need(all(status[k] is True for k in ('audit_recorded','output_complete','output_durable','terminal_publication_confirmed'))
         and all(status[k] is False for k in ('automatic_retry','timed_out','cancelled')),
         'normal.complete_durable_terminal')
    need(logs['audit_recorded'] is True,'normal.logs_audit')
    streams={}
    for k in ('stdout','stderr'):
        r=logs[k];b=bytes.fromhex(r['bytes_hex']);streams[k]=b
        need(len(b)==r['size']==r['next_offset'] and r['offset']==0 and r['eof'] is True,
             'normal.complete_'+k)
        need(status['log_bytes'][k]=={'seen':len(b),'stored':len(b)} and status['log_errors'][k] is None
             and status['log_synced'][k] is True and status['log_truncated'][k] is False,
             'normal.durable_'+k)
        if 'text' in r:need(r['text']==b.decode('utf8'),'normal.text_raw_'+k)
    need(streams['stdout']==terminal_raw and streams['stderr']==b'','normal.exact_saved_terminal_bytes')
    return {'job_id':jid,'state':status['state'],'exit_code':status['exit_code'],
            'stdout':pin(streams['stdout']),'stderr':pin(streams['stderr']),
            'request':pin(raw['request']),'request_args':req['args'],'raw_names':names}

mfraw=read(SOURCE/'SOURCE_MANIFEST.json')
need(pin(mfraw)['sha256']=='8826d74d632c047107f61909e1ca0b78a9c287e5fed0712a2a5dead893918673','exact_frozen_source')
mf=parse(mfraw)
for n,p in mf['files'].items():need(pin(read(SOURCE/n))==p,'source.'+n)
result_raw=read(ACTUAL/'terminal_decoded/RESULT.json')
receipt_raw=read(ACTUAL/'terminal_decoded/RECEIPT.json')
process_raw=read(ACTUAL/'terminal_decoded/PROCESS.json')
saved_raw=read(ACTUAL/'SAVED_RESULT.original.json')
result,receipt,process,saved=map(parse,(result_raw,receipt_raw,process_raw,saved_raw))
need(pin(result_raw)=={'bytes':32528,'sha256':'8d476bfed579555d92613af612b092b5f85ade22f803e42e9a20f7bb82a001bc'},'actual.result_pin')
need(receipt['passed'] is True and receipt['error'] is None and receipt['preservation_errors']==[]
     and receipt['result']==pin(result_raw),'actual.successful_receipt_result_join')
need(process['error'] is None and process['closing_errors']==[] and process['work_expired'] is False,
     'actual.process_success')
producer_normal=normal({'request':'ACTUAL_NORMAL_REQUEST.original.json','start':'ACTUAL_START.original.json',
    'status':'ACTUAL_STATUS02.original.json','logs':'ACTUAL_LOGS01.original.json'},receipt_raw)
reader_normal=normal({'request':'SAVED_NORMAL_REQUEST.actual.json','start':'SAVED_START.original.json',
    'status':'SAVED_STATUS01.original.json','logs':'SAVED_LOGS01.original.json'},saved_raw)
need(saved['passed'] is True and saved['error'] is None,'saved_reader.actual_PASS')
sr=saved['result']
need(sr['actual_job_id']==producer_normal['job_id'] and sr['source_manifest_sha256']==pin(mfraw)['sha256'],
     'saved_reader.actual_producer_source')
need(sr['archive']=={k:receipt['archive'][k] for k in ('bytes','sha256')}
     and sr['members']==receipt['archive']['members']==310 and sr['original_records']==[136,136]
     and sr['full_CRC_EOF_SHA'] is True,'saved_reader.whole_archive_reported')
need(sr['new_strict_evaluations']==0 and sr['exact_rational_recheck_calls']==1
     and sr['adoption_authorized'] is False,'saved_reader.scope')
need(result['completed_evaluations']==result['new_strict_evaluator_calls']==2
     and result['new_model_native_codec_target_calls']==0 and result['old_evaluations_repeated']==0
     and result['old_acceptance_changed'] is False and result['adoption_authorized'] is False,'actual.fixed_scope')
inp_raw=read(ACTUAL/'SAVED_INPUT.actual.json');inp=parse(inp_raw)
need(inp['receipt']=={'path':inp['receipt']['path'],**pin(receipt_raw)},'saved_input.exact_receipt')
for k,n in producer_normal['raw_names'].items():
    need({x:inp['normal'][k][x] for x in ('bytes','sha256')}==PINS[str(ACTUAL/n)],'saved_input.normal.'+k)
need({k:inp['archive'][k] for k in ('bytes','sha256')}==sr['archive'],'saved_input.archive')
need(pin(inp_raw)['sha256'] in reader_normal['request_args'],'saved_input.request_hash')
analysis=result['analysis'];columns=analysis['columns']
need(analysis['new_strict_evaluations']==2 and analysis['old_corner_evaluations_repeated']==0
     and analysis['old_acceptance_changed'] is False
     and analysis['preference_manipulation_or_user_preference_validity_proved'] is False,
     'analysis.declared_scope')
for k,controls in analysis['four_H_negative_controls'].items():
    need(controls['exact_preference_difference']=={'P0':{'numerator':'0','denominator':'1'},
         'P1':{'numerator':'0','denominator':'1'}} and controls['both_differences_enclose_zero'] is True
         and controls['same_returned_endpoint_words']=={'P0':True,'P1':True},'negative_control.'+k)

def fraction(x):return Fraction(int(x['numerator']),int(x['denominator']))
def interval(x):return (fraction(x['lo']),fraction(x['hi']))
def original(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
def outward(x,places=24):
    scale=10**places
    lo=x[0].numerator*scale//x[0].denominator
    hi=-((-x[1].numerator*scale)//x[1].denominator)
    def fmt(n):
        sign='-' if n<0 else '';n=abs(n)
        return sign+str(n//scale)+'.'+str(n%scale).zfill(places)
    return {'decimal_lower':fmt(lo),'decimal_upper':fmt(hi),'decimal_places':places}

display={}
for column,row in columns.items():
    display[column]={'values':{k:outward(interval(v)) for k,v in row['values'].items()},
        'terms':{k:{'sign_from_saved_result':v['sign'],**outward(interval(v['interval']))} for k,v in row['terms'].items()},
        'original_net':outward(interval(row['original_net_interval']))}
    for k,v in row['terms'].items():
        lo,hi=interval(v['interval'])
        need(lo<=hi,'saved_interval.ordered.'+column+'.'+k)
        sign='strictly_positive' if lo>0 else 'strictly_negative' if hi<0 else 'exactly_zero' if lo==hi==0 else 'unknown_interval_not_separated_from_zero'
        need(sign==v['sign'],'saved_interval.sign.'+column+'.'+k)
j=columns['J_raw'];p=interval(j['terms']['P1']['interval']);net=interval(j['original_net_interval'])
need(p[0]>0 and net[0]>0,'positive_ratio_inputs')
ratio=(100*p[0]/net[1],100*p[1]/net[0])
w1=interval(j['values']['w1']);v0=interval(j['values']['v0'])
fixed=(w1[0]-v0[1],w1[1]-v0[0])
display['derived_presentation']={'P1_share_of_positive_net_percent':outward(ratio,18),
    'fixed_baseline_preference_net':{'exact':{'lo':original(fixed[0]),'hi':original(fixed[1])},**outward(fixed)},
    'operations':'Only conversion of already saved rational endpoints, their ratio, and w1 minus v0. No CE/C0 or interval kernel call.'}
facts={'schema':'repo-audit.preference-two-cut.saved-facts.v1','checks':CHECKS,'check_count':len(CHECKS),
    'input_pins':PINS,'producer_normal':producer_normal,'saved_reader_normal':reader_normal,
    'actual_archive_descriptor':receipt['archive'],'full_actual_archive_reopened_here':False,
    'reported_whole_archive_audit_evidence':pin(saved_raw),'source_payloads_verified':len(mf['files']),
    'new_core_evaluations_here':0,'candidate_modules_imported_here':0,'H_calls':0,'Git_ref_writes':0,
    'saved_record_scope':'Remote saved-only reader reports 310 full members, 272 ordered records and request-return ACK joins. This review does not independently recompute each recorded primitive arithmetic operation.'}
for name,value in [('SAVED_FACTS.json',facts),('RATIONAL_DISPLAY.json',display)]:
    with (OUT/name).open('xb') as f:f.write(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2).encode()+b'\n')
print(json.dumps({'checks':len(CHECKS),'producer_job':producer_normal['job_id'],'reader_job':reader_normal['job_id'],
    'J':display['J_raw'],'derived':display['derived_presentation']},indent=2))
