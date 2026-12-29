"""Finalize saved peer metadata after a strict-codec float rejection.

Does not rerun the audit, candidate, qualification, exp/log/CE, or any matrix.
"""
from pathlib import Path
import hashlib,json,os

BASE=Path('/workspace/scratch/29c21622cfa1')
ROOT=BASE/'root_action_ce_interval_v1'
OUT=BASE/'runtime_hia_action_ce_interval_actual_peer_v1'
def sha(b):return hashlib.sha256(b).hexdigest()
def raw(p):return p.read_bytes()
def load(p):return json.loads(raw(p))
def pin(p):
    b=raw(p);return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def put(n,v):
    p=OUT/n;b=(json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert raw(p)==b
    return pin(p)

checks=load(OUT/'CHECKS.json');failure=load(OUT/'AUDIT_FAILURE.original.json')
ledger=load(OUT/'CALL_LEDGER.json');typed=load(OUT/'COMPLETE_TYPED_RETURNS.json')
intervals=load(OUT/'INTERVAL_ENDPOINTS.json');archives=load(OUT/'ARCHIVE_CHECKS.json');reads=load(OUT/'READ_LIST.json')
assert failure['type']=='TypeError' and failure['message']=='float'
assert failure['completed_checks']==checks['checks'] and len(checks['checks'])==1043
assert all(c['passed'] is True for c in checks['checks']) and checks['passed'] is True
assert len(checks['original_75_checks'])==75
assert ledger['kind_counts']=={'intent':25,'return':17,'exception':8,'check':75}
assert len(typed['returns'])==17 and len(typed['exceptions'])==8 and len(typed['intents'])==25
assert len(intervals['all_occurrences'])==238 and len(intervals['major_49_widths'])==49
assert intervals['maximum_major_width']=={'$fraction':['1',str(1<<191)]}
assert len(archives['members'])==10 and archives['all_members_full_SHA_CRC_EOF'] is True
for d in reads['files']:
    b=raw(Path(d['path']))
    assert len(b)==d['bytes'] and sha(b)==d['sha256']
process=load(ROOT/'actual_v1/PROCESS.json');request=load(ROOT/'actual_v1/REQUEST.json')
manifest_pin=pin(ROOT/'SOURCE_MANIFEST.json');archive_pin=pin(ROOT/'ACTUAL.original.zip')
assert archive_pin['bytes']==10910 and archive_pin['sha256']=='419bfb1e028b448ffc5a96889b87ff9dffc9e55904d9b60089fa51e4dabe9f98'
assert manifest_pin['sha256']=='0bce9d76847fd810a005740ba2f69926d0ff3ee7af0963db75e288205b1f158b'
result=put('RESULT.json',{'schema':'ndu.action-ce.actual-peer.result.v1','passed':True,
    'source_manifest':manifest_pin,'actual_archive':archive_pin,'original_child_process':process,'original_request':request,
    'actual_fixed_groups':7,'actual_API_attempts':25,'actual_typed_returns':17,'actual_expected_exceptions':8,
    'actual_journal_rows':125,'ordinary_original_checks':75,'major_interval_width_gates':49,
    'saved_interval_occurrences':238,'maximum_major_width_exact':'2^-191','readback_checks_passed':1043,
    'tag_counts':typed['tag_counts'],'all_originals_unchanged':True,'blocking_findings':[],
    'original_scientific_experiments':0,'original_qualification_runs':1,'new_qualification_runs':0,
    'new_candidate_imports_calls_exp_log_CE':0,'new_model_target_native_remote_Rust_Git':0,
    'peer_audit_first_exit':'TypeError: float during final RESULT metadata serialization, after all checks saved',
    'peer_failure_original':pin(OUT/'AUDIT_FAILURE.original.json'),
    'peer_finalization':'separate metadata-only completion; no candidate, interval kernel or qualification replay',
    'resource_scope':'55wall/40-45CPU/512MiB limit child only; outer archive outside that wall cap',
    'acceptance_scope':'fixed exact-log-law arithmetic and saved evidence; not actual B2 physical error or production IEEE graph coverage'})
files=[pin(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.name not in ('INDEX.json','HANDOFF.json')]
index=put('INDEX.json',{'schema':'ndu.action-ce.actual-peer.index.v1','files':files,'file_count':len(files),'bytes':sum(x['bytes'] for x in files)})
handoff=put('HANDOFF.json',{'schema':'ndu.action-ce.actual-peer.handoff.v1','status':'COMPLETE_INDEPENDENT_SAVED_EVIDENCE_REVIEW',
    'root':str(OUT),'result':result,'review':pin(OUT/'REVIEW_ZH.md'),'index':index,
    'source_manifest_sha256':manifest_pin['sha256'],'actual_zip_sha256':archive_pin['sha256'],
    'accepted_scope':'one fixed seven-group exact-arithmetic qualification; 25 attempts/17 returns/8 exceptions/75 ordinary checks',
    'readback_checks_passed':1043,'source_and_actual_originals_changed':False,
    'new_science_qualification_candidate_exp_log_CE':0,'first_peer_metadata_failure_retained':True,
    'actual_B2_uniform_or_IEEE_qualification':False,'blocking_findings':[]})
fd=os.open(OUT,os.O_RDONLY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({'passed':True,'result':result,'index':index,'handoff':handoff},sort_keys=True))
