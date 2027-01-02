#!/usr/bin/env python3
"""Build a new HOST-only 032 initial-view controller from frozen qualified parents."""
import ast, copy, difflib, hashlib, importlib.util, json, os, stat, sys, types
from pathlib import Path
sys.dont_write_bytecode=True
BASE_ROOT=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1')
FROZEN=Path('/home/qq/hepta-razr-d1b5e200-controller030-r1/source-r1')
OLD_RO=Path('/home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/source-r1')
PRODUCT_ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1')
SOURCE=BASE_ROOT/'source-factory-r1'
RO=BASE_ROOT/'source-r1'
RUNTIME=BASE_ROOT/'runtime-base-r1'
GATE=PRODUCT_ROOT/'source-gate-r1/controller_factory_functional_gate032.py'
GATE_PIN={'bytes':15299,'sha256':'48a64aebf3768298248e8fde05254e859ce2444165345348894a77183889c2b2'}
PARENT_SIGNED={'bytes':110211744,'sha256':'ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e'}
BUILD_PARENT_SIGNED={'bytes':110215840,'sha256':'bfae992185e38318809f70cf5a29f9c5eefe6339e4ca6df7c204858a8da7f6da'}
SIGNED={'bytes':110232224,'sha256':'7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'}
INPUT_PINS={
 'readonly_controller030.py':{'bytes':44910,'sha256':'959f7b34bc52ee3b7174318ad55e22d53bfab793e80810ba3834c4ffbe9b6acc'},
 'APP-LAUNCH-POLICY.json':{'bytes':53449,'sha256':'072cacd5af71134e150834188c30d62893f964f82195ed2b20107b1d1d37d574'},
 'ordinary_explicit_readonly.py':{'bytes':98293,'sha256':'0372346dcae938940c3fc1a146074f75d62a25a738a7e7feccc0eb824ecb1fc3'},
}
def need(ok,why):
 if not ok:raise RuntimeError('PREPARE_READONLY032_'+why)
def encoded(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def pin(x):return {'bytes':len(x),'sha256':hashlib.sha256(x).hexdigest()}
observed={}
def read(p,expected=None):
 p=Path(p);a=p.lstat();need(p.is_absolute() and p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1,'canonical input')
 x=p.read_bytes();z=p.lstat();need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),'unchanged input')
 need(expected is None or pin(x)==expected,'input pin '+str(p))
 observed[str(p)]=pin(x);return x
def write(p,x):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb')as f:f.write(x);f.flush();os.fsync(f.fileno())
 need(p.read_bytes()==x,'readback')
 return {'path':str(p),**pin(x)}
def replace(text,a,b):
 need(text.count(a)==1,'unique replacement '+a[:80]);return text.replace(a,b,1)
def assignment(text,name):
 nodes=[n for n in ast.parse(text).body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id==name]
 need(len(nodes)==1,'assignment '+name);return nodes[0]
def constant(text,name,val):return replace(text,ast.get_source_segment(text,assignment(text,name)),name+' = '+repr(val))
def literal(text,name):return ast.literal_eval(assignment(text,name).value)
def function(text,name):
 nodes=[n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name==name]
 need(len(nodes)==1,'function '+name);return ast.get_source_segment(text,nodes[0])
def module(raw,path,name):
 m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m
def ref(p):return {'path':str(p),**pin(read(p))}
def checked_parent(name):return read(OLD_RO/name,INPUT_PINS.get(name))
def recheck():
 for p,x in list(observed.items()):need(pin(Path(p).read_bytes())==x,'all input files unchanged '+p)

WIRE_HELPER=r'''
SERIAL='ZY22LS7WZT'
PHONE_BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
ENDPOINT='192.168.0.3:45001'
USB_ADB=['/usr/lib/android-sdk/platform-tools/adb','-H','127.0.0.1','-P','5037','-s',SERIAL]
WIRELESS_ADB=USB_ADB[:-1]+[ENDPOINT]
GUARD_PREFIX='[ "$(getprop ro.serialno)" = ZY22LS7WZT ] || exit 97; [ "$(cat /proc/sys/kernel/random/boot_id)" = bb5a93d4-42c9-4b5c-98fa-b56646967ade ] || exit 98; '

def fixed_wire(b,phone,original_wire,argv,label,timeout=20,allowed=(0,),deadline=None,*,input_ack_wait=False,observation_audit=False):
 """Keep original shell bytes/deadlines; bracket only the original helper push."""
 need(b.ADB==WIRELESS_ADB and b.SERIAL==SERIAL,'FIXED_ENDPOINT_AND_HARDWARE_SERIAL')
 need(phone.state.get('phone_boot')==PHONE_BOOT and phone.state.get('hardware_serial')==SERIAL
  and phone.state.get('wireless_endpoint')==ENDPOINT,'FIXED_ORIGINAL_HARDWARE_BOOT')
 need(type(argv)is list and argv and all(type(x)is str and '\x00'not in x for x in argv),'WIRE_ARGV')
 need(type(input_ack_wait)is bool and type(observation_audit)is bool,'WIRE_OPTIONS')
 if argv[:2]==['shell','-T']:
  need(len(argv)==3 and GUARD_PREFIX in argv[2],'EVERY_SHELL_RETAINS_HARDWARE_AND_BOOT_GUARDS')
  need(argv[2].startswith(GUARD_PREFIX) or (observation_audit and not input_ack_wait and
   (label=='final-ax-request-response' or label.endswith('-request-response-identity-clock'))),
   'ONLY_FROZEN_COHORT_MAY_EMBED_ITS_IDENTITY_GUARDS')
  return original_wire(argv,label,timeout,allowed,deadline,input_ack_wait=input_ack_wait,observation_audit=observation_audit)
 need(len(argv)==4 and argv[0]=='push' and label=='push-owned-helper' and allowed==(0,)
  and deadline is None and not input_ack_wait and not observation_audit,'ONLY_ORIGINAL_HELPER_PUSH')
 state=phone.state;remote=state.get('remote')
 need(type(remote)is str and re.fullmatch(r'/data/local/tmp/hepta-vdisplay-profile-[0-9a-f]{32}',remote)
  and argv[3]==remote+'/probe.dex' and not state.get('generation') and not state.get('display_id')
  and not state.get('ui_launch_attempted') and not state.get('helper_launch_attempted')
  and not state.get('start_attempted') and not state.get('explicit_readonly_attempt'),'FRESH_OWNED_HELPER_PUSH_SCOPE')
 # All three subprocesses use one original timeout budget. No lease or retry is added.
 need(type(timeout)in(int,float) and math.isfinite(timeout) and 0<timeout<=20,'ORIGINAL_PUSH_TIMEOUT')
 started=time.monotonic();until=started+timeout
 helper=regular(Path(argv[1]),111940)
 need(pin(helper)=={'bytes':111940,'sha256':b.DEX_SHA},'ORIGINAL_QUALIFIED_HELPER_BYTES')
 def call(arguments,tag,accepted):
  remaining=until-time.monotonic();need(remaining>0,'ORIGINAL_HELPER_PUSH_BUDGET_EXPIRED')
  return original_wire(arguments,tag,remaining,accepted,until,input_ack_wait=False,observation_audit=False)
 identity=['shell','-T',GUARD_PREFIX+'exec true']
 call(identity,label+'-identity-before',(0,))
 answer=call(argv,label,allowed)
 call(identity,label+'-identity-after',(0,))
 return answer
'''
def main():
 need(not SOURCE.exists() and not RO.exists() and not RUNTIME.exists(),'new untouched domain required')
 SOURCE.mkdir(parents=True);RO.mkdir()
 old_factory=read(FROZEN/'factory030.py')
 text=old_factory.decode().replace('030','032')
 text=constant(text,'GATE_PIN',GATE_PIN);text=constant(text,'SIGNED032',SIGNED)
 proof_raw=read(PRODUCT_ROOT/'gate-qualification-r1/ACTUAL-SUCCESSOR-PROOF.json',
  {'bytes':12731,'sha256':'e292a408adc29ed185f51ca8a1108c08caff1c1a42620ddeaced39be804eb70e'})
 proof=json.loads(proof_raw)
 text=constant(text,'FUNCTIONAL_SCOPE_EXPECTED',proof['functional_scope'])
 bundle=function(text,'source_bundle')
 replacement=bundle.replace("ROOT/'SOURCE-INDEX.json'","FROZEN_ROOT/'SOURCE-INDEX.json'").replace("ROOT/'baselines'","FROZEN_ROOT/'baselines'")
 replacement=replacement.replace("'hepta.functional032.controller-frozen-sources.v1'","'hepta.functional030.controller-frozen-sources.v1'")
 replacement=replace(replacement,"gate_path=ROOT/'controller_factory_functional_gate032.py'","gate_path=Path("+repr(str(GATE))+")")
 text=replace(text,bundle,replacement)
 text=replace(text,"ROOT=Path(__file__).resolve().parent","ROOT=Path(__file__).resolve().parent\nFROZEN_ROOT=Path("+repr(str(FROZEN))+")\nPARENT030="+repr(PARENT_SIGNED)+"\nBUILD_PARENT031="+repr(BUILD_PARENT_SIGNED))
 text=replace(text,"'parent028_apk':PARENT028,'parent029_apk':PARENT029,'native_build_evidence_is_inherited':True",
  "'parent028_apk':PARENT028,'parent029_apk':PARENT029,'parent030_apk':PARENT030,'build_parent031_apk':BUILD_PARENT031,'native_build_evidence_is_inherited':True")
 v=literal(text,'FUNCTIONAL_SUCCESSOR_VALIDATOR')
 v=replace(v,"'parent028_apk','parent029_apk','native_build_evidence_is_inherited','proof'",
  "'parent028_apk','parent029_apk','parent030_apk','build_parent031_apk','native_build_evidence_is_inherited','proof'")
 v=replace(v,",'EXACT_PARENT_LINEAGE')",
  "\n         and successor['parent030_apk']=="+repr(PARENT_SIGNED)+"\n         and successor['build_parent031_apk']=="+repr(BUILD_PARENT_SIGNED)+",'EXACT_PARENT_LINEAGE')")
 v=replace(v,repr(PARENT_SIGNED)+",'ACTUAL_FUNCTIONAL032_PRODUCT')",repr(SIGNED)+",'ACTUAL_FUNCTIONAL032_PRODUCT')")
 v=replace(v,'FUNCTIONAL_EXACT_COMPLETED_RPC_MONITOR_DISCARD',proof['functional_scope']['scope'])
 text=constant(text,'FUNCTIONAL_SUCCESSOR_VALIDATOR',v)
 compile(text,str(SOURCE/'factory032.py'),'exec')
 write(SOURCE/'factory032.py',text.encode())
 write(SOURCE/'factory030-to032.patch',''.join(difflib.unified_diff(old_factory.decode().splitlines(True),text.splitlines(True),
  fromfile=str(FROZEN/'factory030.py'),tofile='factory032.py')).encode())
 f=module(text,SOURCE/'factory032.py','hepta_frozen032_factory')
 request={k:proof['actual_refs'][k]for k in ('build_result','sign_result','signing_input','signed_apk')}
 factory_input={'schema':f.INPUT_SCHEMA,'variant':'cohort1','actual032':request,
  'original_controller_dir':f.ORIGINAL_CONTROLLER,'out':str(RUNTIME)}
 factory_ref=write(SOURCE/'FACTORY-INPUT.json',encoded(factory_input))
 prepared=f.prepare(factory_input)
 actual=prepared[2];need(actual==proof,'actual032 gate unchanged from independently verified proof')
 report=f.create(factory_input,prepared,factory_ref)
 new_base=Path(report['controller_entry']['path']);new_base_raw=read(new_base)
 parent_entry=checked_parent('readonly_controller030.py')
 source=parent_entry.decode().replace('030','032')
 source=constant(source,'BASE',str(new_base)).replace("BASE = "+repr(str(new_base)),"BASE = Path("+repr(str(new_base))+")")
 source=constant(source,'BASE_PIN',pin(new_base_raw))
 source=constant(source,'PRODUCT_BINDING_SHA',report['product_binding_sha256'])
 product={'version_code':568766032,'version_name':'0.568766032.0-hcsn-local-bg','apk_sha256':SIGNED['sha256']}
 source=constant(source,'PRODUCT',product)
 parent_policy=checked_parent('APP-LAUNCH-POLICY.json');policy=json.loads(parent_policy)
 need(policy['schema']=='hepta.explicit-readonly030.reviewed-launch-policy.v1' and policy['product_version']==568766030,'original policy domain')
 policy['schema']='hepta.explicit-readonly032.reviewed-launch-policy.v1';policy['product_version']=568766032
 policy_raw=encoded(policy);source=constant(source,'POLICY_PIN',pin(policy_raw))
 source=replace(source,"\ndef build_base(raw,path,policy,entry_sha):","\n"+WIRE_HELPER+"\ndef build_base(raw,path,policy,entry_sha):")
 source=replace(source," b.SCHEMA=SCHEMA;b.CONTROLLER_PROTOCOL=PROTOCOL;b.CONTROLLER_EVIDENCE_ROUTE=ROUTE",
  " need(b.ADB==USB_ADB and b.SERIAL==SERIAL,'ORIGINAL_TRANSPORT_SELECTOR')\n b.ADB=list(WIRELESS_ADB)\n b.SCHEMA=SCHEMA;b.CONTROLLER_PROTOCOL=PROTOCOL;b.CONTROLLER_EVIDENCE_ROUTE=ROUTE")
 source=replace(source," class ReadOnlyPhone(original_phone):\n  def allow(self,command):",
  " class ReadOnlyPhone(original_phone):\n  def wire(self,argv,label,timeout=20,allowed=(0,),deadline=None,*,input_ack_wait=False,observation_audit=False):\n   check(self.state)\n   return fixed_wire(b,self,super().wire,argv,label,timeout,allowed,deadline,input_ack_wait=input_ack_wait,observation_audit=observation_audit)\n  def allow(self,command):")
 source=replace(source,"  host_boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),phone_boot=None,",
  "  host_boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),phone_boot=PHONE_BOOT,\n  hardware_serial=SERIAL,wireless_endpoint=ENDPOINT,")
 source=replace(source,"def require_state(state,policy,entry_sha):\n",
  "def require_state(state,policy,entry_sha):\n need(type(state)is dict and state.get('hardware_serial')==SERIAL and state.get('phone_boot')==PHONE_BOOT\n  and state.get('wireless_endpoint')==ENDPOINT,'FROZEN_WIRELESS_HARDWARE_BOOT')\n")
 compile(source,str(RO/'readonly_controller032.py'),'exec')
 write(RO/'readonly_controller032.py',source.encode())
 write(RO/'APP-LAUNCH-POLICY.json',policy_raw)
 write(RO/'ordinary_explicit_readonly.py',checked_parent('ordinary_explicit_readonly.py'))
 (RO/'sessions').mkdir(mode=0o700)
 write(RO/'readonly030-to032.patch',''.join(difflib.unified_diff(parent_entry.decode().splitlines(True),source.splitlines(True),
  fromfile=str(OLD_RO/'readonly_controller030.py'),tofile='readonly_controller032.py')).encode())
 q1=checked_parent('qualify_readonly030.py').decode().replace('030','032')
 q1=replace(q1,"('lock_check','wire','command','private','installed')","('lock_check','command','private','installed')")
 q1=replace(q1," check(b.Phone.__mro__[1].__name__=='Phone','Phone admission extends actual original class')",
  " check(b.Phone.__mro__[1].__name__=='Phone','Phone admission extends actual original class')\n check(b.Phone.wire is not b.Phone.__mro__[1].wire,'only fixed wireless wire adapter is added')\n check(b.ADB==r.WIRELESS_ADB and b.SERIAL==r.SERIAL,'fixed endpoint preserves original hardware serial')\n for k,v in [('hardware_serial','OTHER'),('phone_boot','00000000-1111-2222-3333-444444444444'),('wireless_endpoint','192.168.0.99:1')]:\n  refuse(lambda k=k,v=v:b.readonly_check(mutate(state,k,v)),'changed fixed transport identity '+k)")
 write(RO/'qualify_readonly032.py',q1.encode())
 q2=checked_parent('qualify_controls030.py').decode().replace('030','032')
 q2=replace(q2,repr(INPUT_PINS['readonly_controller030.py']),repr(pin(source.encode())))
 q2=replace(q2,"phone_boot='00000000-1111-2222-3333-444444444444'","phone_boot=r.PHONE_BOOT")
 write(RO/'qualify_controls032.py',q2.encode())
 # Freeze source-preservation inventory; the original helper/lease/cleanup/tap parsers remain byte-identical.
 r=module(source,RO/'readonly_controller032.py','hepta032_readonly_source_check')
 oldf=f.functions(parent_entry);newf=f.functions(source)
 allowed={'require_state','read_policy','build_base','create_state','validate_recovery','RecoveryAdapter.independent_absence'}
 changes=[]
 for name,before in oldf.items():
  after=newf[name]
  normalized=after.replace('032','030')
  if normalized!=before:
   need(name in allowed,'unreviewed readonly method '+name);changes.append(name)
 need(set(newf)-set(oldf)=={'fixed_wire'},'only one new pure transport method')
 need(json.loads(parent_policy)['rows']==policy['rows'] and json.loads(parent_policy)['eligible_packages']==policy['eligible_packages'],'all observed package rows unchanged')
 recheck()
 manifest={'schema':'hepta.readonly032.source-preparation.v1','passed':True,'phone_operations':0,
  'controller_executed':False,'current_phone_idle_verified':False,'old_calculator_owner_resolved':False,
  'actual_signed032':proof['product'],'base_factory_result':ref(RUNTIME/'RESULT.json'),
  'entry':ref(RO/'readonly_controller032.py'),'base':ref(new_base),'policy':ref(RO/'APP-LAUNCH-POLICY.json'),
  'functional_gate':{'path':str(GATE),**GATE_PIN},'functional_proof_sha256':pin(proof_raw)['sha256'],
  'fixed_hardware_serial':'ZY22LS7WZT','fixed_phone_boot':'bb5a93d4-42c9-4b5c-98fa-b56646967ade',
  'wireless_endpoint':'192.168.0.3:45001','connect_pair_or_phone_operations':0,
  'readonly_method_changes_beyond_version_labels':changes,'new_method':['fixed_wire'],
  'original_protocol_files_retained':True,'original_physical_input_refusals_retained':True,
  'original_helper_and_business_leases_unchanged':True,'helper_push_uses_original_timeout_budget':True,
  'original_inputs': [{'path':p,**v}for p,v in sorted(observed.items())]}
 write(BASE_ROOT/'SOURCE-DELIVERY.json',encoded(manifest))
 print(json.dumps({'passed':True,'entry':manifest['entry'],'base':manifest['base'],'source_delivery':ref(BASE_ROOT/'SOURCE-DELIVERY.json')},ensure_ascii=False))
if __name__=='__main__':
 try:main()
 except BaseException as e:
  import traceback
  p=BASE_ROOT/'PREPARE-FAILURE.json'
  if not p.exists():write(p,encoded({'passed':False,'error':type(e).__name__+': '+str(e),'traceback':traceback.format_exc(),'phone_operations':0}))
  raise
