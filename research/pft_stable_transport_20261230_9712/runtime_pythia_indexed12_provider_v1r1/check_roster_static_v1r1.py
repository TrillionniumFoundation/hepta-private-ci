"""SOURCE-ONLY regression candidate: evaluate only the frozen roster predicate.

This never imports Hepta or Runtime and does not call HeptaClosure/check/runner.
Filesystem ownership, origins, native execution and models are outside this test.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import time
from types import SimpleNamespace

SOURCE_PIN = {'bytes':15129,'sha256':'4fa286fd8ed54caca24b4fafd994dea991d9193d9c885017ef495cf849c2a4a1'}
MANIFEST_PIN = {'bytes':76439,'sha256':'50c838f40619204279a84537caf6a73395bb6547007681d0bb4b1e7deedda7f7'}

def exact(path, expected):
    raw=path.read_bytes()
    if {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()} != expected:
        raise RuntimeError('SOURCE_IDENTITY')
    return raw

def main():
    start=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(10,15))
    resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.alarm(20)
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-root',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    root=Path(args.source_root).resolve(strict=True)
    base=root/'prepared/workers/weight/weight_runtime'
    source=exact(base/'pythia_indexed12_hia.py',SOURCE_PIN)
    manifest_raw=exact(base/'HEPTA_SOURCE_CLOSURE_V1.json',MANIFEST_PIN)
    manifest=json.loads(manifest_raw)
    original={x['path']:x for x in manifest['files']}
    assert len(original)==339 and sum(x['bytes'] for x in original.values())==5242035
    tree=ast.parse(source)
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='HeptaClosure')
    init=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='__init__')
    selected=[]
    for node in init.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('resources','python_names'):
            selected.append(node)
        elif isinstance(node,ast.Expr) and isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id=='need' and len(node.value.args)>1 and isinstance(node.value.args[1],ast.Constant) and node.value.args[1].value=='INDEX_CLOSURE_ROSTER':
            selected.append(node)
    assert len(selected)==3
    code=compile(ast.fix_missing_locations(ast.Module(body=selected,type_ignores=[])), '<frozen-three-roster-statements>', 'exec')
    leaf=next(n for n in original if n.endswith('.py') and n!='__init__.py')
    cases=[]
    def add(name,files,wanted): cases.append((name,files,wanted))
    add('fixed_337_python_and_two_resources',dict(original),True)
    x=dict(original);x.pop('hia_binary64_r50_reference.hepta');add('missing_pinned_resource',x,False)
    x=dict(original);x['alternate.hepta']=x.pop('hia_binary64_r50_reference.hepta');add('unlisted_resource',x,False)
    x=dict(original);x['../escape.py']=x.pop(leaf);add('nonflat_python',x,False)
    x=dict(original);x['unlisted_extra.py']={};add('extra_python',x,False)
    x=dict(original);x.pop(leaf);add('collapsed_duplicate_name',x,False)
    x=dict(original)
    for i,n in enumerate([n for n in x if n.endswith('.hepta')]):x['extra_resource_%s.py'%i]=x.pop(n)
    add('all_339_python_rejects_dropped_resources',x,False)
    x=dict(original);x[leaf[:-3]+'.PY']=x.pop(leaf);add('noncanonical_suffix',x,False)
    records=[]
    for name,files,wanted in cases:
        seen=[]
        def need(ok,code,message):
            seen.append({'accepted':bool(ok),'code':code,'message':message})
            if not ok: raise ValueError(code)
        ns={'self':SimpleNamespace(files=files),'re':re,'need':need}
        try:exec(code,ns);accepted=True
        except ValueError as error:
            assert str(error)=='INDEX_CLOSURE_ROSTER';accepted=False
        assert len(seen)==1
        records.append({'name':name,'name_count':len(files),'accepted':accepted,'expected':wanted,'passed':accepted==wanted,'observed':seen[0]})
    assert exact(base/'pythia_indexed12_hia.py',SOURCE_PIN)==source
    assert exact(base/'HEPTA_SOURCE_CLOSURE_V1.json',MANIFEST_PIN)==manifest_raw
    report={'schema':'pft.indexed12-fixed-roster-expression-regression.v1','status':'passed' if all(r['passed'] for r in records) else 'failed','cases':records,'source':SOURCE_PIN,'manifest':MANIFEST_PIN,'evaluated_statements':3,'candidate_module_imports':0,'HeptaClosure_instances':0,'helper_imports':0,'native_calls':0,'model_calls':0,'filesystem_guard_execution':0,'scope':'Exact three frozen roster statements on eight synthetic maps. Not a source-origin/ownership/native qualification.','cost_before_serialization':{'wall_seconds':time.monotonic()-start,'process_cpu_seconds':time.process_time(),'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    value=(json.dumps(report,sort_keys=True,ensure_ascii=True,separators=(',',':'))+'\n').encode()
    with Path(args.output).open('xb') as f:f.write(value);f.flush();os.fsync(f.fileno())
    os.write(1,value)
    return int(report['status']!='passed')

if __name__=='__main__': raise SystemExit(main())
