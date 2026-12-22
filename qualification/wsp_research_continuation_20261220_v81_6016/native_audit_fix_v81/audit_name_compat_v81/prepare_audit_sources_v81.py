"""Freeze a three-name audit compatibility overlay; no runtime or test calls."""
from pathlib import Path
import difflib,hashlib,json

ROOT=Path(__file__).resolve().parent
PRIOR=ROOT.parent
ORIGINAL=PRIOR/'analytic_lifecycle_v80/actual_retention/retained/compiled_source/src/mcp/runtime'

def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def save(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
def replace_once(s,a,b):
    assert s.count(a)==1
    return s.replace(a,b)

raw=(ORIGINAL/'request_audit.rs').read_bytes()
assert sha(raw)=='aa321326aec60dd3c1e56246c7c01b7e4e394202355c08e2b44de42b40f8bd10'
assert raw==(PRIOR/'analytic_lifecycle_v80/audit_guard_diagnosis/request_audit.rs').read_bytes()
save(ROOT/'primary/request_audit.rs',raw)
old=raw.decode()
before='''fn valid_tool(value: &str) -> bool {
\t!value.is_empty()
\t\t&& value.len() <= 64
\t\t&& value
\t\t\t.bytes()
\t\t\t.all(|byte| byte.is_ascii_lowercase() || byte == b'_')
}'''
after='''fn valid_tool(value: &str) -> bool {
\t!value.is_empty()
\t\t&& value.len() <= 64
\t\t&& (value
\t\t\t.bytes()
\t\t\t.all(|byte| byte.is_ascii_lowercase() || byte == b'_')
\t\t\t// These registered canonical names are the only digit-bearing additions.
\t\t\t// Admission and retained-record reads share this exact grammar.
\t\t\t|| matches!(
\t\t\t\tvalue,
\t\t\t\t"weight_cohort3072_patch_v1"
\t\t\t\t\t| "weight_cohort3072_restore_v1"
\t\t\t\t\t| "weight_cohort3072_status_v1"
\t\t\t))
}'''
candidate=replace_once(old,before,after)
candidate+='\n#[cfg(all(test, unix))]\n#[path = "request_audit_cohort3072_name_tests.rs"]\nmod cohort3072_name_compat_tests;\n'
save(ROOT/'candidate/request_audit.rs',candidate.encode())
save(ROOT/'REQUEST_AUDIT_FROM_588F31.diff',''.join(difflib.unified_diff(old.splitlines(True),candidate.splitlines(True),fromfile='588f31/src/mcp/runtime/request_audit.rs',tofile='v81/src/mcp/runtime/request_audit.rs')).encode())
batch=(ROOT/'primary/request_audit_batch.rs').read_bytes()
assert sha(batch)=='b417b69b208841d491d5efee3c7d0a372acb15a169743f2442251a80b6d11530'
assert batch==(ORIGINAL/'request_audit_batch.rs').read_bytes()
new_batch=batch+b'\n#[cfg(all(test, unix))]\n#[path = "request_audit_cohort3072_batch_name_tests.rs"]\nmod cohort3072_name_compat_tests;\n'
save(ROOT/'candidate/request_audit_batch.rs',new_batch)
save(ROOT/'REQUEST_AUDIT_BATCH_FROM_588F31.diff',''.join(difflib.unified_diff(batch.decode().splitlines(True),new_batch.decode().splitlines(True),fromfile='588f31/src/mcp/runtime/request_audit_batch.rs',tofile='v81/src/mcp/runtime/request_audit_batch.rs')).encode())
files=[]
for p in sorted((ROOT/'candidate').glob('*.rs')):
    b=p.read_bytes();files.append({'path':str(p),'bytes':len(b),'sha256':sha(b)})
assert len(files)==4
save(ROOT/'SOURCE_CANDIDATE.json',enc({'schema':'hepta-audit-canonical-name-compatibility.v81','base_commit':'588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1',
    'runtime_behavior_change':'shared valid_tool adds exactly the three already registered cohort3072 v1 names; all other runtime functions unchanged',
    'tests':'six focused serial/coordinator metadata lifecycle cases; no parameter handler dispatch or fault/crash injection',
    'old_ten_cohort_overlays_unchanged':True,'installed_writes':0,'new_builds':0,'runtime_launches':0,'native_calls':0,'files':files}))
print(json.dumps({'files':files,'new_builds':0,'runtime_launches':0,'native_calls':0},sort_keys=True))
