#!/usr/bin/python3
"""One ordinary same-key HCSN 022 to 023 upgrade; preserve current configuration.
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
RELEASE=TASK/'release568766023-r1'
PKG='org.trillionnium.hepta.local'
SERIAL='ZY22LS7WZT'
BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
WEIGHT_SHA='cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced'
OLD_APK_SHA='c3db897fe2ef5e06d736afcfa56ce4bb7d459de0ebe430812cd94bbcc0be321c'
CONFIG_SHA='6ad6b35e32a88a9b7f3d5916e24a5df0738edc19b22b2eb0130c6738d0ccf91c'
DRIVER_SHA='9d6c5308e61d58f4d6736e55c00069f84ad11265f25f5a6e5ac16998018f1f66'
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
    pinned(pin);spec=importlib.util.spec_from_file_location(name,pin['path'])
    value=importlib.util.module_from_spec(spec);sys.modules[name]=value;spec.loader.exec_module(value)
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


    def run(self):
        if self.mode=='check-only':self.r['passed']=True;return
        self.fd=os.open(LOCK,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC);self.lock_check();self.boot_check()
        guard=self.guards();guard['scoped_users']('before')
        self.r['identity_before']=self.identity('identity-before',568766022,'0.568766022.0-hcsn-local-bg',OLD_APK_SHA)
        self.r['census_before']=guard['readonly_census']('census-before');self.no_runtime_pending('pending-before')
        preferences=self.preferences(guard,'preferences-before')
        need(preferences['0:'+PREFERENCES[0]]=={'bytes':758,'sha256':CONFIG_SHA},'current HCSN runtime changed')
        settings=self.accessibility('accessibility-before');df,_=self.call('storage-before',['df','-Pk','/data'])
        need(int(df.splitlines()[-1].split()[3])*1024>=2*self.b['signed_apk']['bytes']+512*1024**2,'insufficient install space')
        self.r['census_preinstall']=guard['readonly_census']('census-preinstall')
        need(self.preferences(guard,'preferences-preinstall')==preferences,'preferences changed before installation')
        need(self.identity('identity-preinstall',568766022,'0.568766022.0-hcsn-local-bg',OLD_APK_SHA)==self.r['identity_before'],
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
        self.r['identity_after']=self.identity('identity-after',568766023,'0.568766023.0-hcsn-local-bg',self.b['signed_apk']['sha256'])
        self.r['install_outcome']='PACKAGE_IDENTITY_OBSERVED';self.progress()
        need(self.preferences(guard,'preferences-after-install')==preferences,'upgrade changed saved preferences')
        need(self.accessibility('accessibility-after-install')==settings,'upgrade changed accessibility settings')
        self.no_runtime_pending('pending-after')
        self.r['census_final']=guard['readonly_census']('census-final');self.boot_check();pinned(self.b['signed_apk'])
        self.r.update(passed=True,main_screen_observation_preserved=True,other_preferences_preserved=True,
          accessibility_settings_preserved=True,runtime_config_preserved=True,
          model_profile='hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business',compute='npu',
          in_memory_model_slot_directly_observed=False,package_data_cleared=False,old_llm_retirement_device_e2e=False)

def validate(binding):
    need(binding['schema']=='hepta.hcsn.package-upgrade-binding.v1' and binding['serial']==SERIAL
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
        badge.stdout.decode())==[(PKG,'568766023','0.568766023.0-hcsn-local-bg')],'actual signed version differs')
    return {'certificate_stdout_sha256':digest(signature.stdout),'badging_stdout_sha256':digest(badge.stdout),'phone_operations':0}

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

