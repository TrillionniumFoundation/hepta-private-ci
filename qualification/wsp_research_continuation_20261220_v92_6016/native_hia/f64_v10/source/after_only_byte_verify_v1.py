"""After-only complete-byte and actual-cost verification. No HIA/Actor/owner invocation."""
from pathlib import Path,PurePosixPath
import hashlib,json,os,resource,stat,struct,time,zipfile
ROOT=Path('/home/qian-qi/.local/share/hepta-research/wsp601614-target012-f64-whole-v10-native-v1')
ARCHIVE=ROOT/'RETAINED_WHOLE_LIFECYCLE_EVIDENCE_V1.private.zip'
REPORT=ROOT/'AFTER_ONLY_BYTE_VERIFICATION_V1.json'
ARCHIVE_SHA='8a693d2a273b62cb081e83b5bc144b58b5462ff0d94708c02386d5763becbd8f'
RESULT_SHA='a828a9bd633246a2a48c4396a2d19cf835396710d3f12de8f22c00af3c3bc482'
PROTOCOL_SHA='22aca5c92d83329bfff9aed6720ccf15301c5601b59d9cec6c7f7e4f4fe0a1ab'
START=time.monotonic()
def need(ok,why):
    if not ok:raise RuntimeError(why)
def budget():
    need(time.monotonic()-START<25 and time.process_time()<9,'bounded after-only verification')
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def wire(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def read_regular(path):
    s=path.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=16<<20,'fixed regular input')
    raw=path.read_bytes();need(len(raw)==s.st_size,'complete fixed input');return raw
def create(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(path.read_bytes()==raw,'whole report readback')
need(not REPORT.exists(),'create-only report')
archive_raw=read_regular(ARCHIVE)
need(pin(archive_raw)=={'bytes':1140918,'sha256':ARCHIVE_SHA},'original complete archive')
with zipfile.ZipFile(ARCHIVE) as z:
    names=z.namelist()
    need(len(names)==len(set(names))==98 and z.testzip() is None,'complete archive and CRC')
    manifest=json.loads(z.read('EXPORT_MANIFEST.json'));records=manifest['records']
    need(manifest['original_count']==len(records)==97 and manifest['original_bytes']==2720203,'original namespace extent')
    need({r['path'] for r in records}|{'EXPORT_MANIFEST.json'}==set(names),'exact archive namespace')
    data={}
    for r in records:
        budget();name=r['path'];path=PurePosixPath(name)
        need(not path.is_absolute() and '..' not in path.parts and str(path)==name,'bounded relative name')
        raw=z.read(name)
        need(pin(raw)=={k:r[k] for k in ('bytes','sha256')},'original complete member')
        data[name]=raw
need(pin(data['RESULT.json'])=={'bytes':3763,'sha256':RESULT_SHA},'same original native result')
result=json.loads(data['RESULT.json'])
need(result['completed'] and result['parameter_lifecycle_attempts']==1 and result['parameter_native_calls']==2,'one original complete two-page transaction')
need(not result['quality_qualified'] and not result['fresh_runtime_equivalence_attested'] and not result['production_applied'],'mechanism-only scope')
need(result['model_calls']==result['training_calls']==result['fresh_Actor_calls']==0,'no model or training')
protocol_raw=read_regular(ROOT/'PROTOCOL.json')
need(pin(protocol_raw)=={'bytes':16104,'sha256':PROTOCOL_SHA} and result['protocol']==pin(protocol_raw),'exact original protocol')
protocol=json.loads(protocol_raw);scope=protocol['container_scope']
parent=read_regular(ROOT/'retained/materials/confirmation_models/e6.json.gz')
candidate=read_regular(ROOT/'inputs/TARGET012_ORIGINAL.json.gz')
old_q=read_regular(ROOT/'inputs/PARENT_THETA147.f64le')
new_q=read_regular(ROOT/'inputs/TARGET012_THETA147.f64le')
need(pin(parent)=={'bytes':172222,'sha256':'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'},'original whole E6')
need(pin(candidate)=={'bytes':162026,'sha256':'979cd9504a2a403534e9262c1bfb0c105a71fa9a801a7203d488a8b6745f4b93'},'original whole target012')
need(pin(old_q)=={'bytes':1176,'sha256':'1683cd02a039d9d16d714418496a2aa9c5694cef270740bef3df2b49da54d38d'},'original Q147 parent')
need(pin(new_q)=={'bytes':1176,'sha256':'211a6fadc5e491cd92c39bfd48ce649f7008414491bd69a8df6253a430b3a561'},'original Q147 candidate')
need(data['STAGED.json.gz']==candidate and data['RESTORED.json.gz']==parent,'exact whole forward and inverse checkpoint bytes')
need(data['STAGED_Q147.f64le']==new_q and data['RESTORED_Q147.f64le']==old_q,'exact retained native Q147 bytes')
old=struct.unpack('<147Q',old_q);new=struct.unpack('<147Q',new_q)
need(all((v>>52)&2047!=2047 for v in old+new),'all original F64 words finite')
edits=[[i,a,b] for i,(a,b) in enumerate(zip(old,new))]
need(hashlib.sha256(wire(edits)).hexdigest()==scope['write_set_sha256'],'one fixed whole write set')
by_sha={}
for r in records:by_sha.setdefault(r['sha256'],[]).append(r['path'])
def retained(artifact,extent):
    paths=by_sha.get(artifact['sha256'],[])
    need(bool(paths),'owner-retained original artifact bytes')
    raw=data[paths[0]]
    need(len(raw)==extent and all(data[p]==raw for p in paths),'whole retained artifact extent and equality')
    return raw,paths
receipts=json.loads(data['NATIVE_PAGE_RECEIPTS.json']);cost=json.loads(data['PARAMETER_COST.json'])
need(len(receipts)==len(cost['calls'])==2 and cost['status']=='complete' and cost['stage_key']==scope['stage_request_key'],'same original whole transaction cost owner')
need(cost['pages_charged']==cost['native_calls_charged']==2,'same cumulative two-page charge')
page_checks=[]
for sequence,(receipt,call) in enumerate(zip(receipts,cost['calls'])):
    budget();forward=sequence==0;current=old_q if forward else new_q;wanted=new_q if forward else old_q
    triples=edits if forward else [[i,b,a] for i,a,b in edits]
    expected=(struct.pack('<8Q',int.from_bytes(b'HPWORD49','little'),1,147,147,64,0,0,0)
              +current+current+b''.join(struct.pack('<3Q',*e) for e in triples))
    need(len(expected)==5944,'whole F64 input extent')
    need(call['sequence']==sequence and call['native_receipt']==receipt and call['outcome']=='complete' and call['actual_native_calls']==1,'exact original receipt and charge')
    need(call['operation']==scope['stage_request_key' if forward else 'inverse_request_key'],'same original forward/inverse keys')
    need(receipt['termination_confirmed'] and receipt['result']['status']=='returned' and receipt['result']['values']==[0],'actual native successful return')
    buffers=receipt['result']['buffers']
    need(len(buffers)==2 and [b['argument'] for b in buffers]==[0,1],'actual input/output captures')
    inp,inp_paths=retained(buffers[0]['artifact'],5944);out,out_paths=retained(buffers[1]['artifact'],1176)
    need(inp==expected and out==wanted,'all actual native input and output words equal frozen source')
    need(pin(inp)['sha256']==buffers[0]['sha256'] and pin(out)['sha256']==buffers[1]['sha256'],'full native capture identity')
    page_checks.append({'sequence':sequence,'phase':'forward' if forward else 'inverse','words':147,'input':pin(inp),'output':pin(out),'captured_input_paths':inp_paths,'captured_output_paths':out_paths})
initial=json.loads(data['PARENT_HEAD.json']);final=json.loads(data['FINAL_HEAD.json'])
need(final['generation']==0 and final['epoch']==2 and final['state']=='ready' and final['artifact']==initial['artifact'],'original active parent and generation')
need(final['reservation'] is None and final['pending_stage'] is None and final['candidate_artifact'] is None,'no pending stage or adoption')
lease=json.loads(data['CODE_LEASE.json']);release=json.loads(data['LEASE_RELEASE.json'])
need(hashlib.sha256(wire(lease)).hexdigest()==cost['lease_sha256'] and release['released'] and release['artifact_retained'] and lease['generation']==release['generation'],'same original code lease and normal release')
observations=json.loads(data['ADMISSION_MEASUREMENTS.json'])
need(observations['planned_workload_complete'],'normal code admission completed')
admission={}
for group in ('native_runs','reference_runs'):
    counts=[]
    for arm in ('baseline','candidate'):
        item=observations[group][arm]
        if group=='native_runs':item=item['normal']
        need(item['status']=='returned' and item['termination_confirmed'] and item['returncode']==0,'actual admission completion')
        report=item['report']
        need(report['complete'] and report['completed_cases']==1 and report['observations'][0]['values']==[0],'one actual admission case per arm')
        counts.append(report.get('measured_calls',report['completed_cases']))
    admission[group]=counts
need(admission=={'native_runs':[1,1],'reference_runs':[1,1]},'separate actual2native/2VM code admission')
need(result['original_center_gate']['passed'] and result['original_center_gate']['center_sha256']==pin(old_q)['sha256'],'retained original E6 center gate')
need(data['RESULT.json']==read_regular(ROOT/'run/RESULT.json'),'original lifecycle unchanged')
budget()
report={'schema':'target012-F64-original-evidence-byte-verification-v1','completed':True,
        'archive':pin(archive_raw),'original_files':97,'original_bytes':2720203,
        'original_result':pin(data['RESULT.json']),'full_parent':pin(parent),'full_candidate':pin(candidate),'full_inverse':pin(data['RESTORED.json.gz']),
        'all147_native_words_match_frozen_forward_and_inverse':True,'whole_checkpoint_bytes_equal_frozen_originals':True,
        'native_page_byte_checks':page_checks,'actual_normal_admission':admission,
        'actual_parameter_native_calls':2,'actual_total_native_calls_including_admission':4,'actual_total_VM_cases':2,
        'same_code_lease_released':True,'active_parent_unchanged':True,'generation':0,'epoch':2,
        'cost_ledger':pin(data['PARAMETER_COST.json']),'admission_cost_ledger':pin(data['ADMISSION_FULL_COST_LEDGER.json']),
        'native_page_child_cpu_ns':sum(r['child_cpu_ns'] for r in receipts),'native_page_wall_ns':sum(r['wall_ns'] for r in receipts),
        'host_transaction_cpu_ns':cost['host_spent_ns'],'native_cpu_cap_charged_ns':cost['native_cpu_charged_ns'],
        'verifier_source':pin(read_regular(Path(__file__))),'exporter_source':pin(read_regular(ROOT/'export_retained_evidence_v1.recovered.py')),
        'new_hia_native_model_owner_or_science_calls':0,'quality_qualified':False,'fresh_runtime_equivalence_attested':False,'production_applied':False,
        'scope':'after-only verification of retained original bytes and costs; no new admission or quality decision'}
create(REPORT,wire(report)+b'\n')
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({'completed':True,'report':{'path':str(REPORT),**pin(read_regular(REPORT))},'source':report['verifier_source'],'exporter_source':report['exporter_source'],'all_native_parameter_words_checked':294,'actual_native_calls_including_admission':4,'actual_VM_cases':2,'new_hia_native_model_owner_or_science_calls':0},sort_keys=True))
