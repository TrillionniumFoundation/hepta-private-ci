#!/usr/bin/python3
"""One ordinary same-key functional HCSN 032 to 034 upgrade; preserve current configuration.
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

TASK=Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
RELEASE=TASK/'release568766034-r1'
PKG='org.trillionnium.hepta.local'
SERIAL=None
BOOT=None
TRANSPORT='192.168.0.3:45001'
HARDWARE_SERIAL='ZY22LS7WZT'
EXPECTED_BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
WEIGHT_SHA='cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced'
OLD_APK_SHA='7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'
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
        self.prefix=[binding['tools']['adb']['path'],'-H','127.0.0.1','-P','5037','-s',TRANSPORT]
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
        hardware=subprocess.run(self.prefix+['shell','getprop ro.serialno'],
            stdin=subprocess.DEVNULL,capture_output=True,timeout=15)
        need(hardware.returncode==0 and hardware.stdout.decode().strip()==SERIAL==HARDWARE_SERIAL,
             'wireless endpoint hardware serial changed')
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
        result={'general_preferences':None if general is None else {'bytes':len(general),'sha256':digest(general)},'choice_files':{},'explicit_profile_choice_files':{}}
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
            explicit_relative='files/explicit-profile-choice.v2.json'
            explicit_script='cd '+shlex.quote(base)+' || exit 42; [ ! -L '+shlex.quote(base)+' ] || exit 41; '
            explicit_script+='[ "$(stat -c %u .)" = '+str(uid)+' ] || exit 43; if [ -e files ] || [ -L files ]; then [ -d files ] && [ ! -L files ] || exit 41; fi; '
            explicit_script+='if [ -f '+explicit_relative+' ] && [ ! -L '+explicit_relative+' ]; then head -c 49153 '+explicit_relative+'; '
            explicit_script+='elif [ -e '+explicit_relative+' ] || [ -L '+explicit_relative+' ]; then exit 41; else exit 40; fi'
            explicit_args=['run-as',PKG]+(['--user',str(user)] if user else [])+['sh','-c',explicit_script]
            explicit_name=label+'-explicit-choice-u'+str(user)
            _,explicit_rc=self.call(explicit_name,explicit_args,False)
            explicit_raw=(self.out/(explicit_name+'.stdout')).read_bytes()
            need(explicit_rc in (0,40) and (explicit_rc!=40 or explicit_raw==b'') and len(explicit_raw)<=49152,
                 'bounded explicit profile choice snapshot failed')
            result['explicit_profile_choice_files'][str(user)]=None if explicit_rc==40 else {'bytes':len(explicit_raw),'sha256':digest(explicit_raw)}
        return result

    def accessibility_connected(self,label,expected_settings):
     api=module(self.b['accessibility_binding_gate'],'hepta030_live_accessibility_parser_'+label.replace('-','_'))
     current_settings=self.accessibility(label+'-settings')
     need(current_settings==expected_settings,'accessibility settings changed before binding observation')
     manager,_=self.call(label+'-manager',['dumpsys','accessibility'])
     service,_=self.call(label+'-service',['dumpsys','activity','services',PKG])
     result=api.require_connected(manager,service,current_settings)
     result['manager_dump']=reference(self.out/(label+'-manager.stdout'))
     result['activity_service_dump']=reference(self.out/(label+'-service.stdout'))
     result['fresh_phone_observation']=True
     pinned(self.b['accessibility_binding_gate']);self.lock_check()
     return result

    def run(self):
        if self.mode=='check-only':self.r['passed']=True;return
        self.fd=os.open(LOCK,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC);self.lock_check();self.boot_check()
        guard=self.guards();guard['scoped_users']('before')
        self.r['identity_before']=self.identity('identity-before',568766032,'0.568766032.0-hcsn-local-bg',OLD_APK_SHA)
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
        need(self.identity('identity-preinstall',568766032,'0.568766032.0-hcsn-local-bg',OLD_APK_SHA)==self.r['identity_before'],
            'preinstall identity changed');self.no_runtime_pending('pending-preinstall')
        self.r['accessibility_binding_before']=self.accessibility_connected('binding-preinstall',settings)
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
        self.r['identity_after']=self.identity('identity-after',568766034,'0.568766034.0-hcsn-local-bg',self.b['signed_apk']['sha256'])
        self.r['install_outcome']='PACKAGE_IDENTITY_OBSERVED';self.progress()
        need(self.preferences(guard,'preferences-after-install')==preferences,'upgrade changed saved preferences')
        need(self.current_selection(guard,'selection-after-install')==selection,'upgrade changed saved target selection')
        need(self.accessibility('accessibility-after-install')==settings,'upgrade changed accessibility settings')
        self.no_runtime_pending('pending-after')
        self.r['accessibility_binding_after']=self.accessibility_connected('binding-after-install',settings)
        self.r['census_final']=guard['readonly_census']('census-final');self.boot_check();pinned(self.b['signed_apk'])
        self.r.update(passed=True,main_screen_observation_preserved=True,other_preferences_preserved=True,
          accessibility_settings_preserved=True,runtime_config_preserved=True,accessibility_binding_verified=True,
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




# Actual032 ->034 lineage; all historical observations still require fresh phone checks.
# Final original032 recovery pins are frozen by this source generator.
UPGRADE_SCHEMA='hepta.hcsn.ordinary-package-upgrade034-binding.v1'
PARENT_INSTALL_BINDING={'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/INSTALL-BINDING.json', 'bytes': 12653, 'sha256': '30ae175c2d23526e17a5177bb4cbc80106b1e7df0d65f886ee310da97b6c19fd'}
PARENT_INSTALL_RESULT={'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/install-functional032-r1/RESULT.json', 'bytes': 207423, 'sha256': 'acafe974f91587f92654cf65a064f5d01cb861e15692cfcfd6e5608bb98a5293'}
PARENT_INSTALLER_SHA='f5ea3883fab99682aff41142d0a3c1abced6d2836df95eed49ee2df42b4c2d63'
SIGNED034_SHA='d44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f'
FUNCTIONAL_SCOPE='FUNCTIONAL_SELECTED_HISTORY_SCOPE_AND_HIA_OWNER'
FUNCTIONAL_GATE={'path': '/home/qq/hepta-razr-7981e29f-unified034-r1/source-gate-r1/controller_factory_functional_gate034.py', 'bytes': 12979, 'sha256': '89e7bb9be0540c42108ca95d568f393a6157d92e99e14a0b3a5961a37235a1c6'}
HISTORICAL_ACCESSIBILITY_RELEASE_STATE={'path': '/home/qq/hepta-razr-d1b5e200-controller029-readonly-r1/source-r2/sessions/readonly029-calculator-r1/entry-1798845516990795369-release/STATE-AFTER.json', 'bytes': 19968, 'sha256': 'cfd82dc41a971ed51a3056447cf3a28b6f579d160b9ad084ee60d5022653841f'}
RUNTIME_SNAPSHOT={'path': '/home/qq/hepta-razr-d1b5e200-controller029-r1/accessibility-hepta-restore-once-r1/after-domain-prefs-0-0.stdout', 'bytes': 365, 'sha256': 'de7fae87a15164f7372e50b5c05525bdac961ff4cb8395a28a9342a5cda9843e'}
ACCESSIBILITY_RESTORATION={'path': '/home/qq/hepta-razr-d1b5e200-controller029-r1/accessibility-hepta-restore-once-r1/RESULT.json', 'bytes': 104379, 'sha256': '63608b813a8c33c758be72a0eb30ee383fc2e0d264ddd1f04c9fe31183e4d5a8'}
ACCESSIBILITY_MANAGER_FIXTURE={'path': '/home/qq/hepta-razr-d1b5e200-controller029-r1/accessibility-hepta-restore-once-r1/accessibility-after.stdout', 'bytes': 15244, 'sha256': '1e31f5e7fbf90b284dd4b7c068d38f9fcc42bf69f8577795ffe66808cbd272fd'}
ACCESSIBILITY_SERVICE_FIXTURE={'path': '/home/qq/hepta-razr-d1b5e200-controller029-r1/accessibility-hepta-restore-once-r1/services-after-0.stdout', 'bytes': 35541, 'sha256': '91ae79c9c32618184119c405e01ae9cb715b1402a7a6610fecdb845c0886cdde'}
ACCESSIBILITY_MODULE={'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product030-monitor-completion-r1/installer-source-r1/accessibility_binding030.py', 'bytes': 7611, 'sha256': 'b0ea092f0c06d6988e19fb89ea08e3778d71a15e0e29df6d25f0c9c3649e185a'}
NPU_UNKNOWN_CLEANUP=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/INSTRUMENTATION-UNKNOWN-CLEANUP.json')
GPU_RUNTIME={'schema':'hepta.local-runtime.hcsn.v1','model_profile':'hepta-hcsn-razr-edit1-gles',
 'compute':'gpu','checkpoint_sha256':WEIGHT_SHA,'edit_epoch':1,'feature_abi':'hepta.razr.hcsn.features32.v1',
 'input_features':32,'state_values':64,'output_heads':28,'worker_threads':1}
UPGRADE_KEYS=set(["accessibility_binding_gate","accessibility_restoration","boot_id","build_result","certificate_sha256","dependencies","evidence","functional_successor_gate","installer","original_owner_recovery","parent_install_binding","parent_install_result","recovery_verifier","runtime_config","schema","serial","signature_input","signature_result","signed_apk","tools","transport"])
SELECTION_API=None
RECOVERY_VERIFIER={'path': '/home/qq/hepta-razr-7981e29f-recovery-r1/r4/continue_recovery032.py', 'bytes': 38844, 'sha256': 'ff526b44a340189091f0f2862c57b4980f5211db2128d61ecf3ca0e9c73d87aa'}
RECOVERY_PROOF={'path': '/home/qq/hepta-razr-7981e29f-recovery-r1/r4/archive-RESULT.json', 'bytes': 214491, 'sha256': '676c4208bb5a58e081eb9b464f750689f4ef76594adcd83984c0b8b9a72a1b88'}



RECOVERY_SCHEMA='hepta.calculator032.dormant-and-journal-continuation.v4'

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
      'actual032 successful install record required')
 need(installed['schema']=='hepta.hcsn.package-upgrade-result.v1' and installed['passed'] is True
      and installed['installed'] is True and installed['install_attempted'] is True and installed['mode']=='install-once'
      and installed['install_outcome']=='PACKAGE_IDENTITY_OBSERVED' and installed['signed_apk']==parent['signed_apk'],
      'actual032 package installation did not complete')
 after=installed['identity_after']
 need(after['serial']==identity['serial'] and after['boot_id']==identity['boot_id']
      and after['sha256']==OLD_APK_SHA and after['version_code']==568766032
      and after['version_name']=='0.568766032.0-hcsn-local-bg','actual032 installed identity differs')
 for key in ('accessibility_settings_preserved','other_preferences_preserved','runtime_config_preserved','selection_preserved','main_screen_observation_preserved'):
  need(installed[key] is True,'parent installation did not preserve '+key)
 for key in ('android_inputs','activity_launches','task_deletions','old_model_files_deleted'):need(type(installed[key]) is int and installed[key]==0,'parent install exceeded scope')
 for key in ('runtime_migrated','runtime_migration_attempted','automatic_retry','package_data_cleared'):need(installed[key] is False,'parent install changed runtime or package data')
 return {'install_result':PARENT_INSTALL_RESULT,'historical_installed032_verified':True,'current_live_idle_verified':False}

def require_upgrade_metadata(binding,parent,signing,signed,build):
 need(type(binding) is dict and set(binding)==UPGRADE_KEYS and binding['schema']==UPGRADE_SCHEMA,'closed ordinary034 binding required')
 need(parent['schema']=='hepta.hcsn.ordinary-package-upgrade032-binding.v1'
      and parent['installer']['bytes']==44441 and parent['installer']['sha256']==PARENT_INSTALLER_SHA
      and parent['signed_apk']['sha256']==OLD_APK_SHA,'actual installed030 lineage required')
 need(type(parent['serial']) is str and re.fullmatch('[A-Za-z0-9._:-]+',parent['serial'])
      and type(parent['boot_id']) is str and re.fullmatch('[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',parent['boot_id']),
      'original private device identity required')
 need(binding['serial']==parent['serial'] and binding['boot_id']==parent['boot_id']
      and binding['certificate_sha256']==parent['certificate_sha256']==CERT
      and binding['serial']==HARDWARE_SERIAL and binding['boot_id']==EXPECTED_BOOT
      and binding['transport']==TRANSPORT,'same hardware boot certificate and fixed wireless transport required')
 need(binding['dependencies']==parent['dependencies'] and binding['tools']==parent['tools'],'original guards/tools changed')
 need(binding['runtime_config']==RUNTIME_SNAPSHOT,'actual restored GPU runtime snapshot required')
 need(binding['evidence']==signing['evidence'] and binding['build_result']==signing['evidence']['actual034_build'],'signing evidence closure differs')
 need(binding['signature_input']['path']==str(RELEASE/'SIGNING-INPUT.json')
      and binding['signature_result']['path']==str(RELEASE/'sign-r1/RESULT.json')
      and binding['signed_apk']['path']==str(RELEASE/'sign-r1/hepta-local-0.568766034.0-hcsn-local-bg.apk')
      and binding['signed_apk']['bytes']==110240416 and binding['signed_apk']['sha256']==SIGNED034_SHA,'actual signed032 required')
 need(signing['version_code']==568766034 and signing['version_name']=='0.568766034.0-hcsn-local-bg'
      and signing['certificate_sha256']==CERT and signing['qualification_ready'] is True
      and signing['application_id']==PKG and signing['schema']=='hepta.hcsn034.functional-android-signing-input.v1'
      and signing['output_dir']==str(RELEASE/'sign-r1') and signing['package_scope']==FUNCTIONAL_SCOPE
      and signing['source_restoration_claimed'] is False,'actual034 functional signing identity required')
 for k in ('aapt2','java','apksigner'):need(binding['tools'][k]==signing['tools'][k],'signing tool differs')
 need(signed['schema']=='hepta.hcsn034.functional-signed-apk.v1' and signed['passed'] is True and signed['signed'] is True
      and signed['signer_invocations']==1 and signed['input_sha256']==binding['signature_input']['sha256']
      and signed['actual_signed_apk']==binding['signed_apk'] and signed['certificate_sha256']==CERT
      and signed['original_payload_unchanged'] is True and signed['no_internet_permission'] is True
      and signed['phone_operations']==0 and signed['automatic_retry'] is False and signed['package_scope']==FUNCTIONAL_SCOPE,
      'actual single same-certificate032 signing required')
 need(build['schema']=='hepta.034.functional-selected-history-scope-build.v1' and build['passed'] is True
      and build['version_code']==568766034 and build['version_name']=='0.568766034.0-hcsn-local-bg'
      and build['package_scope']==FUNCTIONAL_SCOPE and build['unsigned_apk_built'] is True
      and build['minimum_android_api']==31 and build['target_android_api']==35
      and build['signed'] is False and build['installed'] is False and build['phone_operations']==0
      and build['original_inputs_unchanged'] is True and build['business_phone_qualified'] is False
      and build['main_original_methods_preserved'] is True and build['prepared_input_overlays_preserved'] is True
      and build['prepared_input_overlay_count']==8 and build['source_restoration_claimed'] is False,'actual functional034 HOST build required')
 need({k:build['apk'][k] for k in ('path','bytes','sha256')}==metadata_pin(signing['unsigned_apk'])
      and build['apk']['signed'] is False,'exact unsigned APK linkage required')
 return {'serial':parent['serial'],'boot_id':parent['boot_id']}

def require_current_release(binding,identity):
 # Only the independently verified final archive resolves the original032 owner.
 need(metadata_pin(binding['recovery_verifier'])==RECOVERY_VERIFIER
      and metadata_pin(binding['original_owner_recovery'])==RECOVERY_PROOF,
      'FROZEN_ACTUAL_CALCULATOR032_RECOVERY_REFERENCES_REQUIRED')
 original_source=pinned(RECOVERY_VERIFIER);original_proof=pinned(RECOVERY_PROOF)
 recovered=decode(original_proof)
 api=module(RECOVERY_VERIFIER,'hepta032_actual_calculator_continuation_verifier')
 need(api.SCHEMA==RECOVERY_SCHEMA and str(api.ROOT/'archive-RESULT.json')==RECOVERY_PROOF['path'],
      'ONLY_FINAL_ORIGINAL_CALCULATOR032_ARCHIVE_PROOF')
 import contextlib,io
 capture=io.StringIO()
 with contextlib.redirect_stdout(capture):verified_code=api.verify()
 need(type(verified_code)is int and verified_code==0,'ACTUAL_ORIGINAL_CALCULATOR032_VERIFICATION')
 verified=decode(capture.getvalue().encode('utf-8'))
 need(type(verified)is dict and verified.get('schema')==RECOVERY_SCHEMA+'.verification'
      and verified.get('passed')is True and verified.get('cleanup_known')is True
      and verified.get('old_failure_preserved')is True and verified.get('result')==RECOVERY_PROOF
      and type(verified.get('phone_calls'))is int and verified['phone_calls']==0
      and type(verified.get('physical_inputs'))is int and verified['physical_inputs']==0,
      'COMPLETE_PURE_HOST_RECOVERY_VERIFICATION')
 expected={'hardware_serial':HARDWARE_SERIAL,'phone_boot':identity['boot_id'],
      'apk_sha256':OLD_APK_SHA,'task_id':'d67be830b9f74c21b53f85d96575b074',
      'generation':'a267aa8b-6379-4a5f-a24a-a63fdb6e71cd',
      'once_id':'24409aac7e32bf053600e2f3b9d66246fbda6eaaee865c3ec1ef3c25273955fb',
      'old_owner_pid':16344,'old_owner_start_ticks':95352323,'inner_display_id':1059}
 need(identity['serial']==HARDWARE_SERIAL and identity['boot_id']==EXPECTED_BOOT
      and recovered.get('schema')==RECOVERY_SCHEMA+'.archive' and recovered.get('passed')is True
      and all(type(recovered.get(k))is type(v)and recovered[k]==v for k,v in expected.items()),
      'EXACT_ORIGINAL_OWNER_HARDWARE_BOOT_PRODUCT_AND_SCOPE')
 need(all(recovered.get(k)is True for k in('resources_released','journal_retired','cleanup_known'))
      and all(recovered.get(k)is False for k in('session_state_written','old_failures_rewritten','npu_latch_touched','business_goal_verified','automatic_retry'))
      and all(type(recovered.get(k))is int and recovered[k]==0 for k in('UI_inputs','cleanup_requests_dispatched','wrapper_signals','phone_app_launches')),
      'ACTUAL_RELEASE_AND_ARCHIVE_WITHOUT_REWRITTEN_HISTORY')
 need(recovered.get('source')==RECOVERY_VERIFIER and pinned(RECOVERY_VERIFIER)==original_source
      and pinned(RECOVERY_PROOF)==original_proof,'RECOVERY_SOURCE_AND_PROOF_UNCHANGED')
 return {'schema':'hepta.034.original-calculator032-recovery-handoff.v1','passed':True,
      'verifier_source':RECOVERY_VERIFIER,'actual_archive_result':RECOVERY_PROOF,'verified_original_recovery':verified,
      'current_phone_idle_verified':False,'fresh_installer_idle_and_accessibility_guards_required':True,
      'old_failed_normal_cleanup_rewritten':False,'phone_operations':0}

def require_accessibility_restoration(binding):
 need(binding['accessibility_restoration']==ACCESSIBILITY_RESTORATION
      and binding['accessibility_binding_gate']==ACCESSIBILITY_MODULE,'frozen actual accessibility inputs required')
 restored=decode(pinned(ACCESSIBILITY_RESTORATION))
 need(restored['schema']=='hepta.restore-requested-local-accessibility.v1' and restored['passed'] is True
      and restored['complete_idle_after'] is True and restored['preferences_preserved'] is True
      and restored['physical_observation_preserved'] is True and restored['other_services_removed'] is False
      and restored['settings_restored'] is True and restored['setting_write_attempted'] is True
      and restored['automatic_retry'] is False and restored['main_screen_inputs']==0 and restored['cover_screen_inputs']==0
      and restored['previous_helper_release']==HISTORICAL_ACCESSIBILITY_RELEASE_STATE,'actual one-time root restoration required')
 need(restored['after']['preferences']==restored['before']['preferences']
      and restored['after']['preferences']['0:files/model/runtime-config.json']==CONFIG_SHA,'restoration changed runtime/preferences')
 for label,pin in [('accessibility-after',ACCESSIBILITY_MANAGER_FIXTURE),('services-after-0',ACCESSIBILITY_SERVICE_FIXTURE)]:
  rows=[r for r in restored['commands'] if r['label']==label]
  need(len(rows)==1 and rows[0]['returncode']==0 and rows[0]['stdout']==pin,'actual restored binding command linkage differs')
 api=module(ACCESSIBILITY_MODULE,'hepta030_historical_accessibility_parser')
 proof=api.require_connected(pinned(ACCESSIBILITY_MANAGER_FIXTURE).decode(),pinned(ACCESSIBILITY_SERVICE_FIXTURE).decode(),
       {'0:enabled_accessibility_services':restored['settings_after'],'0:accessibility_enabled':'1'})
 need(proof['passed'] is True and proof['owner_uid']==USERS[0]
      and proof['settings_only_evidence_accepted'] is False,'actual original restored binding required')
 return {'restoration_result':ACCESSIBILITY_RESTORATION,'source':ACCESSIBILITY_MODULE,
   'historical_connected_proof':proof,'fresh_preinstall_and_postinstall_binding_required':True,
   'current_phone_binding_verified':False,'service_settings_changed_here':False}

def configure_upgrade(binding):
 global SERIAL,BOOT,SELECTION_API
 need(type(binding) is dict and set(binding)==UPGRADE_KEYS,'closed ordinary034 binding required')
 parent_pin=metadata_pin(binding['parent_install_binding'])
 need(parent_pin==PARENT_INSTALL_BINDING,'fixed actual032 binding required')
 parent=decode(pinned(parent_pin));signing=decode(pinned(metadata_pin(binding['signature_input'])))
 signed=decode(pinned(metadata_pin(binding['signature_result'])));build=decode(pinned(metadata_pin(binding['build_result'])))
 identity=require_upgrade_metadata(binding,parent,signing,signed,build)
 parent_install=require_parent_install(binding,parent,decode(pinned(metadata_pin(binding['parent_install_result']))),identity)
 require_gpu_runtime(pinned(metadata_pin(binding['runtime_config'])))
 accessibility_proof=require_accessibility_restoration(binding)
 release_proof=require_current_release(binding,identity)
 gate_pin=metadata_pin(binding['functional_successor_gate'])
 need(gate_pin==FUNCTIONAL_GATE,'exact actual034 functional gate required')
 gate=module(gate_pin,'hepta034_installer_readonly_successor')
 proof=gate.verify_actual034({'build_result':binding['build_result'],'sign_result':binding['signature_result'],
  'signing_input':binding['signature_input'],'signed_apk':binding['signed_apk']})
 need(proof['passed'] is True and proof['phone_operations']==0 and proof['current_phone_idle_verified'] is False
      and proof['functional_scope']['scope']==FUNCTIONAL_SCOPE and proof['functional_scope']['business_phone_qualified'] is False,
      'HOST-only qualified functional proof required')
 for pin in binding['evidence'].values():pinned(pin)
 selection=original_selection_api(binding['dependencies']['ordinary_task_driver.py'])
 SERIAL=identity['serial'];BOOT=identity['boot_id'];SELECTION_API=selection
 return {'schema':'hepta.034.normal-functional-upgrade-host-lineage.v1','signed_input_sha256':binding['signature_input']['sha256'],
  'signed_apk':binding['signed_apk'],'runtime_config':binding['runtime_config'],'runtime_semantics':GPU_RUNTIME,
  'functional_successor':proof,'actual_accessibility_restoration':accessibility_proof,'actual_parent_install':parent_install,'original_calculator_owner_recovery':release_proof,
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
        badge.stdout.decode())==[(PKG,'568766034','0.568766034.0-hcsn-local-bg')],'actual signed version differs')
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

