#!/usr/bin/python3
"""One ordinary same-key functional HCSN 028 to 029 upgrade; preserve current configuration.
No Activity launch, input, process termination, task or model deletion.
"""
import argparse
import ast
import base64
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import time
import traceback
import zipfile

TASK=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
RELEASE=TASK/'release568766029-r1'
PKG='org.trillionnium.hepta.local'
SERIAL=None
BOOT=None
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
WEIGHT_SHA='cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced'
OLD_APK_SHA='dd2848d9c394215dfc5b36f700cd287d63047f77d4f6b2959fbffd125a15d6c8'
CONFIG_SHA='de7fae87a15164f7372e50b5c05525bdac961ff4cb8395a28a9342a5cda9843e'
DRIVER_SHA='b6dd3f7e50fca9caa5d4d885b39712c2bbad85614737ba27176983ea34a17497'
LOCK=Path('/home/qq/.local/state/hepta/razr-operation.lock')
USERS={0:10481,10:1010481}
PREFERENCES=('files/model/runtime-config.json','shared_prefs/background-ui-choice-v1.xml',
 'shared_prefs/background-auto-targets-v1.xml','shared_prefs/general-app-ui-v1.xml')

def need(ok,message):
    if not ok:raise RuntimeError(message)

def digest(raw):return hashlib.sha256(raw).hexdigest()

def encode(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def decode(raw):
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,'duplicate JSON key');result[key]=value
        return result
    return json.loads(raw.decode('utf-8','strict'),object_pairs_hook=pairs,
        parse_constant=lambda _:need(False,'nonfinite JSON'))

def read(path,maximum=256*1024*1024):
    path=Path(path);a=path.lstat()
    need(path.is_absolute() and path.resolve()==path and stat.S_ISREG(a.st_mode)
        and a.st_nlink==1 and a.st_size<=maximum,'canonical bounded regular input required')
    raw=path.read_bytes();b=path.lstat()
    need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k)
        for k in ('st_dev','st_ino','st_mtime_ns','st_ctime_ns','st_size')),'input changed')
    return raw

def pinned(pin):
    need(type(pin) is dict and set(pin)=={'path','bytes','sha256'},'closed file pin required')
    raw=read(pin['path']);need(len(raw)==pin['bytes'] and digest(raw)==pin['sha256'],'input pin differs')
    return raw

def reference(path):
    raw=read(path);return {'path':str(path),'bytes':len(raw),'sha256':digest(raw)}

def write_new(path,value):
    raw=value if type(value) is bytes else encode(value)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return reference(path)

def module(pin,name):
    import types
    raw=pinned(pin);value=types.ModuleType(name);value.__file__=pin['path'];sys.modules[name]=value
    try:exec(compile(raw,pin['path'],'exec'),value.__dict__)
    except BaseException:
        sys.modules.pop(name,None);raise
    need(pinned(pin)==raw,'module source changed during initialization')
    return value

class Runner:
    def __init__(self,binding,out,mode):
        self.b=binding;self.out=out;self.mode=mode;self.fd=None
        self.prefix=[binding['tools']['adb']['path'],'-H','127.0.0.1','-P','5037','-s',SERIAL]
        self.deadline=time.monotonic()+2700
        self.r={'schema':'hepta.hcsn.package-upgrade-result.v1','passed':False,'installed':False,
          'install_attempted':False,'runtime_migrated':False,'runtime_migration_attempted':False,
          'automatic_retry':False,'android_inputs':0,'activity_launches':0,'task_deletions':0,
          'old_model_files_deleted':0,'business_phone_qualified':False,'commands':[],
          'started_unix_ns':time.time_ns(),'mode':mode,'signed_apk':binding['signed_apk']}

    def progress(self):
        temporary=self.out/'PROGRESS.tmp'
        with temporary.open('wb') as stream:stream.write(encode(self.r));stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,self.out/'PROGRESS.json')

    def lock_check(self):
        require_native_cleanup_known()
        need(self.fd is not None,'original operation lock required')
        s=LOCK.lstat();a=os.fstat(self.fd);expected=(66306,55364314,1000,1000,0o600,1)
        shape=lambda x:(x.st_dev,x.st_ino,x.st_uid,x.st_gid,stat.S_IMODE(x.st_mode),x.st_nlink)
        need(LOCK.resolve()==LOCK and stat.S_ISREG(s.st_mode) and shape(s)==shape(a)==expected,'original operation lock changed')
        fcntl.flock(self.fd,fcntl.LOCK_EX|fcntl.LOCK_NB)

    def boot_check(self):
        self.lock_check()
        done=subprocess.run(self.prefix+['shell','cat /proc/sys/kernel/random/boot_id'],
            stdin=subprocess.DEVNULL,capture_output=True,timeout=15)
        need(done.returncode==0 and done.stdout.decode().strip()==BOOT,'device boot changed')

    def command(self,label,argv,required=True,timeout=20):
        need(re.fullmatch('[a-z0-9][a-z0-9.-]*',label) is not None,'command label required')
        self.boot_check();left=self.deadline-time.monotonic();need(left>0,'upgrade deadline expired');start=time.monotonic()
        try:
            done=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=min(timeout,left),
                env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','ADB_SERVER_SOCKET':'tcp:127.0.0.1:5037'})
        except subprocess.TimeoutExpired as exc:
            write_new(self.out/(label+'.stdout'),exc.stdout or b'');write_new(self.out/(label+'.stderr'),exc.stderr or b'')
            self.r['commands'].append({'label':label,'timed_out':True});self.progress();raise
        need(len(done.stdout)<=4194304 and len(done.stderr)<=1048576,'bounded complete command required')
        stdout=write_new(self.out/(label+'.stdout'),done.stdout);stderr=write_new(self.out/(label+'.stderr'),done.stderr)
        self.r['commands'].append({'label':label,'returncode':done.returncode,'stdout':stdout,'stderr':stderr,
                                   'elapsed_seconds':time.monotonic()-start});self.progress()
        if required:need(done.returncode==0,'command failed: '+label)
        return done.stdout.decode('utf-8','strict').strip(),done.returncode

    def call(self,label,args,required=True):
        need(type(args) is list and args and all(type(x) is str and '\0' not in x for x in args)
             and args[0] in ('pm','dumpsys','ps','settings','cat','sha256sum','df','run-as','sh'),'read-only guard command required')
        return self.command(label,self.prefix+['shell',shlex.join(args)],required)

    def guards(self):
        deps=self.b['dependencies'];module(deps['ui_common.py'],'ui_common')
        physical=module(deps['physical_power.py'],'physical_power')
        observation=module(deps['fresh_observation.py'],'fresh_observation')
        raw=pinned(deps['ordinary_task_driver.py']);need(digest(raw)==DRIVER_SHA,'original worker parser differs')
        names={'need','require_idle','general_json','main_worker_census'}
        nodes=[n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name in names]
        need(len(nodes)==4,'complete original parser functions required')
        original={'re':re,'json':json,'PKG':PKG,'MAINCLASS':'org.trillionnium.hepta.displayprobe.VirtualDisplayProbe'}
        exec(compile(ast.Module(body=nodes,type_ignores=[]),deps['ordinary_task_driver.py']['path'],'exec'),original)
        scope={'PKG':PKG,'USERS':USERS,'PREFERENCES':PREFERENCES,'call':self.call,'out':self.out,'r':self.r,
            'observation':observation,'power_parser':physical,'original':original,
            'digest':lambda p:digest(read(p)),'hashlib':hashlib,'json':json,'re':re,'shlex':shlex,'time':time}
        exec(compile(pinned(deps['CURRENT_DOMAIN_GUARD.py']),deps['CURRENT_DOMAIN_GUARD.py']['path'],'exec'),scope)
        return scope

    def identity(self,label,version,name,sha):
        raw,_=self.call(label+'-path',['pm','path','--user','0',PKG])
        need(re.fullmatch(r'package:/data/app/[A-Za-z0-9_~=+./-]+/base\.apk',raw) is not None,'single base APK required')
        other,_=self.call(label+'-path-u10',['pm','path','--user','10',PKG]);need(other==raw,'user package paths differ')
        observed,_=self.call(label+'-sha',['sha256sum',raw[8:]]);need(observed.split()[0]==sha,'installed APK differs')
        package,_=self.call(label+'-package',['dumpsys','package',PKG])
        need(re.findall(r'(?m)^\s*versionCode=(\d+)(?:\s|$)',package)==[str(version)]
             and re.findall(r'(?m)^\s*versionName=([^\s]+)\s*$',package)==[name],'installed version differs')
        for user,uid in USERS.items():
            args=['run-as',PKG]+(['--user',str(user)] if user else [])+['id','-u']
            need(self.call(label+'-uid-u'+str(user),args)[0]==str(uid),'run-as UID differs')
        return {'serial':SERIAL,'boot_id':BOOT,'apk_path':raw[8:],'sha256':sha,'version_code':version,'version_name':name}

    def preferences(self,guard,label):
        result={}
        for user in USERS:
            for index,relative in enumerate(PREFERENCES):
                raw=guard['optional_private'](user,relative,label+'-u'+str(user)+'-'+str(index))
                result[str(user)+':'+relative]=None if raw is None else {'bytes':len(raw),'sha256':digest(raw)}
        return result

    def accessibility(self,label):
        result={}
        for user in USERS:
            for name in ('enabled_accessibility_services','accessibility_enabled'):
                result[str(user)+':'+name]=self.call(label+'-u'+str(user)+'-'+name.replace('_','-'),
                    ['settings','--user',str(user),'get','secure',name])[0]
        return result

    def no_runtime_pending(self,label):
        for user,uid in USERS.items():
            base='/data/user/'+str(user)+'/'+PKG
            script='cd '+shlex.quote(base)+' || exit 42; [ "$(stat -c %u .)" = '+str(uid)+' ] || exit 43; '
            script+='[ ! -L '+shlex.quote(base)+' ] && [ ! -L files ] && [ ! -L files/runtime-settings ] || exit 41; '
            script+='[ ! -e files/runtime-settings/pending.json ] && [ ! -L files/runtime-settings/pending.json ] || exit 44'
            args=['run-as',PKG]+(['--user',str(user)] if user else [])+['sh','-c','set -eu; '+script]
            self.call(label+'-u'+str(user),args)


    def current_selection(self,guard,label):
        need(SELECTION_API is not None,'verified original selection parser required')
        general=guard['optional_private'](0,PREFERENCES[3],label+'-general')
        result={'general_preferences':None if general is None else {'bytes':len(general),'sha256':digest(general)},'choice_files':{}}
        relative='files/general-app-choice.v1.json'
        for user,uid in USERS.items():
            base='/data/user/'+str(user)+'/'+PKG
            script='cd '+shlex.quote(base)+' || exit 42; [ ! -L '+shlex.quote(base)+' ] || exit 41; '
            script+='[ "$(stat -c %u .)" = '+str(uid)+' ] || exit 43; if [ -e files ] || [ -L files ]; then [ -d files ] && [ ! -L files ] || exit 41; fi; '
            script+='if [ -f '+relative+' ] && [ ! -L '+relative+' ]; then head -c 49153 '+relative+'; '
            script+='elif [ -e '+relative+' ] || [ -L '+relative+' ]; then exit 41; else exit 40; fi'
            args=['run-as',PKG]+(['--user',str(user)] if user else [])+['sh','-c',script]
            name=label+'-choice-u'+str(user);_,rc=self.call(name,args,False);raw=(self.out/(name+'.stdout')).read_bytes()
            need(rc in (0,40) and (rc!=40 or raw==b'') and len(raw)<=49152,'bounded choice read failed')
            result['choice_files'][str(user)]=None if rc==40 else {'bytes':len(raw),'sha256':digest(raw)}
            if user==0:
                need(rc==0,'current owner choice absent')
                result['selected_target']=require_current_selection(general,raw,SELECTION_API)
        return result

    def run(self):
        if self.mode=='check-only':self.r['passed']=True;return
        self.fd=os.open(LOCK,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC);self.lock_check();self.boot_check()
        guard=self.guards();guard['scoped_users']('before')
        self.r['identity_before']=self.identity('identity-before',568766028,'0.568766028.0-hcsn-local-bg',OLD_APK_SHA)
        self.r['census_before']=guard['readonly_census']('census-before');self.no_runtime_pending('pending-before')
        preferences=self.preferences(guard,'preferences-before')
        need(preferences['0:'+PREFERENCES[0]]=={'bytes':365,'sha256':CONFIG_SHA},'current HCSN runtime changed')
        selection=self.current_selection(guard,'selection-before')
        need(selection['general_preferences']==preferences['0:'+PREFERENCES[3]],'general preferences changed during selection read')
        self.r['selection_before']=selection
        settings=self.accessibility('accessibility-before');df,_=self.call('storage-before',['df','-Pk','/data'])
        need(int(df.splitlines()[-1].split()[3])*1024>=2*self.b['signed_apk']['bytes']+512*1024**2,'insufficient install space')
        self.r['census_preinstall']=guard['readonly_census']('census-preinstall')
        need(self.preferences(guard,'preferences-preinstall')==preferences,'preferences changed before installation')
        need(self.current_selection(guard,'selection-preinstall')==selection,'current target changed before installation')
        need(self.identity('identity-preinstall',568766028,'0.568766028.0-hcsn-local-bg',OLD_APK_SHA)==self.r['identity_before'],
            'preinstall identity changed');self.no_runtime_pending('pending-preinstall')
        self.r['preflight_passed']=True;self.progress()
        if self.mode=='preflight-only':self.r['passed']=True;return
        pinned(self.b['signed_apk']);self.boot_check()
        write_new(RELEASE/'INSTALL-EXECUTION-INTENT.json',{'schema':'hepta.hcsn.install-once.v1',
            'signed_apk':self.b['signed_apk'],'source_apk_sha256':OLD_APK_SHA,'serial':SERIAL,'boot_id':BOOT,
            'maximum_install_invocations':1,'automatic_retry':False,'started_unix_ns':time.time_ns(),
            'runtime_config_preserved':True})
        self.r.update(install_attempted=True,installed=None,install_outcome='UNKNOWN_UNTIL_OBSERVED');self.progress()
        response,_=self.command('install-once',self.prefix+['install','--user','0','-r',self.b['signed_apk']['path']],timeout=180)
        need(re.search(r'(?m)^Success\s*$',response) is not None,'package manager did not report success')
        self.r.update(installed=True,install_outcome='PACKAGE_MANAGER_SUCCESS_IDENTITY_UNVERIFIED');self.progress()
        guard['scoped_users']('after')
        self.r['identity_after']=self.identity('identity-after',568766029,'0.568766029.0-hcsn-local-bg',self.b['signed_apk']['sha256'])
        self.r['install_outcome']='PACKAGE_IDENTITY_OBSERVED';self.progress()
        need(self.preferences(guard,'preferences-after-install')==preferences,'upgrade changed saved preferences')
        need(self.current_selection(guard,'selection-after-install')==selection,'upgrade changed saved target selection')
        need(self.accessibility('accessibility-after-install')==settings,'upgrade changed accessibility settings')
        self.no_runtime_pending('pending-after')
        self.r['census_final']=guard['readonly_census']('census-final');self.boot_check();pinned(self.b['signed_apk'])
        self.r.update(passed=True,main_screen_observation_preserved=True,other_preferences_preserved=True,
          accessibility_settings_preserved=True,runtime_config_preserved=True,
          model_profile='hepta-hcsn-razr-edit1-gles',compute='gpu',
          target_package='ctrip.android.view',target_user=10,selection_preserved=True,
          in_memory_model_slot_directly_observed=False,package_data_cleared=False,old_llm_retirement_device_e2e=False)

def metadata_pin(pin):
    need(type(pin) is dict and set(pin)=={'path','bytes','sha256'},'closed metadata pin required')
    need(type(pin['path']) is str and Path(pin['path']).is_absolute()
        and type(pin['bytes']) is int and 0<=pin['bytes']<=256*1024*1024
        and type(pin['sha256']) is str and re.fullmatch('[0-9a-f]{64}',pin['sha256']) is not None,
        'complete metadata pin required')
    return pin


def payload_inventory(raw,exclude_signatures=False):
    """Same member identity rule as the existing signer, over verified bytes."""
    import io
    result={}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names=archive.namelist();need(len(names)==len(set(names)),'duplicate APK members')
        for name in names:
            need(not name.startswith('/') and '..' not in Path(name).parts,'unsafe APK member')
            if exclude_signatures and re.fullmatch(
                    r'META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))',name.upper()):continue
            data=archive.read(name);result[name]={'bytes':len(data),'sha256':digest(data)}
    return result


def require_payload_identity(unsigned_raw,signed_raw,manifest):
    original=payload_inventory(unsigned_raw)
    need(not any(name.upper().startswith('META-INF/') for name in original),'unsigned source has signature metadata')
    need(original==manifest,'unsigned payload manifest differs')
    need(payload_inventory(signed_raw,True)==original,'signing changed application payload')
    return {'payload_entries':len(original),'all_logical_payload_bytes_unchanged':True}



# Actual functional028 ->029 lineage; historical release is not live idle authority.
UPGRADE_SCHEMA='hepta.hcsn.ordinary-package-upgrade029-binding.v1'
PARENT_INSTALL_BINDING={'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766028-r1/INSTALL-BINDING.json', 'bytes': 11154, 'sha256': 'c043b5a41d363f91024aaad9e95858325036ee012e8b3c552c1e625668195e37'}
PARENT_INSTALL_RESULT={'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766028-r1/install-ui031-r1/RESULT.json', 'bytes': 180768, 'sha256': '7d9f3fd8006c0dca15ce9a6414838cda82645e036b43726cdb4b90776676a7b5'}
PARENT_INSTALLER_SHA='ef2f1f34d339dba64f61e739eb3c63922c198cf46dc885fb42e9416821ce4a5d'
SIGNED029_SHA='6ebcc7a230780d3477c1f94565c68c01d211fcb4c9077f3379d9445b355fd1f4'
FUNCTIONAL_SCOPE='FUNCTIONAL_FLIGHT_ASYNC_READ_SCOPE_FIX'
FUNCTIONAL_GATE={'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product029-flight-async-r1/source-gate-r1/controller_factory_functional_gate029.py', 'bytes': 18877, 'sha256': '74b1a8b350d5f04a9b11290885bdeda7aa6663153198f2da31b64e4a890fce80'}
RELEASE_STATE={'path': '/home/qq/hepta-razr-d1b5e200-controller028-r1/runtime/controller/sessions/flight028-cohort031-e1/entry-1798838801088572576-release/STATE-AFTER.json', 'bytes': 32437, 'sha256': '8a8c210f836ca8a7cb12585004147145e45a83d9c69941293cd19410781bef87'}
RELEASE_RESULT={'path': '/home/qq/hepta-razr-d1b5e200-controller028-r1/runtime/controller/sessions/flight028-cohort031-e1/entry-1798838801088572576-release/RESULT.json', 'bytes': 5518, 'sha256': 'f7413a348cb2b3ae496f610085aaeaa879dfc95ab6992b2e801ab294f91c710e'}
RELEASE_QUIESCENCE={'path': '/home/qq/hepta-razr-d1b5e200-controller028-r1/runtime/controller/sessions/flight028-cohort031-e1/entry-1798838801088572576-release/OWNED-RELEASE-QUIESCENCE.json', 'bytes': 732, 'sha256': '75f77d3d5de2f9372c8428e2724e1995a01c2c482046d06da421ce7bcdbbd1fb'}
RELEASE_DRIVER={'path': '/home/qq/hepta-razr-d1b5e200-controller028-r1/runtime/controller/ordinary_task_driver028_ui.py', 'bytes': 434778, 'sha256': '7311b714ba465845c8f06f663f876fc0226dc466ef25aec62ef48515beb32d9e'}
RUNTIME_SNAPSHOT={'path': '/home/qq/hepta-razr-d1b5e200-controller028-r1/runtime/controller/sessions/flight028-cohort031-e1/entry-1798837806619943476-create/before-create-runtime-config.json', 'bytes': 365, 'sha256': 'de7fae87a15164f7372e50b5c05525bdac961ff4cb8395a28a9342a5cda9843e'}
NPU_UNKNOWN_CLEANUP=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/INSTRUMENTATION-UNKNOWN-CLEANUP.json')
GPU_RUNTIME={'schema':'hepta.local-runtime.hcsn.v1','model_profile':'hepta-hcsn-razr-edit1-gles',
 'compute':'gpu','checkpoint_sha256':WEIGHT_SHA,'edit_epoch':1,'feature_abi':'hepta.razr.hcsn.features32.v1',
 'input_features':32,'state_values':64,'output_heads':28,'worker_threads':1}
UPGRADE_KEYS=set(['boot_id', 'build_result', 'certificate_sha256', 'current_release_quiescence', 'current_release_result', 'current_release_state', 'dependencies', 'evidence', 'functional_successor_gate', 'installer', 'parent_install_binding', 'parent_install_result', 'runtime_config', 'schema', 'serial', 'signature_input', 'signature_result', 'signed_apk', 'tools'])
SELECTION_API=None


def require_gpu_runtime(raw):
 value=decode(raw)
 need(type(value) is dict and set(value)==set(GPU_RUNTIME)
      and all(type(value[k]) is type(v) and value[k]==v for k,v in GPU_RUNTIME.items()),'exact current edit1 GPU runtime required')
 return value

def original_selection_api(pin):
 import xml.etree.ElementTree as ET
 raw=pinned(pin);need(digest(raw)==DRIVER_SHA,'original selection parser source differs')
 names={'need','preferences','GeneralWire','general_profile_prefix','general_choice_identity'}
 nodes=[n for n in ast.parse(raw).body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names]
 need(len(nodes)==len(names) and {n.name for n in nodes}==names,'complete original selection parser required')
 scope={'base64':base64,'re':re,'sha':digest,'ET':ET}
 exec(compile(ast.Module(body=nodes,type_ignores=[]),pin['path'],'exec'),scope)
 need(pinned(pin)==raw,'selection parser changed')
 return scope

def require_current_selection(general_raw,choice_raw,api):
 settings=api['preferences'](general_raw)
 need(settings.get('enabled',True) is True and settings.get('automatic_target',True) is False,'current manual GeneralApp mode required')
 need(type(choice_raw) is bytes and 0<len(choice_raw)<=49152,'bounded exact current choice required')
 choice=decode(choice_raw)
 need(type(choice) is dict and set(choice)=={'schema','selection_wire','target_sha256'}
      and choice['schema']=='hepta.general-app-preference.v1','current choice schema differs')
 selected=api['general_choice_identity'](choice['selection_wire']);target=selected['target']
 need(selected['kind']=='profile-v1' and target['package']=='ctrip.android.view'
      and type(target['user']) is int and target['user']==10
      and selected['target_sha256']==choice['target_sha256'],'exact current Ctrip/user10 target required')
 return {'package':target['package'],'user':target['user'],'target_sha256':choice['target_sha256']}

def require_native_cleanup_known():
 parent=NPU_UNKNOWN_CLEANUP.parent
 need(parent.is_dir() and parent.resolve()==parent,'native qualification root changed')
 try:NPU_UNKNOWN_CLEANUP.lstat()
 except FileNotFoundError:return
 need(False,'INSTRUMENTATION_UNKNOWN_CLEANUP_REQUIRES_ORIGINAL_OWNER_RESOLUTION')

def require_parent_install(binding,parent,installed,identity):
 need(binding['parent_install_result']==PARENT_INSTALL_RESULT and installed['binding']==binding['parent_install_binding'],
      'actual028 successful install record required')
 need(installed['schema']=='hepta.hcsn.package-upgrade-result.v1' and installed['passed'] is True
      and installed['installed'] is True and installed['install_attempted'] is True and installed['mode']=='install-once'
      and installed['install_outcome']=='PACKAGE_IDENTITY_OBSERVED' and installed['signed_apk']==parent['signed_apk'],
      'actual028 package installation did not complete')
 after=installed['identity_after']
 need(after['serial']==identity['serial'] and after['boot_id']==identity['boot_id']
      and after['sha256']==OLD_APK_SHA and after['version_code']==568766028
      and after['version_name']=='0.568766028.0-hcsn-local-bg','actual028 installed identity differs')
 for key in ('accessibility_settings_preserved','other_preferences_preserved','runtime_config_preserved','selection_preserved','main_screen_observation_preserved'):
  need(installed[key] is True,'parent installation did not preserve '+key)
 for key in ('android_inputs','activity_launches','task_deletions','old_model_files_deleted'):need(type(installed[key]) is int and installed[key]==0,'parent install exceeded scope')
 for key in ('runtime_migrated','runtime_migration_attempted','automatic_retry','package_data_cleared'):need(installed[key] is False,'parent install changed runtime or package data')
 return {'install_result':PARENT_INSTALL_RESULT,'historical_installed028_verified':True,'current_live_idle_verified':False}

def require_upgrade_metadata(binding,parent,signing,signed,build):
 need(type(binding) is dict and set(binding)==UPGRADE_KEYS and binding['schema']==UPGRADE_SCHEMA,'closed ordinary029 binding required')
 need(parent['schema']=='hepta.hcsn.ordinary-package-upgrade028-binding.v1'
      and parent['installer']['bytes']==34876 and parent['installer']['sha256']==PARENT_INSTALLER_SHA
      and parent['signed_apk']['sha256']==OLD_APK_SHA,'actual installed028 lineage required')
 need(type(parent['serial']) is str and re.fullmatch('[A-Za-z0-9._:-]+',parent['serial'])
      and type(parent['boot_id']) is str and re.fullmatch('[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',parent['boot_id']),
      'original private device identity required')
 need(binding['serial']==parent['serial'] and binding['boot_id']==parent['boot_id']
      and binding['certificate_sha256']==parent['certificate_sha256']==CERT,'same device boot and certificate required')
 need(binding['dependencies']==parent['dependencies'] and binding['tools']==parent['tools'],'original guards/tools changed')
 need(binding['runtime_config']==RUNTIME_SNAPSHOT,'actual E1 GPU runtime snapshot required')
 need(binding['evidence']==signing['evidence'] and binding['build_result']==signing['evidence']['actual029_build'],'signing evidence closure differs')
 need(binding['signature_input']['path']==str(RELEASE/'SIGNING-INPUT.json')
      and binding['signature_result']['path']==str(RELEASE/'sign-r1/RESULT.json')
      and binding['signed_apk']['path']==str(RELEASE/'sign-r1/hepta-local-0.568766029.0-hcsn-local-bg.apk')
      and binding['signed_apk']['bytes']==110207648 and binding['signed_apk']['sha256']==SIGNED029_SHA,'actual signed029 required')
 need(signing['version_code']==568766029 and signing['version_name']=='0.568766029.0-hcsn-local-bg'
      and signing['certificate_sha256']==CERT and signing['qualification_ready'] is True
      and signing['application_id']==PKG and signing['schema']=='hepta.hcsn029.functional-android-signing-input.v1'
      and signing['output_dir']==str(RELEASE/'sign-r1') and signing['package_scope']==FUNCTIONAL_SCOPE
      and signing['source_restoration_claimed'] is False,'actual029 functional signing identity required')
 for k in ('aapt2','java','apksigner'):need(binding['tools'][k]==signing['tools'][k],'signing tool differs')
 need(signed['schema']=='hepta.hcsn029.functional-signed-apk.v1' and signed['passed'] is True and signed['signed'] is True
      and signed['signer_invocations']==1 and signed['input_sha256']==binding['signature_input']['sha256']
      and signed['actual_signed_apk']==binding['signed_apk'] and signed['certificate_sha256']==CERT
      and signed['original_payload_unchanged'] is True and signed['no_internet_permission'] is True
      and signed['phone_operations']==0 and signed['automatic_retry'] is False and signed['package_scope']==FUNCTIONAL_SCOPE,
      'actual single same-certificate029 signing required')
 need(build['schema']=='hepta.029.functional-flight-async-build.v1' and build['passed'] is True
      and build['version_code']==568766029 and build['version_name']=='0.568766029.0-hcsn-local-bg'
      and build['package_scope']==FUNCTIONAL_SCOPE and build['unsigned_apk_built'] is True
      and build['minimum_android_api']==31 and build['target_android_api']==35
      and build['signed'] is False and build['installed'] is False and build['phone_operations']==0
      and build['original_inputs_unchanged'] is True and build['business_phone_qualified'] is False
      and build['main028_class_preserved'] is True and build['prepared_input_overlays_preserved'] is True
      and build['prepared_input_overlay_count']==8 and build['source_restoration_claimed'] is False,'actual functional029 HOST build required')
 need({k:build['apk'][k] for k in ('path','bytes','sha256')}==metadata_pin(signing['unsigned_apk'])
      and build['apk']['signed'] is False,'exact unsigned APK linkage required')
 return {'serial':parent['serial'],'boot_id':parent['boot_id']}

def require_current_release(binding,identity,released,state,quiet):
 need(binding['current_release_state']==RELEASE_STATE and binding['current_release_result']==RELEASE_RESULT
      and binding['current_release_quiescence']==RELEASE_QUIESCENCE,'actual E1 release evidence required')
 need(released['schema']=='hepta.ordinary-owned-ui.v1.result' and released['command']=='release'
      and released['passed'] is True and released['owned_release_verified'] is True
      and released['operation_lock_acquired'] is True and released['state']==RELEASE_STATE
      and state['status']=='OWN_HELPER_DISPLAY_TASK_ABSENCE_VERIFIED' and state['released'] is True,'independent release absence required')
 current=released['installed_current']
 need(current['serial']==identity['serial'] and current['phone_boot']==identity['boot_id']
      and current['apk_sha256']==OLD_APK_SHA and current['version_code']==568766028
      and current['version_name']=='0.568766028.0-hcsn-local-bg' and current['uid']==USERS[0]
      and state['apk_sha256']==OLD_APK_SHA and state['phone_boot']==identity['boot_id'],'released actual028 identity differs')
 need(state['start_attempted'] is True and state['business_start_observed'] is True
      and state.get('business_task_id') is None and state['general_task_id']=='e0314979578040ad85d4a3004616ea81'
      and state['selection_mode']=='general' and state['target_package']=='ctrip.android.view' and state['target_user']==10
      and state['expected_profile']==GPU_RUNTIME['model_profile'] and state['expected_compute']=='gpu','actual E1 GPU/Ctrip scope required')
 business=released['business']
 need(business['domain']=='hepta.general-app-controller-state.v1' and business['task_id']==state['general_task_id']
      and business['owner_sha256']==state['instruction_sha256'] and business['phase']=='terminal'
      and business['start_observed'] is True and business['business_started'] is True and business['active'] is False
      and business['cleanup_known'] is True and business['goal_verified'] is False
      and business['error']=='HCSN_SEARCH_REQUEST_RETIRED_OR_CHANGED' and business['recovered_current_absence'] is False
      and business['target']['package']=='ctrip.android.view' and business['target']['user']==10
      and business['legacy_control_synthesized'] is False and business['tool_workflow_claimed_complete'] is False,
      'actual E1 business cleanup and original failure must remain explicit')
 need(released['app_cleanup_claimed'] is False and type(state['hepta_ui_inputs']) is int and state['hepta_ui_inputs']==1,
      'outer release must not relabel business cleanup or Start history')
 for k in ('main_screen_inputs','cover_screen_inputs','business_app_inputs','host_external_model_requests','direct_private_mutations'):need(released[k]==0,'release out-of-scope operation')
 for k in ('old_history_reconstructed','missing_history_declared_pass','automatic_retry','other_tasks_modified'):need(released[k] is False,'release changed history or scope')
 need(released['operation_lock_wait']['original_deadline_extended'] is False
      and released['operation_lock_wait']['phone_commands_retried'] is False,'release deadline/retry changed')
 need(quiet['schema']=='hepta.ordinary-owned-release-quiescence.v1'
      and quiet['generation']==state['generation'] and quiet['display_id']==state['display_id']
      and quiet['current_absence_verified'] is True and quiet['deadline_extended'] is False
      and quiet['request_repeated'] is False and len(quiet['samples'])>=2,'same independent release quiescence required')
 for row in quiet['samples'][-2:]:
  need(row['display_absent'] is True and row['task_and_recents_absent'] is True and row['helper_process_absent'] is True,'owned resources not absent')
 return {'release_result':binding['current_release_result'],'release_state':RELEASE_STATE,
  'quiescence':binding['current_release_quiescence'],'historical_owned_release_verified':True,
  'original_business_goal_verified':False,'original_business_error':business['error'],'current_live_idle_verified':False}

def configure_upgrade(binding):
 global SERIAL,BOOT,SELECTION_API
 need(type(binding) is dict and set(binding)==UPGRADE_KEYS,'closed ordinary029 binding required')
 parent_pin=metadata_pin(binding['parent_install_binding'])
 need(parent_pin==PARENT_INSTALL_BINDING,'fixed actual028 binding required')
 parent=decode(pinned(parent_pin));signing=decode(pinned(metadata_pin(binding['signature_input'])))
 signed=decode(pinned(metadata_pin(binding['signature_result'])));build=decode(pinned(metadata_pin(binding['build_result'])))
 identity=require_upgrade_metadata(binding,parent,signing,signed,build)
 parent_install=require_parent_install(binding,parent,decode(pinned(metadata_pin(binding['parent_install_result']))),identity)
 require_gpu_runtime(pinned(metadata_pin(binding['runtime_config'])))
 pinned(RELEASE_DRIVER)
 release_proof=require_current_release(binding,identity,decode(pinned(metadata_pin(binding['current_release_result']))),
  decode(pinned(metadata_pin(binding['current_release_state']))),decode(pinned(metadata_pin(binding['current_release_quiescence']))))
 gate_pin=metadata_pin(binding['functional_successor_gate'])
 need(gate_pin==FUNCTIONAL_GATE,'exact actual029 functional gate required')
 gate=module(gate_pin,'hepta029_installer_readonly_successor')
 proof=gate.verify_actual029({'build_result':binding['build_result'],'sign_result':binding['signature_result'],
  'signing_input':binding['signature_input'],'signed_apk':binding['signed_apk']})
 need(proof['passed'] is True and proof['phone_operations']==0 and proof['current_phone_idle_verified'] is False
      and proof['functional_scope']['scope']==FUNCTIONAL_SCOPE and proof['functional_scope']['business_phone_qualified'] is False,
      'HOST-only qualified functional proof required')
 for pin in binding['evidence'].values():pinned(pin)
 selection=original_selection_api(binding['dependencies']['ordinary_task_driver.py'])
 SERIAL=identity['serial'];BOOT=identity['boot_id'];SELECTION_API=selection
 return {'schema':'hepta.029.normal-functional-upgrade-host-lineage.v1','signed_input_sha256':binding['signature_input']['sha256'],
  'signed_apk':binding['signed_apk'],'runtime_config':binding['runtime_config'],'runtime_semantics':GPU_RUNTIME,
  'functional_successor':proof,'actual_parent_install':parent_install,'latest_owned_release':release_proof,
  'instrumentation_unknown_cleanup_latch':str(NPU_UNKNOWN_CLEANUP),'latch_must_be_absent_before_any_phone_command':True,
  'original_live_idle_guard_required':True,'current_live_idle_verified':False,'repair_install_exception':False,
  'historical_cleanup_rewritten':False,'phone_operations':0}

def validate(binding):
    lineage=configure_upgrade(binding)
    need(binding['schema']==UPGRADE_SCHEMA and binding['serial']==SERIAL
         and binding['boot_id']==BOOT and binding['certificate_sha256']==CERT,'current device upgrade binding required')
    need(binding['installer']==reference(Path(__file__).resolve()),'installer source differs')
    for pin in binding['dependencies'].values():pinned(pin)
    for pin in binding['tools'].values():pinned(pin)
    for pin in binding['evidence'].values():pinned(pin)
    need(digest(pinned(binding['runtime_config']))==CONFIG_SHA,'config source differs')
    result=decode(pinned(binding['signature_result']))
    need(result['passed'] is True and result['signed'] is True and result['signer_invocations']==1
        and result['actual_signed_apk']==binding['signed_apk'] and result['certificate_sha256']==CERT
        and result['original_payload_unchanged'] is True and result['no_internet_permission'] is True,
        'actual same-key signed payload result required')
    pinned(binding['signed_apk'])
    with zipfile.ZipFile(binding['signed_apk']['path']) as archive:
        need(digest(archive.read('assets/hcsn/hcsn-razr-edit1.weights.bin'))==WEIGHT_SHA,'APK HCSN checkpoint differs')
    tools=binding['tools'];signature=subprocess.run([tools['java']['path'],'-cp',tools['apksigner']['path'],
        'com.android.apksigner.ApkSignerTool','verify','--verbose','--print-certs',binding['signed_apk']['path']],
        stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    need(signature.returncode==0 and re.findall(r'Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]+)',
        signature.stdout.decode())==[CERT],'actual signed certificate differs')
    badge=subprocess.run([tools['aapt2']['path'],'dump','badging',binding['signed_apk']['path']],
        stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    need(badge.returncode==0 and re.findall(r"(?m)^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",
        badge.stdout.decode())==[(PKG,'568766029','0.568766029.0-hcsn-local-bg')],'actual signed version differs')
    return {'certificate_stdout_sha256':digest(signature.stdout),'badging_stdout_sha256':digest(badge.stdout),'phone_operations':0,'upgrade_lineage':lineage}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binding',type=Path,required=True);parser.add_argument('--binding-sha256',required=True)
    parser.add_argument('--out',type=Path,required=True);modes=parser.add_mutually_exclusive_group(required=True)
    for name in ('check-only','preflight-only','install-once'):modes.add_argument('--'+name,action='store_true')
    args=parser.parse_args();need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B required')
    raw=read(args.binding);need(digest(raw)==args.binding_sha256,'reviewed binding differs')
    need(args.binding.is_relative_to(RELEASE) and args.out.is_relative_to(RELEASE) and args.out.resolve()==args.out
         and not args.out.exists() and args.out.parent.is_dir(),'new release output required')
    binding=decode(raw);host=validate(binding)
    mode=next(name for name in ('check-only','preflight-only','install-once') if getattr(args,name.replace('-','_')))
    if mode=='install-once':need(not (RELEASE/'INSTALL-EXECUTION-INTENT.json').exists(),'installation already attempted')
    args.out.mkdir(mode=0o700);runner=Runner(binding,args.out,mode);runner.r['host_validation']=host;runner.r['binding']=reference(args.binding)
    try:runner.run()
    except Exception as exc:
        runner.r.update(error_type=type(exc).__name__,error=str(exc));write_new(args.out/'ERROR.txt',traceback.format_exc().encode())
    finally:
        runner.r['finished_unix_ns']=time.time_ns();result=write_new(args.out/'RESULT.json',runner.r)
        if runner.fd is not None:os.close(runner.fd)
    print(json.dumps({'result':result,**{key:runner.r.get(key) for key in ('passed','installed','install_attempted','runtime_migrated','error')}},ensure_ascii=False))
    return 0 if runner.r['passed'] else 1

if __name__=='__main__':raise SystemExit(main())

