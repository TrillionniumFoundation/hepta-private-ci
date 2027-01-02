#!/usr/bin/env python3
"""HOST factory for a controller bound to actual normal027 install records.
No signing, installation, ADB, controller execution, or phone lease is performed.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import types

SCHEMA = 'hepta.027-controller-host-factory.v1'
INPUT_SCHEMA = 'hepta.027-controller-host-factory-input.v1'
INSTALL_VERIFIER_PIN = (10496, '636dd315d5e30fd3ca3d03e4ec09429cfa6df69fb3ce819fd18371fc12b5ddbd')
SIGNATURE_ADAPTER_PIN = (1637, '5749d18530c34efd5ea65efcddb9bb3f36b4ea267382fd7f9312156b44399941')
PROTOCOL = 'hepta.ordinary-owned-ui.htp316-027.v1'
ROUTE = 'hepta.htp316.controller-evidence-route.v1'
SOURCE_NAMES = {
    'generator': 'generate_controller027.py', 'binder': 'bind_product027.py',
    'support': 'htp316_controller_support.py', 'fragment': 'driver_htp_block.py.inc',
    'signature_adapter': 'signature_jar027.py', 'packager': 'package027.py',
    'java_source_manifest': None, 'installer': 'install_hcsn_candidate027_028_r1.py',
}
INPUT_KEYS = {'schema', 'sources', 'install_result', 'install_binding', 'unsigned_complete',
              'java', 'apksigner', 'driver026', 'originals', 'route', 'protocol',
              'original_controller_dir', 'out'}

VERIFIED_BOOTSTRAP = (
    "import hashlib,pathlib,sys; p=pathlib.Path(sys.argv[1]); raw=p.read_bytes(); "
    "expected=(int(sys.argv[2]),sys.argv[3]); actual=(len(raw),hashlib.sha256(raw).hexdigest()); "
    "assert actual==expected, 'FACTORY_SOURCE_CHANGED_BEFORE_EXEC'; "
    "sys.argv=[str(p)]+sys.argv[4:]; "
    "exec(compile(raw,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})"
)

def need(ok, message):
    if not ok:raise ValueError('HTP027_FACTORY_' + message)

def digest(raw):return hashlib.sha256(raw).hexdigest()
def encoded(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def module_bytes(path, raw, name):
    value=types.ModuleType(name);value.__file__=str(path)
    exec(compile(raw,str(path),'exec'),value.__dict__)
    return value

def verifier():
    path=Path(__file__).resolve(strict=True).parent/'validate_install027.py'
    need(not path.is_symlink(),'VERIFIER_REGULAR_SOURCE');raw=path.read_bytes()
    need((len(raw),digest(raw))==INSTALL_VERIFIER_PIN,'FROZEN_INSTALL_VERIFIER')
    value=module_bytes(path,raw,'factory027_verified_install')
    need(value.read_file(path,131072)==raw,'VERIFIER_CHANGED')
    return value,value.reference(path,131072)

def literals(raw):
    result={}
    for node in ast.parse(raw).body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            try:result[node.targets[0].id]=ast.literal_eval(node.value)
            except (ValueError,TypeError):pass
    return result

def source_closure(value, inputs):
    sources=value['sources']
    need(type(sources) is dict and set(sources)==set(SOURCE_NAMES),'EXPLICIT_SOURCE_SET')
    raw={name:inputs.read(pin,4*1024*1024) for name,pin in sources.items()}
    for name,filename in SOURCE_NAMES.items():
        if filename is not None:
            need(Path(sources[name]['path']).name==filename,'SOURCE_FILENAME_'+name)
    core=('generator','binder','support','fragment','signature_adapter')
    need(len({str(Path(sources[n]['path']).parent) for n in core})==1,'COLOCATED_REVIEWED_ENTRY')
    get_pin=lambda name:(sources[name]['bytes'],sources[name]['sha256'])
    generator,binder,support=(literals(raw[name]) for name in ('generator','binder','support'))
    need(generator.get('SUPPORT_PIN')==get_pin('support')==binder.get('SUPPORT_PIN'),'SUPPORT_SOURCE_CLOSURE')
    need(generator.get('FRAGMENT_PIN')==get_pin('fragment'),'FRAGMENT_SOURCE_CLOSURE')
    need(binder.get('PACKAGER_PIN')==get_pin('packager'),'ACTUAL_PACKAGER_SOURCE_CLOSURE')
    need(support.get('JAVA_SOURCE_MANIFEST')==get_pin('java_source_manifest'),'JAVA_SOURCE_CLOSURE')
    need(support.get('PROTOCOL')==PROTOCOL and support.get('ROUTE')==ROUTE
         and support.get('VERSION_CODE')==568766027,'EXPLICIT_HTP027_SCOPE')
    need(binder.get('SIGNATURE_MODE')=='JAVA_APKSIGNER_JAR'
         and binder.get('SIGNATURE_ADAPTER_PIN')==get_pin('signature_adapter')==SIGNATURE_ADAPTER_PIN,
         'EXPLICIT_JAR_SIGNATURE_ENTRY_REQUIRED')
    adapter=literals(raw['signature_adapter'])
    for name,constant in (('java','JAVA_PIN'),('apksigner','APKSIGNER_PIN')):
        need((value[name]['bytes'],value[name]['sha256'])==adapter.get(constant),'ORIGINAL_TOOL_'+name)
        inputs.read(value[name],128*1024*1024)
    return raw

def core_ref(value):
    need(type(value) is dict and {'path','bytes','sha256'}<=set(value),'PRODUCER_FILE_REFERENCE')
    if 'resolved_path' in value:
        need(value['resolved_path']==value['path'],'CANONICAL_PRODUCER_REFERENCE')
    return {key:value[key] for key in ('path','bytes','sha256')}

def directory(value):
    need(type(value) is str,'DIRECTORY_STRING');path=Path(value)
    need(path.is_absolute() and path.resolve(strict=True)==path and path.is_dir(),'CANONICAL_INPUT_DIRECTORY')
    return path

def output_path(value, protected):
    need(type(value) is str,'OUTPUT_STRING');out=Path(value)
    need(out.is_absolute() and out.resolve()==out and not out.exists()
         and out.parent.is_dir(),'NEW_CANONICAL_OUTPUT')
    need(all(out!=p and out not in p.parents and p not in out.parents for p in protected),
         'OUTPUT_OVERLAPS_INPUT')
    return out

def preflight(value, module, inputs):
    need(type(value) is dict and set(value)==INPUT_KEYS and value['schema']==INPUT_SCHEMA,'CLOSED_INPUT')
    source_closure(value,inputs)
    installed=module.verified_install(value['install_result'],value['install_binding'],
                                     value['sources']['installer'],inputs)
    complete=inputs.json(value['unsigned_complete'])
    need(complete.get('schema')=='hepta.027-unsigned-apk-complete.v1' and complete.get('passed') is True
         and complete.get('signed') is False and complete.get('installed') is False,
         'ACTUAL_UNSIGNED_COMPLETE')
    need(core_ref(complete['result'])==installed['build_result']
         and core_ref(complete['apk'])==installed['unsigned_apk'],'INSTALLED_BUILD_JOIN')
    inputs.read(core_ref(complete['result']))
    inputs.read(value['driver026'],4*1024*1024)
    dirs={name:directory(value[name]) for name in ('originals','route','protocol','original_controller_dir')}
    protected=[Path(row['path']) for row in inputs.observed.values()]+list(dirs.values())
    protected.append(Path(__file__).resolve(strict=True).parent)
    out=output_path(value['out'],protected)
    inputs.recheck()
    return installed,out,dirs

class HostRun:
    def __init__(self,root,module,python,inputs):
        self.root=root;self.module=module;self.python=python;self.inputs=inputs;self.commands=[]
        root.mkdir(mode=0o700)

    def write(self,name,raw):
        rel=Path(name)
        need(not rel.is_absolute() and all(x not in ('..','.') for x in rel.parts),'OUTPUT_RELATIVE_PATH')
        path=self.root/rel;path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as stream:stream.write(raw)
        return self.module.reference(path)

    def command(self,label,source,args,timeout):
        need(re.fullmatch('[a-z0-9-]{1,80}',label) is not None
             and not any(row['label']==label for row in self.commands),'SINGLE_COMMAND_LABEL')
        self.inputs.recheck()
        self.inputs.read(self.python,32*1024*1024);self.inputs.read(source,4*1024*1024)
        argv=[self.python['path'],'-I','-B','-c',VERIFIED_BOOTSTRAP,source['path'],
              str(source['bytes']),source['sha256'],*map(str,args)]
        began=time.monotonic_ns();timed_out=False;code=None
        try:
            result=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,check=False)
            stdout,stderr,code=result.stdout,result.stderr,result.returncode
        except subprocess.TimeoutExpired as error:
            timed_out=True;stdout=error.stdout or b'';stderr=error.stderr or b''
        record={'label':label,'argv':argv,'source':source,'returncode':code,'timed_out':timed_out,
                'elapsed_ns':time.monotonic_ns()-began,
                'stdout':self.write('commands/'+label+'.stdout',stdout),
                'stderr':self.write('commands/'+label+'.stderr',stderr)}
        self.commands.append(record)
        self.inputs.recheck()
        need(not timed_out and code==0,'HOST_COMMAND_FAILED_'+label)
        return record

def create(value,module,inputs,installed,out,input_pin,verifier_pin):
    python=module.reference(Path(sys.executable).resolve(strict=True),32*1024*1024)
    inputs.read(python,32*1024*1024)
    run=HostRun(out,module,python,inputs);sources=value['sources']
    report={'schema':SCHEMA,'passed':False,'factory_input':input_pin,'sources':sources,
            'install_verifier':verifier_pin,'actual_install':installed,'python':python,
            'phone_operations':0,'signing_operations':0,'installation_operations':0,
            'controller_executed':False,'htp_execution_observed':False,'business_success_claimed':False,
            'automatic_retry':False,'current_controller_guards_still_required':True}
    try:
        run.write('FACTORY-INPUT.private.json',encoded(value))
        run.command('bind-existing-signed-product',sources['binder'],[
            '--packager',sources['packager']['path'],'--support',sources['support']['path'],
            '--support-sha256',sources['support']['sha256'],
            '--unsigned-complete',value['unsigned_complete']['path'],
            '--signed-apk',installed['signed_apk']['path'],
            '--java',value['java']['path'],'--java-sha256',value['java']['sha256'],
            '--apksigner',value['apksigner']['path'],'--apksigner-sha256',value['apksigner']['sha256'],
            '--signature-adapter',sources['signature_adapter']['path'],
            '--out',out/'product-binding'],180)
        complete_pin=module.reference(out/'product-binding/COMPLETE.json',4194304)
        complete=inputs.json(complete_pin)
        need(complete.get('schema')=='hepta.027-controller-product-binding-build.v1.complete'
             and complete.get('passed') is True and complete.get('phone_operations')==0,
             'ACTUAL_BINDER_COMPLETION')
        binder_result=inputs.json(core_ref(complete['result']))
        need(binder_result.get('passed') is True
             and core_ref(binder_result['signed_apk'])==installed['signed_apk']
             and core_ref(binder_result['builder'])==sources['binder'],
             'BINDER_MATCHES_INSTALLED_BYTES')
        binding=inputs.json(core_ref(complete['binding']))
        need(binding['product']['apk']=={key:installed['signed_apk'][key] for key in ('bytes','sha256')}
             and binding['controller_protocol']==PROTOCOL and binding['controller_evidence_route']==ROUTE,
             'PRODUCT_SCOPE_MATCHES_ACTUAL_INSTALL')
        run.command('generate-explicit-controller',sources['generator'],[
            '--driver026',value['driver026']['path'],'--originals',value['originals'],
            '--route',value['route'],'--protocol',value['protocol'],
            '--original-controller-dir',value['original_controller_dir'],
            '--binding-complete',complete_pin['path'],'--out',out/'runtime'],90)
        generated_pin=module.reference(out/'runtime/RESULT.json',4194304)
        generated=inputs.json(generated_pin)
        need(generated.get('schema')=='hepta.027-explicit-controller-source-generation.v1'
             and generated.get('passed') is True and generated.get('preview_unbound') is False
             and generated.get('phone_operations')==0 and generated.get('old_controller_edited') is False
             and generated.get('missing_original_dependencies')==[]
             and generated.get('source_generation_complete') is True
             and generated.get('device_execution_claimed') is False
             and generated.get('binding_generation_required') is False
             and generated.get('actual_product_binding')==complete_pin,'COMPLETE_BOUND_GENERATION')
        need(generated.get('controller_entry')==str(out/'runtime/controller/ordinary_task_driver027.py'),
             'EXACT_GENERATED_ENTRY')
        files=generated['files'];need(type(files) is list and files,'COMPLETE_OUTPUT_MANIFEST')
        names=set()
        for row in files:
            item=core_ref(row);path=Path(item['path'])
            need(path not in names and out/'runtime' in path.parents,'UNIQUE_OWNED_GENERATED_FILE')
            names.add(path);inputs.read(item,128*1024*1024)
        entry=module.reference(Path(generated['controller_entry']),4*1024*1024)
        need(Path(entry['path']) in names,'ENTRY_INCLUDED_IN_GENERATED_MANIFEST')
        inputs.recheck()
        report.update(passed=True,product_binding_complete=complete_pin,
                      source_generation_result=generated_pin,controller_entry=entry,
                      generated_file_count=len(files),original_controller_edited=False)
    except Exception as error:
        report.update(error_type=type(error).__name__,error=str(error))
    report['commands']=run.commands;report['observed_inputs']=list(inputs.observed.values())
    result_pin=run.write('RESULT.json',encoded(report))
    if report['passed']:
        run.write('COMPLETE.json',encoded({'schema':SCHEMA+'.complete','passed':True,
            'result':result_pin,'controller_entry':report['controller_entry'],
            'actual_install_result':value['install_result'],'phone_operations':0,
            'controller_executed':False,'current_controller_guards_still_required':True,
            'business_success_claimed':False}))
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--input-sha256',required=True)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check-only',action='store_true')
    mode.add_argument('--create',action='store_true')
    args=parser.parse_args()
    try:
        module,verifier_pin=verifier();inputs=module.Inputs();inputs.read(verifier_pin,131072)
        need(re.fullmatch('[0-9a-f]{64}',args.input_sha256) is not None,'EXPLICIT_INPUT_SHA256')
        input_pin=module.reference(args.input,4*1024*1024)
        need(input_pin['sha256']==args.input_sha256,'EXACT_REVIEWED_INPUT')
        value=inputs.json(input_pin,4*1024*1024)
        installed,out,unused_dirs=preflight(value,module,inputs)
        if args.check_only:
            report={'schema':SCHEMA+'.preflight','passed':True,'factory_input':input_pin,
                    'actual_install':installed,'phone_operations':0,'output_created':False}
        else:report=create(value,module,inputs,installed,out,input_pin,verifier_pin)
        print(json.dumps({'passed':report['passed'],'mode':'check-only' if args.check_only else 'create',
                          'output':str(out),'phone_operations':0,'error':report.get('error')},sort_keys=True))
        return 0 if report['passed'] else 1
    except Exception as error:
        print(json.dumps({'passed':False,'error_type':type(error).__name__,'error':str(error),
                          'phone_operations':0,
                          'output_created':bool(args.create and 'out' in locals() and out.exists())},sort_keys=True))
        return 1

if __name__=='__main__':
    sys.dont_write_bytecode=True
    raise SystemExit(main())
