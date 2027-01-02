from pathlib import Path
import ast, hashlib, json
base=Path('/workspace/scratch/d1b5e2005aeb/product_entry/package028_manifest_uri_r2.py')
root=Path('/tmp/hepta-razr-d1b5e200-work/product029')
s=base.read_text();tree=ast.parse(s)
node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='build')
b=ast.get_source_segment(s,node)
b=b.replace("classes,overlay,base=f['classes'],f['overlay'],f['base']","classes,overlay,base=f['classes'],f['donor'],f['base']")
start=b.index('    rebuilt=p.zip_items(');end=b.index("    common={'reader':",start)
b=b[:start]+'''    rebuilt=p.zip_items(jar.read_bytes())
    need(set(rebuilt)==set(classes) and {n for n in classes if classes[n]!=rebuilt[n]}==TARGETS,'class delta exceeds exact three donor classes')
    need(rebuilt[MAIN]==classes[MAIN] and sha(rebuilt[MAIN])==MAIN_SHA,'Main028 guidance class not preserved')
    delta={'schema':'hepta.029.functional-class-delta.v1','changed_entries':3,'added_entries':0,'removed_entries':0,
        'unchanged_entries':2825,'changes':[{'name':n,'parent':p.pin(classes[n]),'candidate':p.pin(rebuilt[n])} for n in sorted(TARGETS)],
        'main028_class_preserved':True,'main028_sha256':MAIN_SHA,'all_other_class_bytes_preserved':True,
        'donor':f['delivery']['donor'],'delivery':report['functional_delivery'],
        'method_proof':f['delivery']['refs']['method_proof'],'host_regression':f['delivery']['refs']['host_regression'],
        'source_restoration_claimed':False,'phone_qualified':False}
    delta_path=run.write('CLASS-DELTA.json',p.encoded(delta))
'''+b[end:]
b=b.replace("    need(all(new.encode('utf-8') in dex for _,new,_ in f['u'].REPLACEMENTS),'new guidance absent from actual DEX')\n",'')
start=b.index("    identity=f['identity']");end=b.index("    payload={**base",start)
b=b[:start]+'''    identity=copy.deepcopy(f['identity'])
    identity.update(version_code=VERSION,version_name=VERSION_NAME,source_mode='actual028_exact_three_class_method_overlay')
    identity['build_configuration']={**identity['build_configuration'],'manifest_source_sha256':sha(f['manifest'])}
    identity['parent028']={'build_result':p.file_id(BUILD028),'signed_apk':p.file_id(SIGNED028),
        'compiled_jar':parent['compiled_jar'],'identity_sha256':sha(base['assets/hepta-build-identity.json']),
        'qualified_parent_proof':report['parent028_proof']}
    identity['incremental029']={'scope':SCOPE,'functional_delivery':report['functional_delivery'],
        'donor':f['delivery']['donor'],'method_overlay_sources':f['delivery']['sources'][:7],
        'method_proof':f['delivery']['refs']['method_proof'],'host_regression':f['delivery']['refs']['host_regression'],
        'class_delta':p.file_id(delta_path),'compiled_jar':p.file_id(jar),
        'strict_abi_and_accessor_closure':p.file_id(class_gate_path),
        'main028_class_preserved':True,'prepared_input_overlay_count':8,
        'model_weights_and_native_payloads_unchanged':True,
        'source_restoration_claimed':False,'phone_qualified':False,
        'general_foundation_completion_claimed':False,'guard_relaxation_claimed':False,
        'readonly_async_scope_split_from_owner_mutations':True}
    sources={row['path']:dict(row) for row in identity['source_inputs']}
    sources['AndroidManifest.xml']={'path':'AndroidManifest.xml','sha256':sha(f['manifest'])}
    for pin in f['delivery']['sources'][:7]:
        name='incremental029/method-overlay/'+str(Path(pin['path']).relative_to(FIX))
        need(name not in sources,'new source provenance key collides')
        sources[name]={'path':name,'sha256':pin['sha256']}
    identity['source_inputs']=[sources[k] for k in sorted(sources)]
    identity_raw=p.encoded(identity)
'''+b[end:]
b=b.replace('hepta-028-classes.jar','hepta-029-classes.jar').replace('hepta.028.ui-apk-payload-delta.v1','hepta.029.functional-apk-payload-delta.v1').replace('SIGNED027','SIGNED028').replace("versionCode='568766028'","versionCode='568766029'")
b=b.replace('original_method_bodies_unchanged=True,','main028_class_preserved=True,prepared_input_overlays_preserved=True,prepared_input_overlay_count=8,\n        existing_method_changes_allowlisted=True,native_and_model_payloads_unchanged=True,')
contract=root/'product029_contract.py';digest=hashlib.sha256(contract.read_bytes()).hexdigest()
header='''#!/usr/bin/env python3
"""Unsigned functional029 from actual028 plus the exact qualified three-entry donor."""
import argparse, copy, hashlib, json, sys, types, zipfile
from pathlib import Path
CONTRACT_SHA='''+repr(digest)+'''
contract_path=Path(__file__).resolve().with_name('product029_contract.py')
raw=contract_path.read_bytes()
if hashlib.sha256(raw).hexdigest()!=CONTRACT_SHA: raise RuntimeError('029 contract source differs')
q=types.ModuleType('hepta029_input_contract');q.__file__=str(contract_path)
exec(compile(raw,str(contract_path),'exec'),q.__dict__)
for name in ('need','sha','MAIN','MAIN_SHA','TARGETS','REPLACEMENTS','VERSION','VERSION_NAME','SCOPE','FIX','BUILDER027','BUILDER027_SHA','BUILD028','SIGNED028','normalize_manifest_tree'):
    globals()[name]=getattr(q,name)

'''
main='''
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',required=True,type=Path);args=parser.parse_args()
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B without optimization required')
    need(args.out==q.TASK/'build-r1','fixed fresh029 build output required')
    p=q.load_module(BUILDER027,BUILDER027_SHA,'actual027_unchanged_packaging_support');inputs=p.Inputs();run=None
    report={'schema':'hepta.029.functional-flight-async-build.v1','passed':False,'version_code':VERSION,'version_name':VERSION_NAME,
        'signed':False,'installed':False,'phone_operations':0,'package_scope':SCOPE,
        'business_phone_qualified':False,'new_model_capability_claimed':False,
        'source_restoration_claimed':False,'general_foundation_completion_claimed':False}
    try:
        inputs.check(p.file_id(Path(__file__).resolve()))
        f=q.preflight(p,inputs)
        protected={Path(row['resolved_path']) for row in inputs.observed.values()}
        protected.update((q.UI,f['tools']['java'].parent.parent,f['tools']['android_jar'].parent,q.FIX))
        run=p.Run(args.out,protected)
        parent_proof=run.write('PARENT028-PROOF.json',p.encoded(f['parent_proof']))
        report.update(builder=p.file_id(Path(__file__).resolve()),input_contract=p.file_id(contract_path),
            parent028_build=p.file_id(BUILD028),parent028_signed_apk=p.file_id(SIGNED028),
            parent028_proof=p.file_id(parent_proof),functional_delivery=p.file_id(q.DELIVERY),
            functional_method_proof=f['delivery']['refs']['method_proof'],
            functional_host_regression=f['delivery']['refs']['host_regression'])
        build(p,inputs,run,f,report)
    except Exception as error: report.update(error_type=type(error).__name__,error=str(error))
    if run:
        report['commands']=run.commands;report['observed_inputs']=list(inputs.observed.values())
        result=run.write('BUILD-RESULT.json',p.encoded(report))
        if report['passed']:
            run.write('BUILD-COMPLETE.json',p.encoded({'schema':'hepta.029.functional-apk-complete.v1','passed':True,
                'result':p.file_id(result),'apk':report['apk'],'installed':False,'signed':False,'phone_operations':0}))
    print(json.dumps({key:report.get(key) for key in ('passed','version_code','apk','error','signed','phone_operations')},ensure_ascii=False))
    return 0 if report['passed'] else 1
if __name__=='__main__': raise SystemExit(main())
'''
out=header+b+'\n'+main
ast.parse(out);(root/'package029.py').write_text(out)
print(json.dumps({'package029_bytes':len(out.encode()),'package029_sha256':hashlib.sha256(out.encode()).hexdigest(),'contract_sha256':digest}))
