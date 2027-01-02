#!/usr/bin/env python3
"""Finite LOCAL source/manifest checks only; does not build, sign or contact HOST/phone."""
import ast,hashlib,json,types,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ARCHIVE=ROOT.parent/'parent032-exact-archive'
checks=[];refusals=[]
def need(value,label):
 if value is not True:raise AssertionError(label)
 checks.append(label)
def refuse(label,fn):
 try:fn()
 except (RuntimeError,ET.ParseError):refusals.append(label);return
 raise AssertionError('Unexpected acceptance: '+label)
def pin(p):
 b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def bodies(text):
 lines=text.splitlines(True);t=ast.parse(text)
 return {n.name:''.join(lines[n.lineno-1:n.end_lineno]) for n in t.body if isinstance(n,ast.FunctionDef)}
def assignments(text):
 out={}
 for n in ast.parse(text).body:
  if isinstance(n,ast.Assign):
   for t in n.targets:
    if isinstance(t,ast.Name):out[t.id]=ast.dump(n.value,include_attributes=False)
 return out
preparation=json.loads((ROOT/'SOURCE-PREPARATION.json').read_text())
need(preparation['stage']=='SOURCE_PREPARED_NOT_EXECUTED' and preparation['apk_built'] is False
     and preparation['apk_signed'] is False and preparation['phone_operations']==0,'source preparation does not claim APK execution')
for row in preparation['sources']+preparation['actual032_source_inputs']:
 need(pin(Path(row['path']))==row,'exact source '+Path(row['path']).name)

contract_path=ROOT/'source-r1/product033_contract.py'
q=types.ModuleType('local033_contract_checks');q.__file__=str(contract_path)
exec(compile(contract_path.read_bytes(),str(contract_path),'exec'),q.__dict__)
old_contract_path=ARCHIVE/'source/package/product032_contract.py'
old=types.ModuleType('local032_constant_checks');old.__file__=str(old_contract_path)
exec(compile(old_contract_path.read_bytes(),str(old_contract_path),'exec'),old.__dict__)
need(q.VERSION==568766033 and q.VERSION_NAME=='0.568766033.0-hcsn-local-bg'
     and q.BUILD032.name=='BUILD-RESULT.json'
     and q.frozen(q.SIGNED032)['sha256']=='7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905',
     '033 candidate is separately bound to actual032 parent')
need(q.TARGETS=={'org/trillionnium/hepta/background/PublicDormantRecentRead.class'} and q.ADDED==set()
     and len(old.CLASS_PINS)==15 and not q.TARGETS.intersection(old.CLASS_PINS),
     'one class delta cannot replace the fifteen032 lifecycle classes')
need(len(q.EXPECTED_METHODS)==1 and len(q.EXPECTED_METHODS[q.OWNER])==2
     and q.ADDED_METHOD.startswith('detectSelectedForScope('),'two exact old methods and one private helper declared')

manifest_path=ARCHIVE/'evidence/package/AndroidManifest.xml'
if not manifest_path.exists():
 candidates=[p for p in ARCHIVE.rglob('AndroidManifest.xml') if pin(p)['sha256']=='6ccfd242fe922372661c058ee78b8d9166822d676dd8bb0ceea9475f2b97e614']
 need(len(candidates)==1,'one exact parent manifest');manifest_path=candidates[0]
parent=manifest_path.read_bytes()
need(pin(manifest_path)['sha256']=='6ccfd242fe922372661c058ee78b8d9166822d676dd8bb0ceea9475f2b97e614','actual032 manifest pinned')
updated=q.updated_manifest(parent)
need(updated==parent.replace(b'android:versionCode="568766032"',b'android:versionCode="568766033"')
     .replace(b'android:versionName="0.568766032.0-hcsn-local-bg"',b'android:versionName="0.568766033.0-hcsn-local-bg"'),
     'only the two version literals change in the exact parent manifest')
refuse('wrong parent version code rejected',lambda:q.updated_manifest(parent.replace(b'568766032',b'568766031')))
refuse('wrong parent version name rejected',lambda:q.updated_manifest(parent.replace(b'0.568766032.0-hcsn-local-bg',b'0.568766032.0-unreviewed')))
refuse('duplicate version attribute rejected',lambda:q.updated_manifest(parent.replace(b'android:versionCode="568766032"',b'android:versionCode="568766032" android:versionCode="568766032"')))

for prefix in ('android:','http://schemas.android.com/apk/res/android:'):
 before=('A: '+prefix+'versionCode(0x0101021b)=568766032\nA: '+prefix+'versionName(0x0101021c)="0.568766032.0-hcsn-local-bg"\n').encode()
 after=before.replace(b'568766032',b'568766033')
 need(q.normalize_manifest_tree(before)==q.normalize_manifest_tree(after),'compiled manifest parser preserves '+prefix+' form')
refuse('compiled manifest missing version rejected',lambda:q.normalize_manifest_tree(b'A: android:versionCode(0x0101021b)=568766033\n'))

package=(ROOT/'source-r1/package033.py').read_text();old_package=(ARCHIVE/'source/package/package032.py').read_text()
def d8_block(s):return s[s.index("    dex_dir=run.root/'dex'"):s.index("    manifest_path=run.write('AndroidManifest.xml'")]
need(d8_block(package)==d8_block(old_package),'original D8 command, dependency exclusion and partition gate are byte-identical')
verify=(ROOT/'source-verifier-r1/verify_package033.py').read_text();old_verify=(ARCHIVE/'source/package/verify_package032.py').read_text()
need(bodies(verify)['check_commands']==bodies(old_verify)['check_commands'].replace('q.SIGNED031','q.SIGNED032'),
     'independent recorded-command validator only updates the exact parent APK reference')
need('json-20240313.jar' in package and 'json-20240313.jar' in verify
     and 'json-20240323.jar' not in package+verify,'original JSON support exclusion date is unchanged')

signer=(ROOT/'source-signing-r1/sign_hcsn_candidate033.py').read_text();old_signer=(ARCHIVE/'source/signing/sign_hcsn_candidate032.py').read_text()
before,after=bodies(old_signer),bodies(signer)
need(set(before)==set(after) and all(before[k]==after[k] for k in before if k!='main'),
     'all original signing helpers, sandbox and credential handling remain byte-identical')
a,b=assignments(old_signer),assignments(signer)
need(set(a)==set(b) and all(a[k]==b[k] for k in a),'all signer certificate, key, weight, loader and tool-root constants unchanged')
def nested_run(text):
 lines=text.splitlines(True);main=next(n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name=='main')
 n=next(n for n in main.body if isinstance(n,ast.FunctionDef) and n.name=='run')
 return ''.join(lines[n.lineno-1:n.end_lineno])
need(nested_run(signer)==nested_run(old_signer),'original isolated tool runner and output bounds unchanged')
need(q.CERT==old.CERT=='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5','same certificate lineage retained')

for row in preparation['sources']:
 p=Path(row['path'])
 if p.suffix=='.py':ast.parse(p.read_text(),filename=str(p))
need(True,'all prepared Python sources parse without importing toolchain or signer entrypoints')
result={'schema':'hepta.functional033.local-recipe-checks.v1','passed':True,'stage':'SOURCE_ONLY_NOT_APK_QUALIFICATION',
 'checks':checks,'check_count':len(checks),'expected_refusals':refusals,'expected_refusal_count':len(refusals),
 'source_preparation':pin(ROOT/'SOURCE-PREPARATION.json'),'checker':pin(Path(__file__).resolve()),
 'proposed_manifest':{'bytes':len(updated),'sha256':hashlib.sha256(updated).hexdigest()},
 'original_parent_archive_sha256':'1d3896b33da01f57aac3d16b5a77f7bd354ec496603939531b04df03ca969c73',
 'host_calls':0,'phone_operations':0,'apk_built':False,'apk_signed':False,'private_key_or_credentials_read':False,
 'actual_java_regression_rerun':False,'unknown_host_job_replayed':False,
 'limitations':['The exact032 full JAR, signed APK and original Android/JDK toolchain remain HOST dependencies.',
 'The pinned033 production donor and full59-file source archive are known HOST artifacts, not locally recovered binaries.',
 'Final nested Baseline/CleanupHistory bytecode audit job1a2d49df07a-5600-4048 is UNKNOWN and has not been replayed.']}
p=ROOT/'LOCAL-RECIPE-CHECKS.json'
with p.open('x')as f:json.dump(result,f,ensure_ascii=False,indent=2);f.write('\n')
print(json.dumps({'result':pin(p),'check_count':len(checks),'expected_refusal_count':len(refusals),'stage':result['stage']}))
