"""Read saved JSON/NPY bytes only; never import the tested modules or NumPy."""
from pathlib import Path
import ast,hashlib,json,math,struct,zipfile

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'actual';E=OUT/'expanded'
checks=[]
def check(label,value):
    checks.append({'label':label,'passed':bool(value)})
    if not value:raise ValueError(label)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def load(p):return json.loads(p.read_bytes())
def save(p,x):
    with p.open('xb') as f:f.write((json.dumps(x,sort_keys=True,indent=2)+'\n').encode())
def unpack(x):
    if not isinstance(x,dict):return x
    if set(x)=={'dict_items'}:return {unpack(k):unpack(v) for k,v in x['dict_items']}
    if set(x)=={'tuple'}:return tuple(unpack(v) for v in x['tuple'])
    if set(x)=={'list'}:return [unpack(v) for v in x['list']]
    return {k:unpack(v) for k,v in x.items()}

raw_bytes_seen=0;npy_seen=0
def bytes_walk(x):
    global raw_bytes_seen,npy_seen
    if isinstance(x,list):
        for v in x:bytes_walk(v)
    elif isinstance(x,dict):
        if set(x)=={'bytes_hex','bytes','sha256'}:
            raw=bytes.fromhex(x['bytes_hex']);raw_bytes_seen+=1
            check('complete saved bytes '+str(raw_bytes_seen),pin(raw)=={k:x[k] for k in ('bytes','sha256')})
        if 'npy_original' in x:
            b=bytes.fromhex(x['npy_original']['bytes_hex']);npy_seen+=1
            check('NPY magic '+str(npy_seen),b[:8]==b'\x93NUMPY\x01\x00')
            n=struct.unpack('<H',b[8:10])[0];h=ast.literal_eval(b[10:10+n].decode('latin1'))
            check('NPY full shape body '+str(npy_seen),set(h)=={'descr','fortran_order','shape'} and h['descr']=='<f8'
                and type(h['fortran_order']) is bool and type(h['shape']) is tuple
                and len(b)==10+n+8*math.prod(h['shape']))
            check('returned array writeability metadata '+str(npy_seen),type(x['writeable']) is bool)
        for v in x.values():bytes_walk(v)

archive=OUT/'first_qualification_v1.original.zip'
check('whole archive original',pin(archive.read_bytes())=={'bytes':175264,'sha256':'a06c46444423aa2e08b2515b543fe43b28684edd90c7f29515786fc0d00a1f19'})
fm=load(E/'FILE_MANIFEST.json')
with zipfile.ZipFile(archive) as z:
    check('15 complete members',len(z.infolist())==15 and len(set(z.namelist()))==15 and set(z.namelist())==set(fm['files'])|{'FILE_MANIFEST.json'})
    for name,p in fm['files'].items():
        b=z.read(name);check('SHA/CRC/EOF member '+name,pin(b)==p and b==(E/name).read_bytes())
check('no inventory errors',fm['inventory_errors']==[])

normals={}
for key in ('STATUS','LOGS'):
    tool=load(ROOT/'controls'/('NORMAL_'+key+'.tool.json'))
    text=next(c['text'] for c in tool['content'] if c['type']=='text')
    with (OUT/('NORMAL_'+key+'.original.json')).open('xb') as f:f.write(text.encode())
    normals[key]=json.loads(text)
s=normals['STATUS'];l=normals['LOGS'];job='1a2b64c1f21-d253-3b20b'
check('normal original completed',s['job_id']==l['job_id']==job and s['state']=='succeeded' and s['exit_code']==0
    and s['output_complete'] and s['output_durable'] and not s['timed_out'] and not s['cancelled'])
for k in ('stdout','stderr'):
    r=l[k];raw=bytes.fromhex(r['bytes_hex'])
    check('full normal '+k,r['offset']==0 and r['eof'] and r['next_offset']==r['size']==len(raw)
        and raw==r['text'].encode() and s['log_bytes'][k]=={'seen':len(raw),'stored':len(raw)}
        and s['log_synced'][k] and not s['log_truncated'][k] and s['log_errors'][k] is None)
    with (OUT/(k+'.original')).open('xb') as f:f.write(raw)
check('182/0 streams',l['stdout']['size']==182 and l['stderr']['size']==0)
check('first start transport timeout retained',load(ROOT/'controls/NORMAL_START.tool.json')['isError'] is True)
req=load(ROOT/'controls/NORMAL_REQUEST.json')
check('unique original request',req['idempotency_key']=='ndu-t-readback-memory-pure5-29c21622-20261226-v1'
    and req['host']=='rog' and req['timeout_seconds']==120 and req['memory_max_bytes']==2<<30 and req['cpu_quota_percent']==100)

result=load(E/'RESULT.json');process=load(E/'PROCESS.json');receipt=load(OUT/'RECEIPT.json')
check('five completed and no new science',result['passed'] and result['actual_case_count']==5
    and result['observations']=={'requested':29,'returned':12,'raised':17}
    and result['forbidden_import_attempts']==[] and result['new_model_LP_native_codec_target_calls']==0
    and result['new_scientific_job'] is False and result['model_producer_success_not_claimed'] is True)
check('whole actual closure',process['passed_before_archive'] and process['error'] is None and process['finalization_errors']==[]
    and process['completed_cases']==5 and receipt['passed'] and receipt['error'] is None
    and receipt['finalization_errors']==[] and receipt['archive']['preservation_passed']
    and receipt['archive']['full_member_sha_and_eof_crc_checked'] and receipt['archive']['verification']['members']==15)
check('fixed resources observed',process['max_rss_kib']<2*1024*1024 and process['wall_seconds']<100
    and process['user_cpu_seconds']+process['system_cpu_seconds']<90)
before=load(E/'ENVIRONMENT_BEFORE.json');after=load(E/'ENVIRONMENT_AFTER.json')
check('actual job and environment',before['job_id']==job and before['affinity']==[0]
    and before['limits']['RLIMIT_AS']==[2<<30]*2 and before['limits']['RLIMIT_CPU']==[90,90]
    and after==before['dependency_files'])
check('complete original packet', (E/'SOURCE_PACKET.original.json').read_bytes()==(ROOT/'SOURCE_PACKET.json').read_bytes())
packet=load(ROOT/'SOURCE_PACKET.json');sf=load(ROOT/'source/SOURCE_MANIFEST.json')
check('source manifest pin',pin((ROOT/'source/SOURCE_MANIFEST.json').read_bytes())==packet['source_manifest'])
for n,p in sf['files'].items():check('source bytes '+n,pin((ROOT/'source'/n).read_bytes())==p and packet['files']['source/'+n].encode()==(ROOT/'source'/n).read_bytes())
check('source after all original',load(E/'SOURCE_AFTER.json')=={'files':sf['files'],'unchanged':True})
check('exact requested packet',req['stdin'].encode()==(ROOT/'SOURCE_PACKET.json').read_bytes())

cases={}
for i,r in enumerate(result['cases'],1):
    name='M%02d'%i;cases[name]=r['complete_return']
    check('complete original case '+name,r['case']==name and cases[name]==load(E/name/'CASE_RETURN.json') and cases[name]['passed'])
check('M01 full shared immutable content',cases['M01']['closed']['cache_hits']==4 and cases['M01']['closed']['unique_contents']==2
    and all(r['same_object'] and r['write_rejection']['type']=='ValueError' for r in cases['M01']['variants']))
check('M02 six corrupt inputs unpublished',len(cases['M02']['rejections'])==6 and cases['M02']['closed']['unique_contents']==0)
check('M03 closed rejects restore',cases['M03']['existing_view_stays_valid_and_immutable'] and cases['M03']['live_model_restore_rejected_before_import']['type']=='TypeError')
check('M04 original complete types',len(cases['M04']['rejections'])==6 and cases['M04']['complete']['complete_ordered_typed_words']
    and cases['M04']['complete']['memoized_pair_hits']==1 and cases['M04']['complete']['original_model_seal_recomputed'] is False)
c=cases['M05'];check('M05 first error not replaced',c['first_failure']['type']=='ValueError'
    and c['first_failure']['message']=='Original array raw words differ' and any('Additional reader close failure' in n for n in c['first_failure']['notes'])
    and c['iterator_closed'] and c['fixture_overrides_restored'] and not c['producer_success_claimed']
    and not c['scientific_count_or_whole_journal_qualification_claimed'])
for name,c in cases.items():
    states=[c['closed']] if 'closed' in c else c.get('cache_states',[])
    for j,a in enumerate(states):check(name+' released cache '+str(j),a['closed'] and a['held_entries']==a['held_NPY_bytes']==0
        and a['every_appearance_hash_and_declaration_checked'] and a['backing_storage_is_original_immutable_bytes'])

observations=[json.loads(line) for line in (E/'OBSERVATIONS.jsonl').read_bytes().splitlines()]
check('59 complete original observations',len(observations)==59 and [r['sequence'] for r in observations]==list(range(1,60)))
counts={k:{'request':0,'returned':0,'raised':0} for k in cases};pending=None;labels=[]
for r in observations:
    bytes_walk(r['value']);v=unpack(r['value']);kind=r['kind']
    if kind=='M05 cleanup observation':
        check('explicit cleanup observation retained',pending is None and v['iterator_closed'] and v['cache_states']==cases['M05']['cache_states']);continue
    label=v['label'];case=label[:3];check('declared observed case',case in counts and kind in counts[case]);counts[case][kind]+=1
    if kind=='request':check('request before helper',pending is None);pending=label;labels.append(label)
    else:check('returned or raised before inspection',pending==label);pending=None
check('no unpaired helper',pending is None and len(set(labels))==29)
expected={'M01':[10,8,2],'M02':[7,1,6],'M03':[4,2,2],'M04':[7,1,6],'M05':[1,0,1]}
check('independent all29/12/17 ledger',all([counts[k][t] for t in ('request','returned','raised')]==v for k,v in expected.items()))
summary={'schema':'ndu.T.pure-memory-saved-original-review.v1','passed':True,'checks':len(checks),'normal_job':job,
    'case_count':5,'observations':59,'calls':{'requested':29,'returned':12,'raised':17},'case_counts':counts,
    'complete_saved_bytes_objects_verified':raw_bytes_seen,'saved_NPY_payloads_parsed_stdlib':npy_seen,
    'all_archive_members_SHA_CRC_EOF':15,'process':process,'archive':pin(archive.read_bytes()),
    'candidate_imports_here':0,'new_fixtures_or_scientific_calls_here':0,
    'scope':'Five small synthetic memory cases only; does not certify the complete T producer stays within its2GiB/180s budgets.',
    'original_start_timeout_retained':True,'original_job_only_no_restart':True}
save(OUT/'INDEPENDENT_CHECKS.json',checks);save(OUT/'INDEPENDENT_REVIEW.json',summary)
print(json.dumps(summary,sort_keys=True))
