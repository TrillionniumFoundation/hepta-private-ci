#!/usr/bin/env python3
"""Derive a future exact-product consumer overlay; never edits the live controller."""
from pathlib import Path
import argparse,ast,difflib,hashlib,json,re
D=Path(__file__).resolve().parent
C=Path('/home/qq/hepta-razr-daf91a-20261231/release022/controller568766022-r1/controller/source')
PINS={'ordinary_task_driver.py':'9d6c5308e61d58f4d6736e55c00069f84ad11265f25f5a6e5ac16998018f1f66','ordinary_controller_handoff.py':'ac5cb28ead3bd88ec09253ba461bf8b2f1343486e4fb654970d59facc2e4b6d6'}
HELPER_NAME='_exact_product_runtime_preparation_maximum'
def digest(b):return hashlib.sha256(b).hexdigest()
def ref(p):p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':digest(b)}
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def replace_once(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b)
def function_map(s):
 lines=s.splitlines(True)
 return {n.name:''.join(lines[n.lineno-1:n.end_lineno]) for n in ast.parse(s).body if isinstance(n,ast.FunctionDef)}
def derive(version,apk,version_name):
 assert type(version) is int and version>568766022
 assert re.fullmatch('[0-9a-f]{64}',apk) and apk not in ('0'*64,'f'*64,'c3db897fe2ef5e06d736afcfa56ce4bb7d459de0ebe430812cd94bbcc0be321c')
 assert version_name==f'0.{version}.0-hcsn-local-bg'
 helper=f'''def {HELPER_NAME}(state, identity, runtime_handoff):
    """A new product selects its own immutable runtime envelope; old evidence retains its limit."""
    target = identity.get('target') if type(identity) is dict else None
    eligible = (runtime_handoff is True
        and type(state.get('version_code')) is int and state['version_code'] == {version}
        and state.get('apk_sha256') == {apk!r}
        and state.get('version_name') == {version_name!r}
        and state.get('target_package') == 'ctrip.android.view'
        and type(state.get('target_user')) is int and state['target_user'] == 10
        and type(target) is dict and target.get('package') == 'ctrip.android.view')
    return 30000 if eligible else 21500

'''
 old={};new={}
 for name,pin in PINS.items():
  b=(C/name).read_bytes();assert digest(b)==pin,name;old[name]=b.decode()
 h='ordinary_controller_handoff.py';d='ordinary_task_driver.py'
 new[h]=replace_once(old[h],'def _start(data, state):',helper+'def _start(data, state):')
 new[h]=replace_once(new[h],"and deadline - began <= 21500, 'HANDOFF_ORIGINAL_PREPARATION_WINDOW')",
     "and deadline - began <= "+HELPER_NAME+"(state, identity, True), 'HANDOFF_ORIGINAL_PREPARATION_WINDOW')")
 new[d]=replace_once(old[d],'def _general_retired_owner_origin(',helper+'def _general_retired_owner_origin(')
 block="             and deadline - began <= 21500\n             and type(end.get('started_elapsed_ms')) is int"
 new[d]=replace_once(new[d],block,"             and deadline - began <= "+HELPER_NAME+"(state, identity, handoff)\n             and type(end.get('started_elapsed_ms')) is int")
 oldpin="CONTROLLER_HANDOFF_PIN = {'bytes': 21650, 'sha256': '"+PINS[h]+"'}"
 hb=new[h].encode()
 new[d]=replace_once(new[d],oldpin,"CONTROLLER_HANDOFF_PIN = "+repr({'bytes':len(hb),'sha256':digest(hb)}))
 npu_branch=f'''    if text == '内置 HCSN 权重已核验 · 备忘录任务启动时核验 NPU · 无障碍已启用':
        geometry = re.fullmatch(r'(-?\\d+) (-?\\d+) (-?\\d+) (-?\\d+)', str(node.get('bounds')))
        valid_bounds = False
        if geometry is not None:
            left, top, right, bottom = map(int, geometry.groups())
            valid_bounds = 0 <= left < right <= 720 and 0 <= top < bottom <= 1280
        return (type(state.get('version_code')) is int and state['version_code'] == {version}
            and state.get('apk_sha256') == {apk!r} and state.get('version_name') == {version_name!r}
            and state.get('selection_mode') == 'general'
            and state.get('expected_compute') == 'npu'
            and state.get('expected_profile') == 'hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business'
            and state.get('target_package') == 'com.philkes.notallyx'
            and type(state.get('target_user')) is int and state['target_user'] == 10
            and node.get('package') == PKG and node.get('class') == 'android.widget.TextView'
            and node.get('visible') is True and valid_bounds)
'''
 original_ready=function_map(old[d])['start_readiness_visible']
 updated_ready=replace_once(original_ready,"    text = node.get('text')\n","    text = node.get('text')\n"+npu_branch)
 new[d]=replace_once(new[d],original_ready,updated_ready)
 for name,changed in [(h,{'_start'}),(d,{'_general_retired_owner_origin','start_readiness_visible'})]:
  before,after=function_map(old[name]),function_map(new[name])
  assert set(after)==set(before)|{HELPER_NAME}
  assert {k for k in before if before[k]!=after[k]}==changed
  # Reversing exactly the selected expression restores each pre-existing function.
  for fn in changed:
   restored=(after[fn].replace(npu_branch,'') if fn=='start_readiness_visible' else after[fn].replace(HELPER_NAME+'(state, identity, '+('True' if name==h else 'handoff')+')','21500'))
   assert restored==before[fn],(name,fn)
  compile(new[name],name,'exec')
 return old,new
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--version-code',required=True,type=int);ap.add_argument('--apk-sha256',required=True);ap.add_argument('--version-name',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
 out=Path(a.out).resolve();assert out.parent==D and not out.exists();out.mkdir()
 old,new=derive(a.version_code,a.apk_sha256,a.version_name)
 mapping=[]
 for name in PINS:
  p=out/name
  with p.open('x',encoding='utf-8') as f:f.write(new[name])
  patch=''.join(difflib.unified_diff(old[name].splitlines(True),new[name].splitlines(True),fromfile='parent/'+name,tofile='future-product/'+name))
  with (out/(name+'.patch')).open('x',encoding='utf-8') as f:f.write(patch)
  mapping.append({'parent':ref(C/name),'candidate':ref(p),'patch':ref(out/(name+'.patch'))})
 manifest={'schema':'hepta.future-product-preparation-envelope.consumer.v1','pass':True,'exact_product':{'version_code':a.version_code,'version_name':a.version_name,'apk_sha256':a.apk_sha256},'changed_functions':{'ordinary_controller_handoff.py':['_start',HELPER_NAME],'ordinary_task_driver.py':['_general_retired_owner_origin','start_readiness_visible',HELPER_NAME]},'only_other_edit':'CONTROLLER_HANDOFF_PIN derived from exact new module bytes','original_function_inverse_verified':True,'old_envelope_ms':21500,'new_owned_runtime_envelope_ms':30000,'phone_operations':0,'current_controller_modified':False,'controller_ready_for_device_use':False,'requires_future_product_signed_binding_and_controller_chain':True,'files':mapping,'builder':ref(Path(__file__))}
 save(out/'DERIVATION.json',manifest);print(json.dumps({'pass':True,'manifest':ref(out/'DERIVATION.json'),'files':[x['candidate'] for x in mapping]}))
if __name__=='__main__':main()
