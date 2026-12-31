#!/usr/bin/env python3
"""Build reviewed sources in a new fixed HOST root. No phone operations."""
import argparse,ast,copy,hashlib,json,re,stat
from pathlib import Path
HERE=Path(__file__).resolve().parent
FINAL=Path('/home/qq/hepta-razr-final-e20-20261229')
TARGET=FINAL/'controller568766020-r1/controller'
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
PARENT_SHA='cfc26d770f142e1d011d747ab6630170da3067e707a5e4c4c272364e5d802c82'
VERSION = 568766020
VERSION_NAME = '0.568766020.0-hcsn-local-bg'
PREVIEW_SHA = '0' * 64
GPU_PROFILE = 'hepta-hcsn-razr-edit1-gles'
NPU_PROFILE = 'hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business'
PARENT_ROOT = FINAL/'controller568766019-r1/controller'
COMPOSITION = {'path': str(FINAL/'combined020-r1/build-r1/RESULT.json'), 'bytes': 17698,
    'sha256': '16a59e0f463f12b3126502ad9f1dfb0cefc7f287ccd61f26a3eab9b102c005f8'}
COMBINED_JAR = {'path': str(FINAL/'combined020-r1/build-r1/combined-app.jar'), 'bytes': 8163445,
    'sha256': 'e77ec93aaf71abdac6536a4a18e757cde15df49f2823152a202835a749a56731'}
OVERLAY_NAMES = {'source/ordinary_task_driver.py', 'source/ordinary_hcsn_jd_workflow.py',
    'source/hcsn_npu_business_receipts.py', 'source/ordinary_hcsn_npu_note_workflow.py'}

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

def configuration_patch(text):
 marker='def require_hcsn_configuration(config,runtime):\n'
 need(text.count(marker)==1,'original configuration mapping entry differs')
 constants="""NPU_HCSN_SOURCE = dict(HCSN_SOURCE,
    schema='hepta.local-runtime.hcsn-npu-business.v1',
    model_profile='hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business', compute='npu',
    provider='qnn-htp-private-2.37-retire-drain', native_schema='hepta.hcsn-qnn-native-retire-drain.v1',
    native_library_sha256='05cec491f47f9ea0b40090825d9560ce8dd1ac8ecb1d8176593d54356955a922',
    artifact_manifest_sha256='48a9ca6df5969225ec6ca889d9f3a8b6ff031c292b10345aa2617b93e1c1f653',
    cancellation_mode='retire-and-drain')
NPU_HCSN_PRODUCER_CONFIGURATION = dict(HCSN_PRODUCER_CONFIGURATION,
    model_profile=NPU_HCSN_SOURCE['model_profile'], compute='npu', minimum_available_bytes=268435456)

"""
 branch="""    if type(runtime) is dict and runtime.get('model_profile') == NPU_HCSN_SOURCE['model_profile']:
        need(set(runtime) == set(NPU_HCSN_SOURCE)
             and all(type(runtime[k]) is type(v) and runtime[k] == v for k,v in NPU_HCSN_SOURCE.items()),
             'exact NPU source schema/provider/native/cancellation ABI required')
        need(type(config) is dict and set(config) == CONFIG_FIELDS == set(NPU_HCSN_PRODUCER_CONFIGURATION)
             and all(type(config[k]) is type(v) and config[k] == v
                     for k,v in NPU_HCSN_PRODUCER_CONFIGURATION.items()),
             'original StartAttempt NPU metadata differs from exact source ABI')
        return {'source_abi_bound':True, 'producer_metadata_bound':True,
            'embedded_weight_bytes_verified':False, 'gpu_inference_verified':False,
            'npu_inference_verified':False, 'asset_verification_required_independently':True}
"""
 return text.replace(marker,constants+marker+branch)

def terminal_limit_patch(text):
 marker='def hcsn_terminal_read_limit(state):\n'
 need(text.count(marker)==1,'original terminal bound entry differs')
 branch="""    if (type(state) is dict and state.get('selection_mode') == 'general'
            and state.get('expected_profile') == 'hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business'
            and state.get('expected_compute') == 'npu'
            and type(state.get('target_user')) is int and state['target_user'] == 10
            and state.get('target_package') == 'com.philkes.notallyx'):
        return 4194304
"""
 return text.replace(marker,marker+branch)

def create_wrapper_patch(text):
 old="choices=('gpu',),default='gpu'"
 need(text.count(old)==1,'original create compute choices differ')
 text=text.replace(old,"choices=('gpu','npu'),default='gpu'")
 old="need(a.expected_profile == 'hepta-hcsn-razr-edit1-gles' and a.expected_compute == 'gpu' and a.note_target_set is None, 'only explicit HCSN GPU selection is admitted')"
 new="""need(a.note_target_set is None and (
        (a.expected_profile == 'hepta-hcsn-razr-edit1-gles' and a.expected_compute == 'gpu')
        or (a.expected_profile == 'hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business'
            and a.expected_compute == 'npu' and a.target_package == 'com.philkes.notallyx')),
        'only the exact GPU profile or explicit NPU Notes profile is admitted')"""
 need(text.count(old)==1,'original create profile admission differs')
 return text.replace(old,new)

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
      'actual020 reviewed signing input required')
 need(type(installed) is dict and installed.get('schema')=='hepta.hcsn.package-upgrade-result.v1'
      and installed.get('passed') is True and installed.get('installed') is True
      and installed.get('install_attempted') is True and installed.get('preflight_passed') is True
      and installed.get('mode')=='install-once' and installed.get('install_outcome')=='PACKAGE_IDENTITY_OBSERVED'
      and installed.get('automatic_retry') is False and installed.get('package_data_cleared') is False
      and installed.get('runtime_config_preserved') is True
      and installed.get('runtime_migration_attempted') is False and installed.get('runtime_migrated') is False,
      'actual completed020 package installation required')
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
      and after['apk_path'].endswith('/base.apk'),'actual observed020 installed identity required')
 return copy.deepcopy(after)

def read_release_file(path, expected):
 p=Path(path)
 need(p.is_relative_to(FINAL/'release568766020-r1') and p.suffix=='.json'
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
 need(apk_path.is_relative_to(FINAL/'release568766020-r1')
      and apk_path.name=='hepta-local-'+VERSION_NAME+'.apk'
      and str(apk_path.parent)==signing.get('output_dir'),'actual current020 signed APK path differs')
 apk=pinned(apk_path,apk_ref)
 apk_ref=ref(apk_path,apk)
 ib=installed.get('binding')
 need(type(ib) is dict and type(ib.get('path')) is str,'original install binding missing')
 install_binding,ib_ref=read_release_file(ib['path'],ib['sha256'])
 exact_ref(ib,ib_ref,'install binding bytes differ')
 identity=validate_release_records(signed,signing,installed,install_binding,sign_ref,apk_ref,input_ref)
 composition=strict_json(pinned(COMPOSITION['path'],COMPOSITION))
 need(composition.get('pass') is True and composition.get('schema')=='hepta020.host-class-composition.v1',
      'actual020 composition result required')
 exact_ref(composition.get('jar'),COMBINED_JAR,'reviewed020 JAR differs')
 pinned(COMBINED_JAR['path'],COMBINED_JAR)
 # The reviewed signing input binds a production-build report containing this
 # exact JAR. Read that original report; never infer composition from a filename.
 production=signing.get('evidence',{}).get('actual_production_build')
 need(type(production) is dict,'reviewed production build reference required')
 build=strict_json(pinned(production['path'],production))
 def contains(value):
  if type(value) is dict:
   if all(value.get(k)==v for k,v in COMBINED_JAR.items()):return True
   return any(contains(v) for v in value.values())
  return type(value) is list and any(contains(v) for v in value)
 need(contains(build),'signed production build is not bound to the reviewed020 JAR')
 unsigned=signing.get('unsigned_apk')
 need(type(unsigned) is dict and any(type(v) is dict and all(v.get(k)==unsigned.get(k)
      for k in ('path','bytes','sha256')) for v in build.values()),'signed unsigned-APK/build reference differs')
 pinned(unsigned['path'],unsigned)
 return {'actual_signed_result':sign_ref,'actual_signing_input':input_ref,
     'actual_install_result':install_ref,'actual_install_binding':ib_ref,
     'actual_signed_apk':apk_ref,'installed_identity':identity,
     'composition':COMPOSITION,'compiled_jar':COMBINED_JAR,'actual_production_build':production}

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
def overlay_manifest(expected_sha=None):
 raw=regular(HERE/'OVERLAY-PINS.json',1048576)
 need(expected_sha is None or sha(raw)==expected_sha,'reviewed overlay manifest changed')
 value=strict_json(raw)
 need(value.get('schema')=='hepta.controller020.dual-backend-consumer.v1'
      and set(value.get('sources',{}))==OVERLAY_NAMES,'four exact frozen consumer sources required')
 return raw,value

def prepare_sources(parent,apk_sha,overlay_sha=None):
 need(type(apk_sha) is str and re.fullmatch('[0-9a-f]{64}',apk_sha),'explicit APK SHA required')
 _,overlay=overlay_manifest(overlay_sha)
 need(parent.get('root')==str(PARENT_ROOT) and parent.get('source_count')==39
      and len(parent.get('sources',{}))==39,'complete fixed C19 source parent required')
 originals={}
 for name,pin in parent['sources'].items():
  safe_relative(name)
  need(pin.get('path')==str(PARENT_ROOT/name),'parent source path differs')
  originals[name]=pinned(HERE/'parent-source'/name,pin)
 for name,pin in overlay['sources'].items():
  originals[name]=pinned(HERE/'overlays'/name,pin)
 sources={}
 for name,raw in originals.items():
  text=raw.decode().replace(parent['root'],str(TARGET))
  if name=='source/ordinary_start_refusal.py':
   text=assignment(text,'PRODUCT_VERSION',VERSION)
   text=assignment(text,'PRODUCT_NAME',VERSION_NAME)
   domain='PRODUCT_VERSION in (568766007,568766008,568766009,568766010,568766011,568766012,568766013,568766014,568766016,568766017,568766018,568766019)'
   need(text.count(domain)==1,'original explicit Start version domain differs')
   text=text.replace(domain,domain[:-1]+',568766020)')
   text=configuration_patch(text)
  else:
   text=text.replace('0.568766019.0-hcsn-gles-bg',VERSION_NAME).replace('568766019','568766020')
  if name=='source/ordinary_activation_consumer.py':text=assignment(text,'APK_SHA',apk_sha)
  if name=='CREATE_AND_REVIEW.py':text=create_wrapper_patch(text)
  if name=='source/ordinary_task_driver.py':text=terminal_limit_patch(text)
  sources[name]=text.encode()
 driver=sources['source/ordinary_task_driver.py'].decode()
 for symbol,name in [('NOTALLY_WORKFLOW_PIN','ordinary_notally_workflow.py'),('HCSN_NOTE_PIN','ordinary_hcsn_note_workflow.py'),('START_REFUSAL_PIN','ordinary_start_refusal.py')]:
  raw=sources['source/'+name];driver=assignment(driver,symbol,{'bytes':len(raw),'sha256':sha(raw)})
 for symbol in ('HCSN_READONLY_PINS','HCSN_JD_PINS','NPU_BUSINESS_PINS'):
  nodes=[n for n in ast.parse(driver).body if isinstance(n,ast.Assign)
         and any(isinstance(t,ast.Name) and t.id==symbol for t in n.targets)]
  need(len(nodes)==1,'one original closed consumer map required')
  old=ast.literal_eval(nodes[0].value)
  need(type(old) is dict and all('source/'+n in sources for n in old),'closed original consumer pin map')
  driver=assignment(driver,symbol,{n:{'bytes':len(sources['source/'+n]),'sha256':sha(sources['source/'+n])} for n in old})
 driver=assignment(driver,'ACTIVATION_CONSUMER_SHA',sha(sources['source/ordinary_activation_consumer.py']))
 sources['source/ordinary_task_driver.py']=driver.encode()
 for name,raw in sources.items():compile(raw,name,'exec')
 need(len(sources)==41 and set(sources)==set(parent['sources'])|OVERLAY_NAMES,'complete C19 plus two NPU source closure required')
 for name in OVERLAY_NAMES-{'source/ordinary_task_driver.py'}:
  need(sources[name]==pinned(HERE/'overlays'/name,overlay['sources'][name]),'frozen standalone consumer changed')
 return sources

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

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 for name in ('signed-result','signing-input','install-result'):
  ap.add_argument('--'+name,type=Path,required=True)
  ap.add_argument('--'+name+'-sha256',required=True)
 ap.add_argument('--overlay-manifest-sha256',required=True)
 ap.add_argument('--preparation-sha256',required=True)
 ap.add_argument('--publish',action='store_true')
 a=ap.parse_args()
 need(HERE==FINAL/'controller020-integration-r2','fixed reviewed preparation directory required')
 parent_raw=regular(HERE/'PARENT-BINDING.json',2097152)
 need(sha(parent_raw)==PARENT_SHA,'actual current019 parent binding changed')
 parent=strict_json(parent_raw)
 overlay_raw,overlay=overlay_manifest(a.overlay_manifest_sha256)
 prep_raw=regular(HERE/'PREPARATION-QUALIFICATION.json',2097152)
 need(sha(prep_raw)==a.preparation_sha256,'reviewed preparation qualification changed')
 prep=strict_json(prep_raw)
 need(prep.get('passed') is True and prep.get('phone_operations')==0
      and prep.get('product_controller_created') is False,'complete HOST preparation qualification required')
 exact_ref(prep.get('assembler'),ref(Path(__file__),regular(Path(__file__))),'qualified assembler source differs')
 exact_ref(prep.get('overlay_manifest'),ref(HERE/'OVERLAY-PINS.json',overlay_raw),'qualified source overlay differs')
 release=release_identity(a)
 apk_ref=release['actual_signed_apk']
 sources=prepare_sources(parent,apk_ref['sha256'],a.overlay_manifest_sha256)
 checked=verify_source_links(sources)
 preview=prepare_sources(parent,PREVIEW_SHA,a.overlay_manifest_sha256)
 need(prep.get('preview_sources')=={n:ref(TARGET/n,raw) for n,raw in preview.items()},
      'qualified complete source closure differs')
 helper=pinned(HERE/'deps/probe.dex',parent['helper'])
 dependencies={}
 for pin in parent['additional_runtime_dependencies']:
  relative=Path(pin['path']).relative_to(PARENT_ROOT)
  dependencies[str(relative)]=pinned(HERE/'parent-deps'/relative,pin)
 b=copy.deepcopy(parent)
 b.update(root=str(TARGET),product={'apk_sha256':apk_ref['sha256'],'version_code':VERSION,'version_name':VERSION_NAME},
     product_bound=True,sources={n:ref(TARGET/n,raw) for n,raw in sources.items()},source_count=len(sources),
     helper=ref(TARGET/'probe.dex',helper),additional_runtime_dependencies=[ref(TARGET/n,raw) for n,raw in dependencies.items()],
     parent_source_binding=ref(TARGET/'provenance/PARENT-BINDING.json',parent_raw),
     parent_source_provenance=str(TARGET/'provenance/PARENT-BINDING.json'),
     current_device_reverified_by_assembler=False,business_qualified=False,host_validation_is_business_success=False,
     phone_operations=0,old_sessions_copied=False,
     required_empty_directories=[{'path':str(TARGET/'source/sessions'),'mode':'0700','initial_entries':0}])
 b.update({k:v for k,v in release.items() if k!='actual_signed_apk'})
 b['installed_identity_scope']='Historical actual install receipt; original controller rechecks live identity before each action'
 b['reviewed_consumer_overlay']=ref(TARGET/'provenance/OVERLAY-PINS.json',overlay_raw)
 b['controller_preparation']=ref(HERE/'PREPARATION-QUALIFICATION.json',prep_raw)
 b['hcsn_evidence_consumer']=b['sources']['source/ordinary_hcsn_note_workflow.py']
 b['hcsn_readonly_consumers']={n:b['sources']['source/'+n] for n in parent['hcsn_readonly_consumers']}
 b['npu_business_consumers']={n:b['sources']['source/'+n] for n in
     ('hcsn_npu_business_receipts.py','ordinary_hcsn_npu_note_workflow.py')}
 b['admitted_profiles']=[{'model_profile':GPU_PROFILE,'compute':'gpu','scope':'original HCSN Notes/JD/Flight'},
     {'model_profile':NPU_PROFILE,'compute':'npu','scope':'General user10 com.philkes.notallyx only'}]
 b['runtime_selection']='original App configuration transaction, actual raw configuration SHA bound at Start; GPU remains default'
 b['npu_business_phone_qualified']=False
 outside=outside_references(sources)
 b['optional_legacy_workflows_not_qualified']=True;b['optional_legacy_external_references']=outside
 files=dict(sources);files.update(dependencies)
 files.update({'probe.dex':helper,'provenance/PARENT-BINDING.json':parent_raw,
     'provenance/OVERLAY-PINS.json':overlay_raw,'BINDING.json':encoded(b)})
 qualification={'schema':'hepta.controller020.host-source-assembly.v1','passed':True,
     'source_count':len(sources),'source_pin_links':checked,'phone_operations':0,'business_qualified':False,
     'old_sessions_copied':False,'original_deadlines_and_phone_functions_preserved':True,
     'preparation':ref(HERE/'PREPARATION-QUALIFICATION.json',prep_raw),'release_chain':release,
     'optional_legacy_external_references':outside}
 files['QUALIFICATION.json']=encoded(qualification)
 delivery={'schema':'hepta.hcsn.ordinary-controller-delivery.v1','passed':True,
     'binding':ref(TARGET/'BINDING.json',files['BINDING.json']),
     'review_helper':ref(TARGET/'REVIEW_START.py',sources['REVIEW_START.py']),
     'qualification':ref(TARGET/'QUALIFICATION.json',files['QUALIFICATION.json']),
     'host_only':True,'phone_operations':0,'business_qualified':False,'old_sessions_copied':False}
 files['DELIVERY.json']=encoded(delivery)
 need(not TARGET.exists(),'new fixed controller directory required; existing output is never replaced')
 result={'passed':True,'published':False,'target':str(TARGET),'files':len(files),'source_count':len(sources),
     'binding':delivery['binding'],'actual_signed_apk':apk_ref,'actual_install_result':release['actual_install_result'],
     'phone_operations':0,'business_qualified':False,'optional_legacy_reference_count':len(outside)}
 if a.publish:
  need(TARGET.parent.is_dir() and TARGET.parent.resolve()==TARGET.parent,'canonical existing publication parent required')
  TARGET.mkdir(mode=0o700);(TARGET/'source').mkdir(mode=0o700)
  sessions=TARGET/'source/sessions';sessions.mkdir(mode=0o700);info=sessions.lstat()
  need(stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode)==0o700
       and info.st_uid==info.st_gid==1000 and not list(sessions.iterdir()),'new empty session directory identity differs')
  for name,raw in files.items():
   safe_relative(name);path=TARGET/name;path.parent.mkdir(parents=True,exist_ok=True)
   with path.open('xb') as f:f.write(raw)
   need(regular(path)==raw,'published source differs')
  result['published']=True
 print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__': main()
