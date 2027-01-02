#!/usr/bin/env python3
"""Bind the unchanged021 controller gates and reviewed Ctrip consumer to actual022 receipts."""
import argparse,ast,copy,hashlib,json,re,stat,sys
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PRODUCT_ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
TARGET=PRODUCT_ROOT/'controller568766022-r1/controller'
PARENT_ROOT=Path('/tmp/hepta-root021-final-e20-20261231/controller568766021-r2/controller')
PARENT_SHA='601f5e007c2f16b260aa622395aeb4f62be5d710df2b50d330fb1e8ca6437bfe'
VERSION=568766022
VERSION_NAME='0.568766022.0-hcsn-local-bg'
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
COMPOSITION={'path':str(PRODUCT_ROOT/'COMPOSITION.json'),'bytes':3283,'sha256':'dd3f1a8b8528f78322ad2a3379158c483434532b1c5b2185911dc9c7ea3f077f'}
COMBINED_JAR={'path':str(PRODUCT_ROOT/'ctrip/build-r1/compiled-app.jar'),'bytes':8207148,'sha256':'7eb0ec8737b2ce739aace6f860a094ddce370e408135e714ce3dd02c0c9a985b'}
CONSUMER={'path':str(PRODUCT_ROOT/'ctrip/consumer-r2/ordinary_hcsn_flight_workflow.py'),'bytes':89471,'sha256':'21766f2da4a0c338c02788252e412f7238aa11868de033cf08f7c7107aa2b512'}
MUTABLE_DRIVER={'NOTALLY_WORKFLOW_PIN','HCSN_NOTE_PIN','START_REFUSAL_PIN','HCSN_READONLY_PINS','HCSN_JD_PINS','NPU_BUSINESS_PINS','ACTIVATION_CONSUMER_SHA'}

def strict_json(raw):
 def pairs(rows):
  result={}
  for key,value in rows:
   need(key not in result,'duplicate JSON key')
   result[key]=value
  return result
 return json.loads(raw.decode('utf-8','strict'),object_pairs_hook=pairs,
     parse_constant=lambda value: need(False,'nonfinite JSON'))


def safe_relative(name):
 p=Path(name)
 need(type(name) is str and not p.is_absolute() and '..' not in p.parts and str(p)==name,
      'safe exact relative path required')
 return p


def exact_ref(value, expected, why):
 need(type(value) is dict and all(type(value.get(k)) is type(v) and value[k]==v
      for k,v in expected.items()),why)


def validate_release_records(signed,signing,installed,install_binding,sign_ref,apk_ref,input_ref):
 need(type(signed) is dict and signed.get('schema')=='hepta.hcsn.signed-apk.v1'
      and signed.get('passed') is True and signed.get('signed') is True
      and type(signed.get('signer_invocations')) is int and signed['signer_invocations']==1
      and signed.get('certificate_sha256')==CERT and signed.get('original_payload_unchanged') is True
      and signed.get('no_internet_permission') is True and signed.get('automatic_retry') is False,
      'complete actual same-key signer receipt required')
 exact_ref(signed.get('actual_signed_apk'),apk_ref,'signed APK reference differs')
 need(type(signing) is dict and signing.get('schema')=='hepta.hcsn.android-signing-input.v1'
      and signing.get('application_id')=='org.trillionnium.hepta.local'
      and type(signing.get('version_code')) is int and signing['version_code']==VERSION
      and signing.get('version_name')==VERSION_NAME and signing.get('certificate_sha256')==CERT
      and signing.get('qualification_ready') is True and signed.get('input_sha256')==input_ref['sha256'],
      'actual021 reviewed signing input required')
 need(type(installed) is dict and installed.get('schema')=='hepta.hcsn.package-upgrade-result.v1'
      and installed.get('passed') is True and installed.get('installed') is True
      and installed.get('install_attempted') is True and installed.get('preflight_passed') is True
      and installed.get('mode')=='install-once' and installed.get('install_outcome')=='PACKAGE_IDENTITY_OBSERVED'
      and installed.get('automatic_retry') is False and installed.get('package_data_cleared') is False
      and installed.get('runtime_config_preserved') is True
      and installed.get('runtime_migration_attempted') is False and installed.get('runtime_migrated') is False,
      'actual completed021 package installation required')
 for key in ('android_inputs','activity_launches','task_deletions','old_model_files_deleted'):
  need(type(installed.get(key)) is int and installed[key]==0,'install boundary differs: '+key)
 exact_ref(installed.get('signed_apk'),apk_ref,'installed APK reference differs')
 need(type(install_binding) is dict and install_binding.get('schema')=='hepta.hcsn.package-upgrade-binding.v1'
      and install_binding.get('certificate_sha256')==CERT,'actual install binding required')
 exact_ref(install_binding.get('signature_result'),sign_ref,'install-to-sign receipt link differs')
 exact_ref(install_binding.get('signed_apk'),apk_ref,'install binding APK differs')
 before,after=installed.get('identity_before'),installed.get('identity_after')
 need(type(before) is dict and type(after) is dict
      and after.get('sha256')==apk_ref['sha256'] and type(after.get('version_code')) is int
      and after['version_code']==VERSION and after.get('version_name')==VERSION_NAME
      and type(after.get('serial')) is str and after['serial']==before.get('serial')==install_binding.get('serial')
      and len(after['serial'])>0 and type(after.get('boot_id')) is str
      and re.fullmatch('[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',after['boot_id'])
      and after['boot_id']==before.get('boot_id')==install_binding.get('boot_id')
      and type(after.get('apk_path')) is str and after['apk_path'].startswith('/data/app/')
      and after['apk_path'].endswith('/base.apk'),'actual observed021 installed identity required')
 return copy.deepcopy(after)


def need(ok,message):
 if not ok: raise ValueError(message)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def encoded(value): return (json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()

def regular(path,maximum=536870912):
 path=Path(path);a=path.lstat()
 need(path.is_absolute() and path.resolve()==path and stat.S_ISREG(a.st_mode)
      and a.st_nlink==1 and a.st_size<=maximum,'canonical bounded regular input required')
 raw=path.read_bytes();b=path.lstat()
 need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k)
      for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'input changed during read')
 return raw

def pinned(path,pin):
 raw=regular(path)
 need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'input identity changed: '+str(path))
 return raw

def ref(path,raw): return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}

def assignment(source,name,value):
 nodes=[n for n in ast.parse(source).body if isinstance(n,ast.Assign)
        and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)]
 need(len(nodes)==1,'one exact assignment required: '+name)
 n=nodes[0].value;lines=source.encode().splitlines(True)
 a=sum(map(len,lines[:n.lineno-1]))+n.col_offset
 b=sum(map(len,lines[:n.end_lineno-1]))+n.end_col_offset
 raw=source.encode();return (raw[:a]+repr(value).encode()+raw[b:]).decode()

def verify_source_links(sources):
 expected={sha(raw):(name,len(raw)) for name,raw in sources.items()}
 checked=[]
 for name,raw in sources.items():
  for node in ast.walk(ast.parse(raw)):
   if not isinstance(node,ast.Dict): continue
   try: value=ast.literal_eval(node)
   except (ValueError,TypeError): continue
   if type(value) is dict and value.get('sha256') in expected:
    target,size=expected[value['sha256']]
    need(value.get('bytes')==size,'inline source length pin differs: '+name)
    checked.append({'from':name,'to':target,'bytes':size,'sha256':value['sha256']})
 driver=ast.parse(sources['source/ordinary_task_driver.py'])
 defs={t.id:ast.literal_eval(n.value) for n in driver.body if isinstance(n,ast.Assign)
       for t in n.targets if isinstance(t,ast.Name) and isinstance(n.value,(ast.Constant,ast.Dict))}
 need(defs['ACTIVATION_CONSUMER_SHA']==sha(sources['source/ordinary_activation_consumer.py']),
      'activation source pin differs')
 need(defs['NOTALLY_WORKFLOW_PIN']['sha256']==sha(sources['source/ordinary_notally_workflow.py']),
      'Notally source pin differs')
 need(defs['HCSN_NOTE_PIN']['sha256']==sha(sources['source/ordinary_hcsn_note_workflow.py']),
      'HCSN source pin differs')
 need(defs['START_REFUSAL_PIN']['sha256']==sha(sources['source/ordinary_start_refusal.py']),
      'Start source pin differs')
 for symbol in ('HCSN_READONLY_PINS','HCSN_JD_PINS','NPU_BUSINESS_PINS'):
  for name,pin in defs[symbol].items():
   raw=sources['source/'+name]
   need(pin=={'bytes':len(raw),'sha256':sha(raw)},'read-only consumer pin differs: '+name)
 need(defs['_PRECREATE_BUSY_GUARD']=={
      'path':str(TARGET/'deps/admission/CURRENT_DOMAIN_GUARD.py'),
      'bytes':29368,'sha256':'fba419256355db3b1d76796ae233bf35f7c4a871f945e247f5df1a73bd6ec502'},
      'mandatory current precreate dependency link differs')
 return checked



def outside_references(sources):
 rows=[]
 for name,raw in sources.items():
  for n in ast.walk(ast.parse(raw)):
   if isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value.startswith('/home/qq/'):
    if not n.value.startswith(str(TARGET)) and n.value!='/home/qq/.local/state/hepta/razr-operation.lock':
     rows.append({'source':name,'line':n.lineno,'path':n.value,
                  'scope':'unqualified optional legacy workflow; not required by HCSN notes/flight/JD'})
 return rows


def read_release_file(path, expected):
 p=Path(path)
 need(p.is_relative_to(PRODUCT_ROOT/'release568766022-r1') and p.suffix=='.json'
      and re.fullmatch('[0-9a-f]{64}',expected),'explicit current release JSON and digest required')
 raw=regular(p,4194304)
 need(sha(raw)==expected,'release record identity differs: '+str(p))
 return strict_json(raw),ref(p,raw)


def release_identity(args):
 signed,sign_ref=read_release_file(args.signed_result,args.signed_result_sha256)
 signing,input_ref=read_release_file(args.signing_input,args.signing_input_sha256)
 installed,install_ref=read_release_file(args.install_result,args.install_result_sha256)
 apk_ref=signed.get('actual_signed_apk')
 need(type(apk_ref) is dict and type(apk_ref.get('path')) is str,'signed APK reference missing')
 apk_path=Path(apk_ref['path'])
 need(apk_path.is_relative_to(PRODUCT_ROOT/'release568766022-r1')
      and apk_path.name=='hepta-local-'+VERSION_NAME+'.apk'
      and str(apk_path.parent)==signing.get('output_dir'),'actual current021 signed APK path differs')
 apk=pinned(apk_path,apk_ref)
 apk_ref=ref(apk_path,apk)
 ib=installed.get('binding')
 need(type(ib) is dict and type(ib.get('path')) is str,'original install binding missing')
 install_binding,ib_ref=read_release_file(ib['path'],ib['sha256'])
 exact_ref(ib,ib_ref,'install binding bytes differ')
 identity=validate_release_records(signed,signing,installed,install_binding,sign_ref,apk_ref,input_ref)
 composition=strict_json(pinned(COMPOSITION['path'],COMPOSITION))
 need(composition.get('pass') is True and composition.get('class_count')==2770 and composition.get('class_delta') is not None,
      'actual021 composition result required')
 exact_ref(composition.get('jar'),COMBINED_JAR,'reviewed021 JAR differs')
 pinned(COMBINED_JAR['path'],COMBINED_JAR)
 # The reviewed signing input binds a production-build report containing this
 # exact JAR. Read that original report; never infer composition from a filename.
 production=signing.get('evidence',{}).get('build_result')
 need(type(production) is dict,'reviewed production build reference required')
 exact_ref(production,{'path':str(PRODUCT_ROOT/'build-r1/BUILD-RESULT.json'),'bytes':5975,'sha256':'bf005e38a911ca4e0838f11cc5d614891dc52722f88cdc9118d4d8c6961940e8'},'exact current022 production report required')
 build=strict_json(pinned(production['path'],production))
 def contains(value):
  if type(value) is dict:
   if all(value.get(k)==v for k,v in COMBINED_JAR.items()):return True
   return any(contains(v) for v in value.values())
  return type(value) is list and any(contains(v) for v in value)
 need(contains(build),'signed production build is not bound to the reviewed021 JAR')
 unsigned=signing.get('unsigned_apk')
 need(type(unsigned) is dict and any(type(v) is dict and all(v.get(k)==unsigned.get(k)
      for k in ('path','bytes','sha256')) for v in build.values()),'signed unsigned-APK/build reference differs')
 pinned(unsigned['path'],unsigned)
 return {'actual_signed_result':sign_ref,'actual_signing_input':input_ref,
     'actual_install_result':install_ref,'actual_install_binding':ib_ref,
     'actual_signed_apk':apk_ref,'installed_identity':identity,
     'composition':COMPOSITION,'compiled_jar':COMBINED_JAR,'actual_production_build':production}


def prepare_sources(parent,apk_sha):
 need(type(apk_sha) is str and re.fullmatch('[0-9a-f]{64}',apk_sha),'explicit actual APK SHA')
 need(parent.get('root')==str(PARENT_ROOT) and parent.get('source_count')==41 and len(parent.get('sources',{}))==41,'complete current021 source parent')
 sources={};expected={}
 for name,pin in parent['sources'].items():
  safe_relative(name)
  need(pin.get('path')==str(PARENT_ROOT/name),'parent source path')
  raw=pinned(PARENT_ROOT/name,pin)
  text=raw.decode().replace(str(PARENT_ROOT),str(TARGET)).replace('568766021','568766022')
  if name=='source/ordinary_hcsn_flight_workflow.py':
   text=pinned(CONSUMER['path'],CONSUMER).decode()
  if name=='source/ordinary_activation_consumer.py':
   text=assignment(text,'APK_SHA',apk_sha)
  expected[name]=text.encode();sources[name]=text.encode()
 driver=sources['source/ordinary_task_driver.py'].decode()
 for symbol,name in [('NOTALLY_WORKFLOW_PIN','ordinary_notally_workflow.py'),('HCSN_NOTE_PIN','ordinary_hcsn_note_workflow.py'),('START_REFUSAL_PIN','ordinary_start_refusal.py')]:
  raw=sources['source/'+name];driver=assignment(driver,symbol,{'bytes':len(raw),'sha256':sha(raw)})
 for symbol in ('HCSN_READONLY_PINS','HCSN_JD_PINS','NPU_BUSINESS_PINS'):
  nodes=[n for n in ast.parse(driver).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==symbol for t in n.targets)]
  need(len(nodes)==1,'closed consumer map assignment')
  old=ast.literal_eval(nodes[0].value)
  need(type(old) is dict and all('source/'+n in sources for n in old),'closed consumer map')
  driver=assignment(driver,symbol,{n:{'bytes':len(sources['source/'+n]),'sha256':sha(sources['source/'+n])} for n in old})
 driver=assignment(driver,'ACTIVATION_CONSUMER_SHA',sha(sources['source/ordinary_activation_consumer.py']))
 sources['source/ordinary_task_driver.py']=driver.encode()
 need(len(sources)==41 and set(sources)==set(parent['sources']),'exact source closure')
 preserved=0
 for name,raw in sources.items():
  compile(raw,name,'exec')
  before=ast.parse(expected[name]);after=ast.parse(raw)
  if name=='source/ordinary_task_driver.py':
   for tree in (before,after):
    for node in tree.body:
     if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id in MUTABLE_DRIVER for t in node.targets):
      node.value=ast.Constant(value='EXACT_REFRESHED_SOURCE_PIN')
  need(ast.dump(before,include_attributes=False)==ast.dump(after,include_attributes=False),'unexpected controller logic change: '+name)
  if name!='source/ordinary_hcsn_flight_workflow.py':
   preserved+=sum(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) for n in ast.walk(after))
 need(sources['source/ordinary_hcsn_flight_workflow.py']==pinned(CONSUMER['path'],CONSUMER),'reviewed consumer bytes')
 return sources,preserved


def save(path,raw):
 path=Path(path);need(path.is_relative_to(PRODUCT_ROOT),'isolated output')
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('xb') as f:f.write(raw)
 need(regular(path)==raw,'saved bytes differ')


def qualify_sources(parent):
 sources,preserved=prepare_sources(parent,'0'*64)
 links=verify_source_links(sources)
 report={'schema':'hepta022.controller-source-preview.v1','passed':True,'source_count':len(sources),
   'preserved_nonconsumer_function_definitions':preserved,'original_authority_logic_preserved':True,
   'allowed_changes':['current product identity','isolated current controller paths','exact source-pin refresh','qualified Ctrip consumer'],
   'source_pin_links':links,'consumer':CONSUMER,'phone_operations':0,'product_controller_created':False,
   'source_preview':{n:ref(TARGET/n,raw) for n,raw in sources.items()}}
 return report


def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--preview',action='store_true')
 for name in ('signed-result','signing-input','install-result'):
  ap.add_argument('--'+name,type=Path);ap.add_argument('--'+name+'-sha256')
 a=ap.parse_args()
 need(HERE==PRODUCT_ROOT,'fixed current022 directory')
 parent_raw=regular(PARENT_ROOT/'BINDING.json',2097152)
 need(sha(parent_raw)==PARENT_SHA,'current021 parent binding changed')
 parent=strict_json(parent_raw)
 prep=qualify_sources(parent)
 if a.preview:
  dest=PRODUCT_ROOT/'CONTROLLER-PREPARATION.json'
  save(dest,encoded(prep))
  print(json.dumps({'passed':True,'preparation':ref(dest,regular(dest)),'phone_operations':0,'product_controller_created':False}),flush=True)
  return
 for name in ('signed_result','signing_input','install_result'):
  need(getattr(a,name) is not None and getattr(a,name+'_sha256') is not None,'actual signed and installed records required')
 previous=regular(PRODUCT_ROOT/'CONTROLLER-PREPARATION.json')
 need(strict_json(previous)==prep,'qualified preview source changed')
 release=release_identity(a);apk_ref=release['actual_signed_apk']
 sources,preserved=prepare_sources(parent,apk_ref['sha256']);links=verify_source_links(sources)
 helper=pinned(parent['helper']['path'],parent['helper'])
 dependencies={}
 for item in parent['additional_runtime_dependencies']:
  rel=Path(item['path']).relative_to(PARENT_ROOT);safe_relative(str(rel))
  dependencies[str(rel)]=pinned(item['path'],item)
 binding=copy.deepcopy(parent)
 binding.update(root=str(TARGET),product={'apk_sha256':apk_ref['sha256'],'version_code':VERSION,'version_name':VERSION_NAME},
  product_bound=True,sources={n:ref(TARGET/n,raw) for n,raw in sources.items()},source_count=len(sources),
  helper=ref(TARGET/'probe.dex',helper),additional_runtime_dependencies=[ref(TARGET/n,raw) for n,raw in dependencies.items()],
  parent_source_binding=ref(TARGET/'provenance/PARENT-BINDING.json',parent_raw),
  parent_source_provenance=str(TARGET/'provenance/PARENT-BINDING.json'),
  current_device_reverified_by_assembler=False,business_qualified=False,host_validation_is_business_success=False,
  phone_operations=0,old_sessions_copied=False,required_empty_directories=[{'path':str(TARGET/'source/sessions'),'mode':'0700','initial_entries':0}])
 binding.update({k:v for k,v in release.items() if k!='actual_signed_apk'})
 binding['installed_identity_scope']='Historical actual install receipt; unchanged controller rechecks live identity before each action'
 binding['controller_preparation']=ref(PRODUCT_ROOT/'CONTROLLER-PREPARATION.json',previous)
 binding['hcsn_evidence_consumer']=binding['sources']['source/ordinary_hcsn_note_workflow.py']
 binding['hcsn_readonly_consumers']={n:binding['sources']['source/'+n] for n in parent['hcsn_readonly_consumers']}
 binding['npu_business_consumers']={n:binding['sources']['source/'+n] for n in parent['npu_business_consumers']}
 binding['reviewed_ctrip_consumer']=CONSUMER
 binding['read_only_consumer_amendments'].append({'current022_ctrip_prepared_route':True,'qualified_consumer':CONSUMER,'host_qualification':ref(PRODUCT_ROOT/'ctrip/qualification-consumer-r2/RESULT.json',regular(PRODUCT_ROOT/'ctrip/qualification-consumer-r2/RESULT.json'))})
 outside=outside_references(sources)
 binding['optional_legacy_external_references']=outside
 files=dict(sources);files.update(dependencies)
 files.update({'probe.dex':helper,'provenance/PARENT-BINDING.json':parent_raw,'BINDING.json':encoded(binding)})
 qualification={'schema':'hepta.controller022.host-source-assembly.v1','passed':True,'source_count':len(sources),
  'source_pin_links':links,'phone_operations':0,'business_qualified':False,'old_sessions_copied':False,
  'original_authority_logic_preserved':True,'preserved_nonconsumer_function_definitions':preserved,
  'preparation':binding['controller_preparation'],'release_chain':release,'qualified_ctrip_consumer':CONSUMER,
  'optional_legacy_external_references':outside}
 files['QUALIFICATION.json']=encoded(qualification)
 delivery={'schema':'hepta.hcsn.ordinary-controller-delivery.v1','passed':True,
  'binding':ref(TARGET/'BINDING.json',files['BINDING.json']),
  'review_helper':ref(TARGET/'REVIEW_START.py',sources['REVIEW_START.py']),
  'qualification':ref(TARGET/'QUALIFICATION.json',files['QUALIFICATION.json']),
  'host_only':True,'phone_operations':0,'business_qualified':False,'old_sessions_copied':False}
 files['DELIVERY.json']=encoded(delivery)
 need(not TARGET.exists(),'new fixed controller required')
 TARGET.parent.mkdir(mode=0o700,parents=True,exist_ok=True);TARGET.mkdir(mode=0o700)
 sessions=TARGET/'source/sessions';sessions.mkdir(mode=0o700,parents=True)
 info=sessions.lstat()
 need(stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode)==0o700 and info.st_uid==info.st_gid==1000 and not list(sessions.iterdir()),'new empty sessions')
 for name,raw in files.items():safe_relative(name);save(TARGET/name,raw)
 result={'passed':True,'published':True,'target':str(TARGET),'files':len(files),'source_count':len(sources),
   'binding':delivery['binding'],'actual_signed_apk':apk_ref,'actual_install_result':release['actual_install_result'],
   'phone_operations':0,'business_qualified':False}
 save(PRODUCT_ROOT/'CONTROLLER-ASSEMBLY-RESULT.json',encoded(result))
 print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
