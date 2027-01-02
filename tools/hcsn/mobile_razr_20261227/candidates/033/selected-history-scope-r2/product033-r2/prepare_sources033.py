#!/usr/bin/env python3
"""Derive a reviewable033 recipe from verified032 source bytes; no build/sign/device I/O."""
import ast,difflib,hashlib,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
ARCHIVE=HERE.parent/'parent032-exact-archive'
PINS={
 'source/package/product032_contract.py':'f19a00a65a20d968c0fd613918da376d72042560cdff745b3ff0a035ccf8960c',
 'source/package/package032.py':'2ca28c12f629aa325a0086c1b2dd06927e83a428f8ac6e5612101de0a70c89d6',
 'source/package/verify_package032.py':'0facc77ab1636217d64db7d11b9cdb0ad3dd87edbe1e35f307b8c2e83802115c',
 'source/package/ReadonlyLifecycleBytecodeAudit032.java':'a9ec1dff134d6b0e0a23df0221a0c209d6e76f73f1c5b4e19e923a5b25e3fd79',
 'source/signing/prepare_signing032.py':'07edf28c681f2d771934d6e0c172fee36190b9c4bb0411df4e51b21995b1bf24',
 'source/signing/sign_hcsn_candidate032.py':'23a511498fcb1671a674975364da9a5b4b0eb041a9e7ab10808f0fb6d93ed3d4'}
def digest(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=digest(b))
def source(rel):
 p=ARCHIVE/rel;b=p.read_bytes()
 if digest(b)!=PINS[rel]:raise ValueError('Original032 source differs: '+rel)
 return b.decode('utf-8')
changes=[]
pending={}
def replace(s,old,new,count=None):
 found=s.count(old)
 if not found or (count is not None and found!=count):raise ValueError('Exact replacement count: '+repr(old)+' found '+str(found))
 changes.append(dict(old=old,new=new,count=found));return s.replace(old,new)
def successor(s):
 import io,tokenize
 tokens=[];counts={"candidate":0,"parent":0}
 for t in tokenize.generate_tokens(io.StringIO(s).readline):
  value=t.string
  if t.type==tokenize.STRING:
   decoded=ast.literal_eval(value)
   if isinstance(decoded,str) and not re.fullmatch(r'[0-9a-f]{64}',decoded):
    value,n=re.subn(r'568766032|(?<![0-9])032(?![0-9])',lambda m:'568766033' if m.group()=='568766032' else '033',value);counts['candidate']+=n
    value,n=re.subn(r'568766031|(?<![0-9])031(?![0-9])',lambda m:'568766032' if m.group()=='568766031' else '032',value);counts['parent']+=n
  elif t.type==tokenize.NAME:
   value=value.replace('032','033').replace('031','032')
  elif t.type==tokenize.NUMBER:
   value={'568766032':'568766033','568766031':'568766032'}.get(value,value)
  tokens.append(t._replace(string=value))
 s=tokenize.untokenize(tokens)
 changes.append({'operation':'token-aware product versions only; SHA literals and embedded dates unchanged','counts':counts})
 if 'old032_current_history_preserved' in s:s=replace(s,'old032_current_history_preserved','old031_current_history_preserved')
 return s

def write(rel,text,origin=None):
 p=HERE/rel
 if p.exists():raise FileExistsError(p)
 if p.suffix=='.py':ast.parse(text,filename=str(p))
 pending[p]=text.encode('utf-8')
 if origin:
  before=source(origin);diff=''.join(difflib.unified_diff(before.splitlines(True),text.splitlines(True),fromfile='actual032/'+origin,tofile='candidate033/'+rel))
  d=HERE/'diffs'/(p.name+'.diff');pending[d]=diff.encode('utf-8')
 return dict(path=str(p),bytes=len(pending[p]),sha256=digest(pending[p]))
def method_sources(text):
 t=ast.parse(text);lines=text.splitlines(True)
 return {n.name:''.join(lines[n.lineno-1:n.end_lineno]) for n in t.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}

contract=HERE/'source-r1/product033_contract.py'
ast.parse(contract.read_text());contract_sha=pin(contract)['sha256']
scope='FUNCTIONAL_SELECTED_HISTORY_SCOPE_DISCOVERY'
package=successor(source('source/package/package032.py'))
package=replace(package,"CONTRACT_SHA='f19a00a65a20d968c0fd613918da376d72042560cdff745b3ff0a035ccf8960c'","CONTRACT_SHA='"+contract_sha+"'",1)
package=replace(package,'product033-readonly-lifecycle-r1','product033-selected-history-scope-r1') if 'product033-readonly-lifecycle-r1' in package else package
package=replace(package,'the two qualified readonly lifecycle donors','the qualified one-class selected-history donor',1)
package=replace(package,'six changed / nine new production classes','one changed / no added production class',1)
package=replace(package,"'changed_entries':6,'added_entries':9","'changed_entries':1,'added_entries':0",1)
package=replace(package,"'unchanged_entries':2824","'unchanged_entries':2838",1)
package=replace(package,'actual032_explicit_readonly_custody_error_overlay','actual032_selected_history_scope_overlay',1)
package=replace(package,"'old031_current_history_preserved':True,'readonly_cleanup_has_distinct_expired_request':True,\n        'same_original_owner_handle_only':True,'original_deadlines_and_watchdogs_preserved':True}",
 "'old031_current_history_preserved':True,'old032_readonly_lifecycle_preserved':True,\n        'strict_home_history_and_final_fence_unchanged':True,'new_owner_or_action_or_cleanup_authority':False,\n        'complete_retained_reader_inputs_fabricated':False,'original_deadlines_and_watchdogs_preserved':True}",1)
package=replace(package,'hepta.033.functional-readonly-lifecycle-build.v1','hepta.033.functional-selected-history-scope-build.v1',1)
package_pin=write('source-r1/package033.py',package,'source/package/package032.py')

inspector=source('source/package/ReadonlyLifecycleBytecodeAudit032.java')
inspector=replace(inspector,'ReadonlyLifecycleBytecodeAudit032','SelectedHistoryScopeBytecodeAudit033')
match=re.search(r'    static final String\[\] CLASSES=\{[^\n]+\};',inspector)
if not match:raise ValueError('Original inspector class inventory')
inspector=replace(inspector,match.group(), '    static final String[] CLASSES={"org/trillionnium/hepta/background/PublicDormantRecentRead"};',1)
inspector=replace(inspector,'if(entry==null){if(i>=6)continue;throw new IllegalStateException("missing original class: "+name);}',
 'if(entry==null)throw new IllegalStateException("missing original class: "+name);',1)
inspector_pin=write('source-verifier-r1/SelectedHistoryScopeBytecodeAudit033.java',inspector,'source/package/ReadonlyLifecycleBytecodeAudit032.java')

verify=successor(source('source/package/verify_package032.py'))
verify=replace(verify,'both exact qualified readonly lifecycle donors','the exact qualified selected-history donor',1)
verify=replace(verify,'product033-readonly-lifecycle-r1','product033-selected-history-scope-r1')
verify=replace(verify,"CONTRACT_SHA='f19a00a65a20d968c0fd613918da376d72042560cdff745b3ff0a035ccf8960c'","CONTRACT_SHA='"+contract_sha+"'",1)
verify=replace(verify,"PACKAGER_SHA='2ca28c12f629aa325a0086c1b2dd06927e83a428f8ac6e5612101de0a70c89d6'","PACKAGER_SHA='"+package_pin['sha256']+"'",1)
verify=replace(verify,'ReadonlyLifecycleBytecodeAudit033','SelectedHistoryScopeBytecodeAudit033')
verify=replace(verify,"INSPECTOR_SHA='a9ec1dff134d6b0e0a23df0221a0c209d6e76f73f1c5b4e19e923a5b25e3fd79'","INSPECTOR_SHA='"+inspector_pin['sha256']+"'",1)
verify=replace(verify,'INSPECTOR_BYTES=3217','INSPECTOR_BYTES='+str(inspector_pin['bytes']),1)
verify=replace(verify,"len(changed)==11,'independent exact eleven old-method deltas'","len(changed)==2,'independent exact two old-method deltas'",1)
verify=replace(verify,"unchanged==367 and len(added)==28 and len(new_classes)==9","unchanged==39 and len(added)==1 and len(new_classes)==0",1)
needle="    delta=[{'class':k[0],'method':k[1],'before':k in before,'after':True} for k in sorted(changed|added)]"
verify=replace(verify,needle,"    need(added=={(q.OWNER,q.ADDED_METHOD)} and all((int(after[k][1].split(b'\\n',1)[0]) & 15)==10 for k in added),\n         'only the exact private static discovery helper may be added')\n"+needle,1)
verify=replace(verify,"'modified_existing_methods':11,'added_methods_in_existing_classes':28","'modified_existing_methods':2,'added_methods_in_existing_classes':1",1)
verify=replace(verify,"'new_class_count':9","'new_class_count':0",1)
verify=replace(verify,'all 2824 unrelated entries and all 367 non-allowlisted methods of the six changed classes remain equal',
 'all 2838 unrelated entries and all 39 non-allowlisted methods of the one changed class remain equal',1)
verify=replace(verify,'plus fifteen-entry donor','plus one-entry donor',1)
verify=replace(verify,"delta['changed_entries']==6 and delta['unchanged_entries']==2824","delta['changed_entries']==1 and delta['unchanged_entries']==2838",1)
verify=replace(verify,"delta['added_entries']==9","delta['added_entries']==0",1)
verify=replace(verify,'actual032_explicit_readonly_custody_error_overlay','actual032_selected_history_scope_overlay',1)
verify=replace(verify,"'old031_current_history_preserved':True,'readonly_cleanup_has_distinct_expired_request':True,\n        'same_original_owner_handle_only':True,'original_deadlines_and_watchdogs_preserved':True}",
 "'old031_current_history_preserved':True,'old032_readonly_lifecycle_preserved':True,\n        'strict_home_history_and_final_fence_unchanged':True,'new_owner_or_action_or_cleanup_authority':False,\n        'complete_retained_reader_inputs_fabricated':False,'original_deadlines_and_watchdogs_preserved':True}",1)
verify=replace(verify,'unchanged_class_entries=2824','unchanged_class_entries=2838',1)
verify=replace(verify,'changed_class_entries=6,added_class_entries=9,modified_existing_methods=11,added_methods=28,unchanged_existing_methods=367',
 'changed_class_entries=1,added_class_entries=0,modified_existing_methods=2,added_methods=1,unchanged_existing_methods=39',1)
verify=replace(verify,'old029_async_scope_preserved=True,original_deadlines_and_watchdogs_preserved=True,',
 'old029_async_scope_preserved=True,old032_readonly_lifecycle_preserved=True,original_deadlines_and_watchdogs_preserved=True,',1)
verify=replace(verify,'hepta.033.readonly-lifecycle-independent-verification.v1','hepta.033.selected-history-scope-independent-verification.v1')
verify=replace(verify,'hepta.033.functional-readonly-lifecycle-build.v1','hepta.033.functional-selected-history-scope-build.v1',1)
verify_pin=write('source-verifier-r1/verify_package033.py',verify,'source/package/verify_package032.py')

signer=successor(source('source/signing/sign_hcsn_candidate032.py'))
signer=replace(signer,'FUNCTIONAL_EXPLICIT_READONLY_CUSTODY_AND_ERROR_EVIDENCE',scope)
signer=replace(signer,'hepta.033.readonly-lifecycle-independent-verification.v1','hepta.033.selected-history-scope-independent-verification.v1',1)
signer=replace(signer,"'unchanged_existing_methods':367","'unchanged_existing_methods':39",1)
signer=replace(signer,"'modified_existing_methods':11,'added_methods':28,'added_class_entries':9,\n        'changed_class_entries':6,'new_class_method_count':65,",
 "'modified_existing_methods':2,'added_methods':1,'added_class_entries':0,\n        'changed_class_entries':1,'new_class_method_count':0,'old032_readonly_lifecycle_preserved':True,",1)
original_signer_methods=method_sources(source('source/signing/sign_hcsn_candidate032.py'))
new_signer_methods=method_sources(signer)
for name,raw in original_signer_methods.items():
 if name!='main' and new_signer_methods.get(name)!=raw:raise ValueError('Original secure signing helper changed: '+name)
signer_pin=write('source-signing-r1/sign_hcsn_candidate033.py',signer,'source/signing/sign_hcsn_candidate032.py')

prepare=successor(source('source/signing/prepare_signing032.py'))
prepare=replace(prepare,'product033-readonly-lifecycle-r1','product033-selected-history-scope-r1',1)
prepare=replace(prepare,'FUNCTIONAL_EXPLICIT_READONLY_CUSTODY_AND_ERROR_EVIDENCE',scope,1)
prepare=replace(prepare,"SIGNER_SHA='23a511498fcb1671a674975364da9a5b4b0eb041a9e7ab10808f0fb6d93ed3d4'","SIGNER_SHA='"+signer_pin['sha256']+"'",1)
prepare=replace(prepare,'len(raw)==13589','len(raw)=='+str(signer_pin['bytes']),1)
prepare=replace(prepare,'e5b85b0c914d01fcc1cfae2b1fa10a5e74321daab08e5b52c1eadc7300e60bb3','325629b120aad81592f81e387b901980736344820bf144d2fcee8a575f2453cc',1)
prepare=replace(prepare,'hepta.033.functional-readonly-lifecycle-build.v1','hepta.033.functional-selected-history-scope-build.v1',1)
prepare=replace(prepare,'hepta.033.readonly-lifecycle-independent-verification.v1','hepta.033.selected-history-scope-independent-verification.v1',1)
prepare=replace(prepare,"v['modified_existing_methods']==11 and v['added_methods']==28","v['modified_existing_methods']==2 and v['added_methods']==1",1)
prepare=replace(prepare,"v['unchanged_existing_methods']==367","v['unchanged_existing_methods']==39",1)
prepare=replace(prepare,"v['unchanged_class_entries']==2824 and v['changed_class_entries']==6","v['unchanged_class_entries']==2838 and v['changed_class_entries']==1",1)
prepare=replace(prepare,"v['added_class_entries']==9 and v['new_class_method_count']==65","v['added_class_entries']==0 and v['new_class_method_count']==0 and v['old032_readonly_lifecycle_preserved'] is True",1)
prepare=replace(prepare,"method_delta['new_class_count']==9","method_delta['new_class_count']==0",1)
prepare_pin=write('source-signing-r1/prepare_signing033.py',prepare,'source/signing/prepare_signing032.py')

manifest={'schema':'hepta.functional033.local-recipe-source-preparation.v1','passed':True,
 'stage':'SOURCE_PREPARED_NOT_EXECUTED','apk_built':False,'apk_signed':False,'phone_operations':0,
 'unknown_host_job_replayed':False,'unknown_host_job':'1a2d49df07a-5600-4048',
 'version_code':568766033,'version_name':'0.568766033.0-hcsn-local-bg','scope':scope,
 'actual032_source_inputs':[pin(ARCHIVE/rel) for rel in PINS],
 'sources':[pin(contract),package_pin,inspector_pin,verify_pin,signer_pin,prepare_pin],
 'secure_signing_helpers_byte_identical':True,'source_python_syntax_checked':True,'transformations':changes}
path=HERE/'SOURCE-PREPARATION.json'
if path.exists():raise FileExistsError(path)
for p in pending:
 if p.exists():raise FileExistsError(p)
for p,b in pending.items():
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as stream:stream.write(b)
for row in manifest['sources']:
 if pin(Path(row['path']))!=row:raise ValueError('Written source differs')
path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'manifest':pin(path),'stage':manifest['stage'],'sources':manifest['sources'],'phone_operations':0}))
