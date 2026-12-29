"""Read original development files only. No service, model, Rust program, compiler, or Git remote."""
import argparse
from pathlib import Path
import hashlib
import json
import os
import runpy
import subprocess
import tomllib

HERE=Path(__file__).resolve().parent


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def read(root,name):
    return json.loads((root/name).read_bytes())


def sha(record):
    return hashlib.sha256(record).hexdigest()


def inspect(root):
    os.environ.update(GIT_OPTIONAL_LOCKS="0",GIT_NO_LAZY_FETCH="1",GIT_NO_REPLACE_OBJECTS="1",
                      GIT_ALLOW_PROTOCOL="file",GIT_TERMINAL_PROMPT="0")
    for key,value in [('calibrate106.py','aee902e2589ce1d491fba14ce901136df4622e480576ef59b7e44ae064ff46bc'),
                      ('bind106.py','15d335247e369dd76ed05bd896683538dc85ac709243f98b69485bbcd7296e76')]:
        need(sha((root/key).read_bytes())==value,'read-only tools')
    helpers=runpy.run_path(str(root/'calibrate106.py'))
    pin=helpers['pin']
    m,old=helpers['fixed']()
    first=read(root,'baseline.json')
    adapted=read(root,'adapted.json')
    built=read(root,'built.json')
    duplicate=helpers['PREV']
    need(m['source_files']==helpers['source'](duplicate/'src878'),'prior source')
    src=root/'src'
    index=subprocess.check_output(['git','ls-files','-t','-z'],cwd=src).split(b'\0')[:-1]
    omitted=[k[2:] for k in index if k.startswith(b'S ')]
    need(all(p.startswith(b'evidence/') for p in omitted) and sha(b'\0'.join(omitted))==
         m['interrupted']['sparse']['omitted_list_sha256'],'evidence-only sparsity')
    crates=tomllib.loads((src/'trillionnium/Cargo.lock').read_text())
    locked=[p for p in crates['package'] if 'checksum' in p]
    cache=root/'cargo/registry/cache/index.crates.io-1949cf8c6b5b557f'
    for p in locked:
        need(pin(cache/(p['name']+'-'+p['version']+'.crate'))['sha256']==p['checksum'],'crate bytes')
    need(len(locked)==m['packages'],'crate inventory')
    trials=[]
    for label,tag in [('test-build','interrupted'),('test-recheck','build')]:
        for stream in ('stdout','stderr'):
            need(pin(root/(label+'.'+stream))==m[tag][stream],'compiler streams')
        messages=[json.loads(b) for b in (root/(label+'.stdout')).read_bytes().splitlines()]
        need(messages[-1]=={'reason':'build-finished','success':True},'build terminal')
        artifacts=[r for r in messages if r['reason']=='compiler-artifact']
        tests=[r for r in artifacts if r['target']['name']=='pq_application_local_cli']
        need(len(tests)==1 and tests[0]['features']==m['features'] and tests[0]['profile']['test'] is True,'test target')
        p=Path(tests[0]['executable'])
        need(p.parent==root/'target/debug/deps' and p.name==m['test_target'] and pin(p)==m['test_binary'],'test binary')
        trials.append(dict(stage=label,artifacts=len(artifacts),fresh=sum(r['fresh'] for r in artifacts),
                           target_reused=tests[0]['fresh'],cargo_build_finished=True))
    for stage in ('stdout','stderr'):
        need(pin(root/('export.'+stage))==m['export'][stage],'export stream')
    for filename,key in [('test-recheck','build'),('export','export')]:
        need(read(root,filename+'.process.json')==m[key],'process')
    need((root/'native/manifest.json').read_bytes() in (root/'export.stdout').read_bytes(),'emitted manifest')
    for name in ('before','resume','after','helper','decode-after','adapter','adapter-after'):
        p='pf-'+name+'.json'
        need(read(root,p)['result']=='PASS' and pin(root/p)==m['interrupted']['original_preflight'],'preflight')
    for f,record in adapted['files'].items():
        need(pin(root/f)==record,'runtime and verifier')
    for name,record in built['libraries'].items():
        p=duplicate/'build/debug/deps'/name
        need(pin(p)==dict(bytes=record['size'],sha256=record['sha256']),'shared RLib')
    for path,field in [('build/debug/trnm-pon-node','cli'),('open106','helper')]:
        need(pin(root/path)==dict(bytes=built[field]['size'],sha256=built[field]['sha256']),'linked program')
    need(pin(root/'prefix106')==first['helper'] and pin(root/'baseline/prefix-result.json')==first['helper_output'],'decoder')
    need((root/'baseline/prefix-result.stderr').read_bytes()==b'','native helper')
    for name in first['changed']:
        actual=root/'fixture'/name
        original=(root/'baseline/prefix.bin') if name=='prefix.bin' else root/'native'/name
        need(original.read_bytes()==actual.read_bytes(),'export to fixture')
        need(helpers['delta'](duplicate/'fixture'/name,actual)==first['changed'][name],'byte changes')
    for case in helpers['FINAL']:
        b=(root/'native'/case/'packet.bin').read_bytes()
        need(b.startswith(b'PQP6') and b==(root/'baseline'/(case+'.bin')).read_bytes(),'decoder input')
    for f in ('manifest.json','application.json'):
        need((root/'native'/f).read_bytes()==(root/'baseline'/f).read_bytes(),'same configuration')
    def delta_fields(name):
        a=read(duplicate/'fixture',name)
        b=read(root/'fixture',name)
        need(a.keys()==b.keys(),'field count')
        return sorted(k for k in a if a[k]!=b[k])
    changed=delta_fields('application.json')
    need(delta_fields('manifest.json')==sorted(first['changed_manifest_keys']),'manifest diff')
    for row in first['calibration']:
        name=row['name']+'.json'
        baseline=root/'baseline'/name
        other=root/'runs/cli_only_106'/('prime' if name.startswith('init-') else 'normal')/name
        need(pin(baseline)==row['output'] and baseline.read_bytes()==other.read_bytes(),'two CLI runs')
    binding=read(root,'binding.json')
    need(pin(root/'test-only.patch')==binding['patch'],'private patch')
    verifier=root.parent.parent/'step87/audit/sources87.py'
    need(pin(verifier)['sha256']=='5400f8e0d6a1295c268e4244fbd0de70edcb23329577cc0b25e206ed72a2e946','index verifier')
    util=runpy.run_path(str(verifier))
    oldroot=root.parent.parent/'step20/strict/pair57/joint86'
    entries=util['listing'](oldroot)
    need(util['digest'](entries)==binding['before'],'private source')
    for row in binding['files']:
        path=row['path']
        data=(oldroot/path).read_bytes()
        need(util['object_id'](b'blob',data)==row['before']==entries[path.encode()][1],'private original')
        for a,b in binding['updates'][path].items():
            need(len(a)==len(b) and data.count(a.encode())==1,'literal')
            data=data.replace(a.encode(),b.encode())
        need(util['object_id'](b'blob',data)==row['after'] and sha(data)==row['sha256'],'private candidate')
        entries[path.encode()]=b'100644',row['after']
    need(util['digest'](entries)==binding['after'],'projected tree')
    return dict(builds=trials,entries=len(index),omitted=len(omitted),locked=len(locked),source_files=len(m['source_files']),
                changed_config_keys=changed,changed_manifest_keys=delta_fields('manifest.json'),native_files=len(m['materials']),
                compared_files=len(first['changed']),private_tree=binding['after'],private_files=len(binding['files']),
                preflights=7,relay_receipts=13,private_test_executed=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path,nargs='?',default=HERE)
    print(json.dumps(inspect(parser.parse_args().root.resolve(strict=True)),sort_keys=True,indent=2))
