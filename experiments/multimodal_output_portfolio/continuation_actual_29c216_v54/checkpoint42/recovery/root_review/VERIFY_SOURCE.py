"""Whole-source metadata admission; does not import or call the recovery."""
import ast, base64, hashlib, json, zipfile
from pathlib import Path
B=Path('/workspace/library-files/hepta_private_ci_29c21622_work')
P=B/'repo_audit/dual_volume_legacy_copy_recovery_v1'
D=B/'ndu_root/legacy_copy_recovery_source_review_v1'
def pin(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def obj(p): return json.loads(p.read_bytes())
s=P/'source_package'; d=P/'delivery'; h=obj(d/'HANDOFF.json'); mf=(s/'SOURCE_MANIFEST.json').read_bytes(); m=json.loads(mf)
assert pin(mf)==h['source_manifest'] and pin(mf)['sha256']=='7dd97f8ab3d178a11e021617e3ed4e95f561ee3d830d12bf1c414ef11102683a'
expected=dict(m['files'],**{'SOURCE_MANIFEST.json':pin(mf)})
assert len(expected)==34 and {str(p.relative_to(s)) for p in s.rglob('*') if p.is_file()}==set(expected)
py=[]
for name,wanted in expected.items():
    raw=(s/name).read_bytes(); assert pin(raw)==wanted
    if name.endswith('.py'): ast.parse(raw,filename=name); py.append(name)
for name,pinned in [('SOURCE_ORIGINALS.zip',h['source_archive'])]:
    assert pin((d/name).read_bytes())==pinned
    with zipfile.ZipFile(d/name) as z:
        assert len(z.namelist())==len(expected) and set(z.namelist())==set(expected)
        for name,wanted in expected.items(): assert pin(z.read(name))==wanted
raw=(d/'NORMAL_RECOVER_REQUEST.json').read_bytes(); assert pin(raw)=={k:h['formal_normal'][k] for k in ('bytes','sha256')}
n=json.loads(raw); packet_raw=n['stdin'].encode(); packet=json.loads(packet_raw)
assert packet_raw==(d/'RECOVERY_PACKET.original.json').read_bytes() and pin(packet_raw)=={k:h['exact_stdin'][k] for k in ('bytes','sha256')}
assert base64.b64decode(packet['source_b64'],validate=True)==(s/'RECOVER_LEGACY.py').read_bytes()
assert packet['contract_utf8'].encode()==(s/'CONTRACT.json').read_bytes()
contract=obj(s/'CONTRACT.json')
assert set(packet['history'])==set(contract['history'])
for name,wanted in contract['history'].items():
    raw=packet['history'][name].encode(); assert raw==(s/'provenance'/name).read_bytes() and pin(raw)==wanted
assert n=={'host':'desktop','executable':'/usr/bin/python3','args':['-I','-S','-B','-u','-c',(s/'BOOTSTRAP.py').read_text()], 'cwd':'/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-forward-dual-volume-29c21622-v1','env':{},'stdin':packet_raw.decode(),'idempotency_key':contract['key'],'timeout_seconds':270,'memory_max_bytes':1073741824,'cpu_quota_percent':100,'nice':15}
assert len(py)==4 and contract['actual'] is None and contract['root_execution_approval'] is None
admission={'passed':True,'source_manifest':pin(mf),'whole_source_members':34,'AST_only':4,'full_active_review':['RECOVER_LEGACY.py','BOOTSTRAP.py','CONTRACT.json','INVARIANTS_ZH.md','README_ZH.md'],'formal_normal':pin((d/'NORMAL_RECOVER_REQUEST.json').read_bytes()),'complete_stdin':pin(packet_raw),'dispatch_authorized':True,'scope':'One fixed metadata recovery, source-only qualification, no science or resource gate change','actual':None}
(D/'ROOT_SOURCE_ADMISSION.json').write_text(json.dumps(admission,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(admission,ensure_ascii=False))
