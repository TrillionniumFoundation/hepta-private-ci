"""Independent original-only audit of the completed Pure16 execution.

No import or call of the candidate, qualifier, reference or retention modules.
All calculations below use retained returned data and explicit rational
identities. This does not launch or replay the scientific job.
"""
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
import base64
import hashlib
import io
import json
import math
import struct
import sys
import zipfile

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'source'
ROOT_CONTROL=HERE.parents[1]/'root_quotient_pure16_actual_v1'
REMOTE='/home/qian-qi/work/ndu-control-quotient-fraction-29c21622-20261226-v1'
COMMIT='1254fda40afc5ffceab9281a6b32e033e7b7a161'
JOB='1a2b50537d4-d253-3738a'
MF='7c9ea3fda3acc83495d8175841aebfbd89034398667b240e4f56660baa29aab4'
ZIP_SHA='33b9f3b00ba36ff69303ad465482b8bcd2901e48942696bfa20d4e7b64684aab'
IDS=('K01','K02','H01','H02','D01','D02','C01','C02','W01','W02','F01','F02','R01','R02','R03','R04')
checks=[]

def sha(raw):return hashlib.sha256(raw).hexdigest()

def pin(path):
    raw=path.read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}

def check(name, condition):
    checks.append({'name':name,'passed':bool(condition)})
    if not condition:raise AssertionError(name)

def read(path):return json.loads(path.read_bytes())

def tool_value(path):
    d=read(path)
    if d.get('isError') is True:raise ValueError('Original tool result is error')
    values=[json.loads(c['text']) for c in d['content'] if c['type']=='text']
    if len(values)!=1:raise ValueError('One original JSON tool value required')
    return values[0]

def write_bytes(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(raw)
    check('local_exact_copy:'+str(path.relative_to(HERE)),path.read_bytes()==raw)

def serial(value):
    if type(value) is Q:
        return {'kind':'Fraction','numerator_hex':hex(value.numerator),'denominator_hex':hex(value.denominator)}
    if type(value) is tuple:return {'kind':'tuple','items':[serial(v) for v in value]}
    if type(value) is list:return [serial(v) for v in value]
    if type(value) is dict:return {k:serial(v) for k,v in value.items()}
    return value

def save(name,value):
    raw=(json.dumps(serial(value),ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    write_bytes(HERE/name,raw)
    return pin(HERE/name)

def decode(value):
    if value is None or type(value) in (str,bool,int):return value
    if type(value) is list:return [decode(v) for v in value]
    if type(value) is not dict:raise ValueError('No floating-point journal values expected')
    if value.get('kind')=='Fraction':
        if set(value)!= {'kind','numerator_hex','denominator_hex'}:raise ValueError('Fraction fields')
        n=int(value['numerator_hex'],16);d=int(value['denominator_hex'],16)
        if d<=0 or max(abs(n).bit_length(),d.bit_length())>8192 or math.gcd(n,d)!=1:
            raise ValueError('Bounded canonical Fraction')
        if hex(n)!=value['numerator_hex'] or hex(d)!=value['denominator_hex']:raise ValueError('Canonical hex')
        return Q(n,d)
    if value.get('kind')=='tuple':
        if set(value)!= {'kind','items'}:raise ValueError('Tuple fields')
        return tuple(decode(v) for v in value['items'])
    # Law/Driver remain plain data. No class constructor, validation or replay.
    return {k:decode(v) for k,v in value.items()}

def main():
    originals=HERE/'originals'
    original_map=[]
    controls=tool_value(HERE/'CONTROL_READBACK.tool-result.json')
    check('normal_readback_complete',controls['truncated'] is False)
    for row in controls['files']:
        raw=row['text'].encode()
        check('remote_control_identity:'+row['path'],row['eof'] and len(raw)==row['size'] and sha(raw)==row['sha256'])
        rel=Path(row['path']).relative_to(REMOTE).as_posix()
        target=HERE/'remote_controls'/rel
        write_bytes(target,raw)
        original_map.append({'remote_host':'rog','remote_path':row['path'],'version':row['version'],'local':pin(target)})
    ah=read(HERE/'remote_controls/FIRST_QUALIFICATION_HANDOFF.json')
    br=tool_value(HERE/'ARCHIVE_READ.tool-result.json')
    info=tool_value(HERE/'ARCHIVE_INFO.tool-result.json')
    raw=base64.b64decode(br['data_base64'],validate=True)
    check('archive_full_binary_EOF',br['offset']==0 and br['eof'] and br['next_offset']==br['size']==len(raw)==24954)
    check('archive_whole_SHA_and_immutable_version',sha(raw)==br['chunk_sha256']==ah['sha256']==info['sha256']==ZIP_SHA and info['version']==br['version'] and info['size']==len(raw) and info['metadata']['link_count']==1)
    write_bytes(HERE/'first_qualification_q1.original.zip',raw)
    members=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        check('archive_exact_seven_members',set(names)=={'FILE_MANIFEST.json','PROCESS.json','REQUEST.original.json','RESULT.json','RETURNS.jsonl','SOURCE_AFTER.json','SOURCE_ORIGINALS.json'} and len(names)==7)
        check('archive_all_CRC',z.testzip() is None)
        for name in names:
            zi=z.getinfo(name)
            with z.open(name) as f:
                data=f.read()
                eof=f.read(1)==b''
            check('archive_EOF_size:'+name,eof and len(data)==zi.file_size)
            write_bytes(originals/name,data)
            members.append({'name':name,'bytes':len(data),'sha256':sha(data),'CRC32':zi.CRC,'complete_EOF':True})
    manifest=read(originals/'FILE_MANIFEST.json')
    check('archive_manifest_size',len(manifest['files'])==6)
    for row in manifest['files']:
        p=pin(originals/row['path'])
        check('archive_member_full_SHA:'+row['path'],p['bytes']==row['bytes'] and p['sha256']==row['sha256'])
    for name in ('RESULT.json','PROCESS.json','FILE_MANIFEST.json'):
        check('standalone_equals_archive:'+name,(originals/name).read_bytes()==(HERE/'remote_controls/first_qualification_q1'/name).read_bytes())

    root_normal_files=('OPERATOR_REQUEST.original.json','OPERATOR_START.original.json',
        'ROOT_ACTUAL_PUBLICATION.json','OBSERVATION_01_STATUS.tool-result.json',
        'OBSERVATION_01_LOGS.tool-result.json','LOCAL_ACTUAL_BUNDLE.json')
    for name in root_normal_files:
        write_bytes(HERE/'normal'/name,(ROOT_CONTROL/name).read_bytes())
    status=tool_value(HERE/'normal/OBSERVATION_01_STATUS.tool-result.json')
    logs=tool_value(HERE/'normal/OBSERVATION_01_LOGS.tool-result.json')
    request=read(HERE/'normal/OPERATOR_REQUEST.original.json')
    start=read(HERE/'normal/OPERATOR_START.original.json')
    publication=read(HERE/'normal/ROOT_ACTUAL_PUBLICATION.json')
    check('normal_authoritative_success',status['job_id']==logs['job_id']==start['job']['id']==JOB and status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable'] and not status['timed_out'] and not status['cancelled'])
    check('unique_launch_key',start['reused'] is False and start['job']['idempotency_key']==request['idempotency_key']=='ndu-quotient-fraction-pure16-first-q1-29c216-20261226')
    check('normal_request_resources',request['host']=='rog' and request['executable']=='/usr/bin/python3.14' and request['timeout_seconds']==60 and request['cpu_quota_percent']==100 and request['memory_max_bytes']==536870912 and request['nice']==15)
    for stream,size in (('stdout',213),('stderr',0)):
        row=logs[stream];data=bytes.fromhex(row['bytes_hex'])
        check('normal_full_'+stream,len(data)==row['size']==row['next_offset']==size and row['offset']==0 and row['eof'] and data==row['text'].encode() and status['log_bytes'][stream]=={'seen':size,'stored':size} and status['log_synced'][stream] and not status['log_truncated'][stream] and status['log_errors'][stream] is None)
        write_bytes(HERE/'normal'/('normal.'+stream+'.original'),data)
    stdout=json.loads((HERE/'normal/normal.stdout.original').read_bytes())
    check('normal_output_archive_binding',stdout['status']=='PASSED' and stdout['archive_sha256']==ZIP_SHA and stdout['output']==REMOTE+'/first_qualification_q1')
    for name in ('ROOT_ACTUAL_PUBLICATION.json','OPERATOR_REQUEST.original.json','OPERATOR_START.original.json'):
        check('root_local_remote_original_equal:'+name,(HERE/'normal'/name).read_bytes()==(HERE/'remote_controls'/name).read_bytes())
    check('publication',publication['schema']=='ndu.quotient-fraction.publication.v1' and publication['commit']==COMMIT and publication['source_full_readback_passed'] and publication['source_manifest_sha256']==MF and publication['authorize_once']=='quotient_fraction_qualification_q1')

    sr=read(originals/'SOURCE_ORIGINALS.json')
    local_manifest=(SOURCE/'SOURCE_MANIFEST.json').read_bytes()
    check('exact_source_manifest_before_after',sha(local_manifest)==MF and local_manifest==(originals/'SOURCE_AFTER.json').read_bytes()==(HERE/'remote_controls/source/SOURCE_MANIFEST.json').read_bytes() and sr['manifest']==json.loads(local_manifest))
    source_records=[]
    check('all_seven_source_payloads',len(sr['files'])==7)
    for row in sr['manifest']['files']:
        b=sr['files'][row['path']].encode()
        check('source_identity:'+row['path'],len(b)==row['bytes'] and sha(b)==row['sha256'] and b==(SOURCE/row['path']).read_bytes())
        source_records.append({'path':row['path'],'bytes':len(b),'sha256':sha(b)})
    check('actual_publication_string',sr['publication_original'].encode()==(HERE/'normal/ROOT_ACTUAL_PUBLICATION.json').read_bytes())
    check('actual_interpreter_binding',sr['python_sha256']=='52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41' and sr['python_version'].startswith('3.14.'))
    process=read(originals/'PROCESS.json');result=decode(read(originals/'RESULT.json'))
    inner_request=read(originals/'REQUEST.original.json')
    check('inner_request_binding',inner_request['commit']==COMMIT and inner_request['source_manifest_sha256']==MF and inner_request['argv']==request['args'][3:] and inner_request['cwd']==request['cwd'])
    check('complete_process',process['qualification_phase_status']==result['status']=='PASSED' and process['intended_exit_code']==0 and process['close_errors']==[] and tuple(process['completed_cases'])==result['cases']==IDS)

    journal=(originals/'RETURNS.jsonl').read_bytes()
    rows=[];previous='0'*64;events=Counter()
    for i,line in enumerate(journal.splitlines(keepends=True),1):
        r=json.loads(line)
        canonical=(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        check('journal_canonical_chain:'+str(i),canonical==line and r['seq']==i and r['previous_sha256']==previous)
        previous=sha(line);events[r['event']]+=1
        rows.append({'raw':r,'payload':decode(r['payload']),'line_sha256':previous})
    expected_events={'RUN_START':1,'CASE_REQUEST':16,'REQUEST':21,'RETURN':16,'EXCEPTION':5,'CASE_EVIDENCE':16,'CASE_RESULT':16,'RUN_RESULT':1}
    summary={'bytes':len(journal),'sha256':sha(journal),'records':len(rows),'events':dict(events),'tail_sha256':previous}
    check('complete92_journal',journal.endswith(b'\n') and len(rows)==92 and dict(events)==expected_events and summary==result['journal']==process['whole_return_readback'])
    expected_counts={'requested':21,'attempted':21,'returned':16,'exceptions':5,'retained_returns':16,'retained_exceptions':5,'groups':16,'reference_evidence':16,'records':92}
    check('actual_counts',result['counts']==expected_counts and rows[-1]['payload']['observed']==rows[-1]['payload']['expected']==expected_counts and rows[-1]['payload']['counts_match'] is True)
    check('scope_zero',result['old_qualification_runs']==result['exp_log_calls']==result['model_native_codec_targets_fd_vjp']==0)

    pending=None;calls=[];case_order=[];ev={};raw_ev={}
    for entry in rows:
        r=entry['raw'];p=entry['payload'];kind=r['event']
        if kind=='REQUEST':
            check('call_order:'+str(p['call_id']),pending is None and p['call_id']==len(calls)+1)
            pending=entry
        elif kind in ('RETURN','EXCEPTION'):
            check('call_pair:'+str(p['call_id']),pending is not None and all(p[k]==pending['payload'][k] for k in ('case','call_id','label')))
            calls.append({'request':pending['raw'],'outcome':r,'outcome_kind':kind})
            pending=None
        elif kind=='CASE_EVIDENCE':
            check('case_return_before_assert:'+p['case'],pending is None and all(type(v) is bool and v for _,v in p['value']['checks']))
            ev[p['case']]=p['value'];raw_ev[p['case']]=entry
        elif kind=='CASE_RESULT':
            check('case_assert_after_retention:'+p['case'],p['case'] in ev and p['passed'] is True)
            case_order.append(p['case'])
    check('all_fixed_calls_and_cases',pending is None and len(calls)==21 and tuple(case_order)==IDS and len(ev)==16)
    returned={c['request']['payload']['label']:decode(c['outcome']['payload'])['value'] for c in calls if c['outcome_kind']=='RETURN'}
    errors={c['request']['payload']['label']:decode(c['outcome']['payload']) for c in calls if c['outcome_kind']=='EXCEPTION'}

    # Six independently computed reference results are contained in CASE_EVIDENCE,
    # not six additional top-level RETURN records. Preserve the exact projection.
    ref_locations=(('K01',('a',)),('K01',('b',)),('D02',()),('C01',('mixture',)),('F01',('vertices',)),('F02',('vertices',)))
    references=[]
    for case,route in ref_locations:
        raw_value=raw_ev[case]['raw']['payload']['value']['independent_reference']
        for key in route:raw_value=raw_value[key]
        references.append({'case':case,'case_record_seq':raw_ev[case]['raw']['seq'],
            'original_line_sha256':raw_ev[case]['line_sha256'],
            'projection':['payload','value','independent_reference',*route],'value':raw_value})

    # Independent arithmetic on saved outputs and explicit closed-form identities.
    math_rows=[]
    def math_check(case,name,value,expected):
        check('saved_rational:'+case+':'+name,value==expected)
        math_rows.append({'case':case,'name':name,'saved':value,'independent':expected})
    for label,dx in (('a',Q(2)),('b',Q(4))):
        s=returned['population.'+label];r=ev['K01']['independent_reference'][label]
        p,q=Q(3,4),Q(1,4)
        math_check('K01',label+'.P',s['P'],{'a':q,'b':p})
        math_check('K01',label+'.C',s['covariance'],p*q*dx*dx)
        math_check('K01',label+'.a',s['a'],{'a':-p*q*dx,'b':p*q*dx})
        math_check('K01',label+'.Z',r['z'],1/dx)
        math_check('K01',label+'.mean_y',r['mean_utility'],p)
        math_check('K01',label+'.reference_C',r['covariance'],s['covariance'])
    collapsed=returned['population.collapsed_class']
    math_check('K02','P_a_C',(collapsed['P'],collapsed['a'],collapsed['covariance']),({'same':Q(1)},{'same':Q()},Q(3,4)))
    h=returned['c0_defect.nonzero']
    math_check('H01','total_bound',h['conditional_upper'],Q(1,1000)+Q(20,21)*(Q(27,80)+Q(27,64)))
    math_check('H01','named_value',h['conditional_upper'],Q(10139,14000))
    math_check('H01','whole_box_margins',h['whole_box_margins'],(Q(4)-Q(27,40),Q(2)-Q(27,40)))
    math_check('H01','Z_defect',h['z_upper'],Q(27,20)*Q(1,2)/2+Q(27,20)*2/2)
    math_check('H02','conservative_equality',returned['box_margin.equality'],Q(27,160)*4-Q(27,40))
    math_check('H02','stronger_positive_numerator',ev['H02']['independent_reference']['alternative_numerator_lower'],Q(27,160)-Q(1,8))
    math_check('D01','early_emit',returned['depth2.emit']['root_upper'],Q(1))
    d=returned['depth2.two_continuations'];r=ev['D02']['independent_reference']
    math_check('D02','first_exact_root',r['first'],Q(1,10)/Q(21,20))
    math_check('D02','second_exact_root',r['second'],Q(1,10)/Q(21,20)**2)
    math_check('D02','depth2_enclosure',d['root_upper'],Q(40,441))
    c=ev['C01']['independent_reference']['mixture']
    math_check('C01','reference_moment',c['reference'],Q(1,2)*Q(1,4)+Q(1,2))
    math_check('C01','actual_moment',c['actual'],Q(2,5)*Q(3,10)+Q(3,5)*Q(21,20))
    math_check('C01','actual_difference',c['difference'],Q(1,8))
    math_check('C01','moment_bound',returned['external_moment.zero_fee']['conditional_upper'],Q(1,20)+(Q(21,20)-Q(1,4))*Q(1,10))
    math_check('C01','CE_bound',returned['ce_error.positive_lower'],Q(13,100)/(4*Q(5,8)))
    c=returned['regret.risk_margin']
    math_check('C02','risk_E_2E_regret',(c['abstract_ce_margin'],c['true_comparator_ce_margin'],c['common_robust_class_regret']),(Q(1,200),Q(1,100),Q(21,1000)))
    for label,want in (('reserve.boundary_pass',True),('reserve.worst_branch_refusal',False),('reserve.two_E_comparator',True),('reserve.one_E_excluded',False)):
        math_check('W01' if 'comparator' not in label and 'excluded' not in label else 'W02',label,returned[label]['covered_by_supplied_bounds'],want)
    for case,moments in (('F01',(Q(1),Q(7),Q(13))),('F02',(Q(1),Q(13),Q(13)))):
        saved_refs=ev[case]['independent_reference']['vertices']
        vals=[]
        for i,row in enumerate(saved_refs['vertices']):
            pi=tuple(Q(7,8) if j==i else Q(1,16) for j in range(3))
            moment=sum((pi[j]*moments[j] for j in range(3)),Q())
            math_check(case,'vertex_pi_'+str(i),row['pi'],pi)
            math_check(case,'vertex_moment_'+str(i),row['moment'],moment)
            vals.append(moment)
        math_check(case,'minimum',saved_refs['minimum_moment'],min(vals))
    f01=next(decode(c['outcome']['payload'])['value'] for c in calls if c['request']['payload']['case']=='F01' and c['outcome_kind']=='RETURN')
    f02=next(decode(c['outcome']['payload'])['value'] for c in calls if c['request']['payload']['case']=='F02' and c['outcome_kind']=='RETURN')
    math_check('F01','gap_ratio',f01['gap_log_argument'],Q(17,8))
    math_check('F01','span_bound_ratio',f01['span_bound_log_argument'],Q(5,2))
    math_check('F02','tight_span',f02['gap_log_argument'],Q(5,2))
    check('strict_floor_wrong_constant_counterexample',Q(17,8)>Q(8,7) and Q(5,2)>Q(8,7) and Q(7,8)+Q(5,8)>Q(8,7))
    expected_errors={'c0_defect.equality_refusal':'ValueError','population.zero_mass':'ValueError','population.zero_rank':'ValueError','population.bool_mass':'TypeError','population.bit_cap':'ValueError'}
    check('all_five_original_refusals',set(errors)==set(expected_errors) and all(errors[k]['type']==v for k,v in expected_errors.items()))
    for key in ('quotient_error_bounds','floor_contract','independent_reference','qualification_cases','retention'):
        check('no_candidate_import:'+key,key not in sys.modules)

    case_projection=save('SIXTEEN_CASE_EVIDENCE.original.json',[{'original_record':raw_ev[c]['raw'],'original_line_sha256':raw_ev[c]['line_sha256']} for c in IDS])
    ref_projection=save('SIX_REFERENCE_RETURNS.original.json',references)
    call_projection=save('ALL_CALL_REQUEST_OUTCOMES.original.json',calls)
    arithmetic=save('EXACT_SAVED_ARITHMETIC.json',{'schema':'ndu.quotient-pure16.saved-rational-audit.v1',
        'scope':'Only original returned values and explicit closed-form rational identities; no function replay.',
        'rows':math_rows,'pure_exp_or_log_calls':0,'new_scientific_calls':0})
    archive_report=save('ARCHIVE_VERIFICATION.json',{'archive':pin(HERE/'first_qualification_q1.original.zip'),
        'remote_file_info':info,'binary_read_full_EOF':True,'all_member_CRC_SHA_EOF':True,
        'members':members,'member_count':7,'root_archive_SHA':ZIP_SHA})
    original_index=save('ORIGINAL_INDEX.json',{'source_commit':COMMIT,'source_manifest_sha256':MF,
        'remote_root':REMOTE,'source_payloads':source_records,'source_originals':pin(originals/'SOURCE_ORIGINALS.json'),
        'normal_request':pin(HERE/'normal/OPERATOR_REQUEST.original.json'),
        'normal_start':pin(HERE/'normal/OPERATOR_START.original.json'),
        'normal_status_tool_original':pin(HERE/'normal/OBSERVATION_01_STATUS.tool-result.json'),
        'normal_logs_tool_original':pin(HERE/'normal/OBSERVATION_01_LOGS.tool-result.json'),
        'standalone_remote_readback':original_map,'archive_members':members})
    report=save('INDEPENDENT_ACTUAL_REVIEW.json',{
        'schema':'ndu.quotient-pure16.complete-actual-review.v1','passed':True,
        'source_commit':COMMIT,'source_manifest_sha256':MF,'normal_job':JOB,
        'normal_success_complete_durable':True,'normal_stdout_bytes':213,'normal_stderr_bytes':0,
        'normal_created_at_unix_ms':start['job']['created_unix_ms'],
        'normal_terminal_at_unix_ms':status['at_unix_ms'],
        'science_phase_elapsed_ns':process['elapsed_ns'],'RESULT':pin(originals/'RESULT.json'),
        'PROCESS':pin(originals/'PROCESS.json'),'journal':summary,'actual_counts':result['counts'],
        'six_reference_returns_scope':'Six source reference invocations preserved inside 16 CASE_EVIDENCE records; not six additional top-level RETURN events.',
        'checks':checks,'read_only_checks':len(checks),'exact_saved_arithmetic':arithmetic,
        'six_reference_projection':ref_projection,'sixteen_case_projection':case_projection,
        'all_request_outcome_projection':call_projection,'archive':archive_report,
        'original_index':original_index,'new_candidate_imports_or_replay':0,
        'new_model_native_codec_target_FD_VJP':0,'new_h_process_start_calls':0,
        'scientific_scope':'Fixed finite Fraction helper qualification; no natural-state quotient, learned8 full NDU, measured tariff or deployment theorem certified.'})
    print(json.dumps({'report':report,'archive':pin(HERE/'first_qualification_q1.original.zip'),
                      'cases':16,'journal_records':92,'original_reference_results':6,'new_science':0},sort_keys=True))

if __name__=='__main__':main()
