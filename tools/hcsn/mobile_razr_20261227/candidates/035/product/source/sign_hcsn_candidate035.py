#!/usr/bin/python3
"""Sign one reviewed HCSN APK with the existing key; no device I/O."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
import zipfile

TASK=Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
ENV_NAME='HEPTA_APK_SIGN_PASSWORD'
KEY_SHA='0f86268c380fff995670cefedcffce2a654267bc84d16e309fc2779c437549cf'
WEIGHT_SHA='cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced'
PRIVATE=Path('/home/qq/hepta-razr-568758292343/final-private-support-r1/signing')
LOADER={'path':str(PRIVATE/'inject_and_sign240.original.py'),'bytes':8899,
        'sha256':'e1f8da2b5f91cb78d17395d934e5f95866970b6b5d80204cf6de28e8979ab38f'}
SOURCE={'path':str(PRIVATE/'assemble_pocket4.original.py'),'bytes':28624,
        'sha256':'0fa33b3a63080094386f05575daa5817ca314dfbf7456d2148f66a46f1d6809f'}

def need(ok,message):
    if not ok: raise RuntimeError(message)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def read_regular(path,maximum=256*1024*1024,private=False):
    path=Path(path); before=path.lstat()
    need(path.is_absolute() and path.resolve()==path and stat.S_ISREG(before.st_mode)
         and before.st_nlink==1 and before.st_uid in (0,os.getuid())
         and before.st_size<=maximum,'canonical regular bounded file required')
    if private:
        need(before.st_uid==os.getuid() and stat.S_IMODE(before.st_mode)==0o600,
             'private file must be owned and mode 0600')
    raw=path.read_bytes(); after=path.lstat()
    need(len(raw)==before.st_size and all(getattr(before,k)==getattr(after,k)
         for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),
         'input changed while reading')
    return raw

def fixed(pin,private=False):
    raw=read_regular(pin['path'],private=private)
    need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'input pin differs')
    return raw

def ref(path):
    raw=read_regular(path)
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}

def publish(path,value):
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def inventory(path,exclude_signatures=False):
    result={}
    with zipfile.ZipFile(path) as archive:
        names=archive.namelist(); need(len(names)==len(set(names)),'duplicate APK members')
        for name in names:
            need(not name.startswith('/') and '..' not in Path(name).parts,'unsafe APK member')
            if exclude_signatures and re.fullmatch(
                    r'META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))',name.upper()): continue
            raw=archive.read(name); result[name]={'bytes':len(raw),'sha256':sha(raw)}
    return result

def credential_nodes():
    tree=ast.parse(fixed(LOADER,private=True))
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('need','credential')]
    need(len(nodes)==2 and {n.name for n in nodes}=={'need','credential'}
         and all(not n.decorator_list for n in nodes),'original AST loader differs')
    fixed(SOURCE,private=True)
    return nodes

def sandbox(value,tool_argv,output=None,key=None):
    argv=[value['tools']['bwrap']['path'],'--die-with-parent','--unshare-net',
          '--ro-bind','/','/','--tmpfs','/home','--tmpfs','/tmp','--dev','/dev','--proc','/proc']
    mounts=[(Path(p),False) for p in value['tool_roots']]+[(TASK,False)]
    if output is not None: mounts.append((output,True))
    if key is not None: mounts.append((key,False))
    made=set()
    for path,writable in mounts:
        need(path.is_absolute() and path.resolve()==path,'canonical mount required')
        for parent in reversed(path.parents):
            if str(parent) not in ('/','/home') and str(parent) not in made:
                argv+=['--dir',str(parent)]; made.add(str(parent))
        if path.is_dir() and str(path) not in made:
            argv+=['--dir',str(path)]; made.add(str(path))
        argv+=['--bind' if writable else '--ro-bind',str(path),str(path)]
    return argv+['--chdir',str(output or TASK),'--']+list(map(str,tool_argv))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True,type=Path)
    parser.add_argument('--input-sha256',required=True)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check-only',action='store_true'); mode.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B required')
    need(args.input.is_relative_to(TASK),'task-owned signing input required')
    raw=read_regular(args.input,262144); need(sha(raw)==args.input_sha256,'reviewed signing input differs')
    value=json.loads(raw)
    need(value['schema']=='hepta.hcsn035.functional-android-signing-input.v1'
         and value['version_code']==568766035 and value['version_name']=='0.568766035.0-hcsn-local-bg'
         and value['application_id']=='org.trillionnium.hepta.local'
         and value['certificate_sha256']==CERT and value['qualification_ready'] is True
         and value['package_scope']=='ACTUAL034_FRAMEWORK_WINDOW_PRE_NATIVE_HCSN_RECOVERY_AND_TYPED_NULLABLE_FOREIGN_ACTIVITY'
         and value['source_restoration_claimed'] is False,
         'reviewed HCSN035 identity required')
    output=Path(value['output_dir'])
    need(output==TASK/'release568766035-r1/sign-r1' and not output.exists(),
         'one new HCSN035 signing output required')
    need(output.parent.is_dir() and output.parent.resolve()==output.parent,'canonical release root required')
    key_pin=value['private_key']
    need(key_pin['bytes']==3534 and key_pin['sha256']==KEY_SHA
         and value['key_alias']=='hepta-local-debug','original key identity required')
    fixed(key_pin,private=True); nodes=credential_nodes()
    for pin in value['tools'].values(): fixed(pin)
    for pin in value['evidence'].values(): fixed(pin)
    functional=json.loads(fixed(value['evidence']['functional_verification']))
    expected={'schema':'hepta035.actual034-independent-verification.v1',
        'passed':True,'version_code':568766035,'version_name':'0.568766035.0-hcsn-local-bg',
        'package_scope':'ACTUAL034_FRAMEWORK_WINDOW_PRE_NATIVE_HCSN_RECOVERY_AND_TYPED_NULLABLE_FOREIGN_ACTIVITY',
        'candidate_apk':value['unsigned_apk'],'build_result':value['evidence']['actual035_build'],
        'source_restoration_claimed':False,'business_phone_qualified':False,
        'general_foundation_completion_claimed':False,'new_model_capability_claimed':False,
        'main_original_methods_preserved':True,'prepared_input_overlays_preserved':True,
        'prepared_input_overlay_count':8,'native_and_model_payloads_unchanged':True,
        'strict_abi_or_accessor_exemptions':0,'unchanged_existing_methods':188,
        'modified_existing_methods':11,'added_methods':30,'added_class_entries':4,
        'changed_class_entries':7,'unchanged_class_entries':2843,'candidate_class_count':2854,
        'new_class_method_count':23,'added_methods_existing_classes':7,
        'removed_private_static_migrated_signatures':4,'public_or_protected_methods_removed':0,
        'unchanged_apk_payloads':51,'candidate_apk_payload_count':54,
        'parent034_signature_qualification_revalidated':True,'original034_hia_class_bytes_preserved':True,
        'actual_method_inspection_executed_here':True,'compiled_manifest_only_version_changed':True,
        'original_deadlines_and_watchdogs_preserved':True,'phone_operations':0,'signed':False,'installed':False}
    need(all(key in functional and type(functional[key]) is type(want) and functional[key]==want
             for key,want in expected.items()),'independent functional verification required before signing')
    method=json.loads(fixed(functional['method_delta']))
    need(method['schema']=='hepta035.exact-method-and-metadata-qualification.v1' and method['passed'] is True
         and method['unchanged_existing_methods']==188 and method['modified_existing_methods']==11
         and method['added_methods']==30 and method['new_class_methods']==23
         and method['added_methods_existing_classes']==7 and method['removed_private_static_migrated_signatures']==4
         and method['public_or_protected_methods_removed']==0 and method['all_other_class_metadata_preserved'] is True
         and method['phone_operations']==0,'independently qualified exact method migration required')
    fixed(value['unsigned_apk']); payload=inventory(value['unsigned_apk']['path'])
    need(payload.get('assets/hcsn/hcsn-razr-edit1.weights.bin')=={'bytes':16432,'sha256':WEIGHT_SHA},
         'edited HCSN asset differs')
    need(payload==json.loads(fixed(value['payload_manifest'])),'reviewed APK payload differs')
    tools={key:pin['path'] for key,pin in value['tools'].items()}; commands=[]
    def run(label,argv,password=None,output_dir=None):
        fixed(value['unsigned_apk'])
        for pin in value['tools'].values(): fixed(pin)
        env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TMPDIR':'/tmp'}
        if password is not None: env[ENV_NAME]=password
        started=time.monotonic()
        try:
            done=subprocess.run(sandbox(value,argv,output_dir,Path(key_pin['path']) if password is not None else None),
                stdin=subprocess.DEVNULL,capture_output=True,env=env,timeout=120)
        finally: env.pop(ENV_NAME,None)
        need(len(done.stdout)<=4194304 and len(done.stderr)<=4194304,'tool output exceeded bound')
        commands.append({'label':label,'returncode':done.returncode,'elapsed_seconds':time.monotonic()-started,
            'stdout_bytes':len(done.stdout),'stdout_sha256':sha(done.stdout),
            'stderr_bytes':len(done.stderr),'stderr_sha256':sha(done.stderr),
            'network_disabled':True,'credential_values_exported':False})
        need(done.returncode==0,'standard tool failed: '+label)
        return done.stdout
    unsigned=Path(value['unsigned_apk']['path'])
    run('unsigned-alignment',[tools['zipalign'],'-c','-p','4',unsigned])
    badge=run('unsigned-badging',[tools['aapt2'],'dump','badging',unsigned]).decode()
    need(re.findall(r"(?m)^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",badge)
         ==[(value['application_id'],str(value['version_code']),value['version_name'])],'unsigned identity differs')
    permissions=run('unsigned-permissions',[tools['aapt2'],'dump','permissions',unsigned]).decode()
    need('android.permission.INTERNET' not in permissions,'unexpected INTERNET permission')
    if args.check_only:
        print(json.dumps({'schema':'hepta.hcsn035.functional-signing-preflight.v1','passed':True,'input_sha256':args.input_sha256,
            'signed':False,'signer_invocations':0,'credential_extracted':False,'phone_operations':0,'commands':commands}))
        return 0
    publish(output.parent/'SIGNING-EXECUTION-INTENT.json',{'schema':'hepta.hcsn035.functional-signing-once.v1',
        'input_sha256':args.input_sha256,'maximum_signer_invocations':1,'automatic_retry':False,
        'phone_operations':0,'started_unix_ns':time.time_ns()})
    output.mkdir(mode=0o700)
    report={'schema':'hepta.hcsn035.functional-signed-apk.v1','passed':False,'signed':False,'signer_invocations':0,
        'phone_operations':0,'automatic_retry':False,'input_sha256':args.input_sha256,'commands':commands,
        'credential_values_exported':False,'source_recipe_executed':False,
        'package_scope':'ACTUAL034_FRAMEWORK_WINDOW_PRE_NATIVE_HCSN_RECOVERY_AND_TYPED_NULLABLE_FOREIGN_ACTIVITY',
        'functional_verification':value['evidence']['functional_verification']}
    password=None; source_raw=None
    try:
        source_raw=fixed(SOURCE,private=True); scope={'ast':ast}
        exec(compile(ast.Module(body=nodes,type_ignores=[]),LOADER['path'],'exec'),scope)
        password,locations=scope['credential'](source_raw); source_raw=None
        need(locations=={'-storepass':227,'-keypass':227} and isinstance(password,str)
             and password and '\0' not in password,'original credential extraction differs')
        certificate=run('key-certificate',[tools['keytool'],'-exportcert','-alias',value['key_alias'],
            '-keystore',key_pin['path'],'-storepass:env',ENV_NAME],password,output)
        need(sha(certificate)==CERT,'original certificate differs')
        signed=output/'hepta-local-0.568766035.0-hcsn-local-bg.apk'
        publish(output/'SIGNER-INTENT.json',{'unsigned_apk':value['unsigned_apk'],
            'certificate_sha256':CERT,'maximum_invocations':1})
        report['signer_invocations']=1
        run('sign-once',[tools['java'],'-cp',tools['apksigner'],'com.android.apksigner.ApkSignerTool','sign',
            '--ks',key_pin['path'],'--ks-key-alias',value['key_alias'],'--ks-pass','env:'+ENV_NAME,
            '--key-pass','env:'+ENV_NAME,'--min-sdk-version','31','--v1-signing-enabled','true',
            '--v2-signing-enabled','true','--v3-signing-enabled','true','--v4-signing-enabled','false',
            '--out',signed,unsigned],password,output)
        password=None
        verified=run('signed-certificate',[tools['java'],'-cp',tools['apksigner'],
            'com.android.apksigner.ApkSignerTool','verify','--verbose','--print-certs','--min-sdk-version','31',signed],
            output_dir=output).decode()
        need(re.findall(r'Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]+)',verified)==[CERT],
             'signed certificate differs')
        run('signed-alignment',[tools['zipalign'],'-c','-p','4',signed],output_dir=output)
        need(inventory(signed,True)==payload,'signing changed application payload')
        for pin in value['evidence'].values(): fixed(pin)
        report.update(passed=True,signed=True,actual_signed_apk=ref(signed),certificate_sha256=CERT,
            original_payload_unchanged=True,no_internet_permission=True,business_phone_qualified=False)
    except Exception as failure:
        report.update(error_type=type(failure).__name__,error='SIGNING_FAILED_NO_AUTOMATIC_RETRY')
    finally: password=None; source_raw=None
    report['finished_unix_ns']=time.time_ns(); publish(output/'RESULT.json',report)
    print(json.dumps({key:report.get(key) for key in ('passed','signed','actual_signed_apk','error','signer_invocations')}))
    return 0 if report['passed'] else 1

if __name__=='__main__':
    try: sys.exit(main())
    except Exception as failure:
        print(json.dumps({'passed':False,'error':'SIGNING_PREFLIGHT_FAILED','error_type':type(failure).__name__,
            'phone_operations':0,'credential_values_exported':False}))
        sys.exit(1)

