"""Offline recovery of the original two lockfiles and their placement in both candidate trees."""
from pathlib import Path
import base64,json,lzma,re,sys,tomllib,collections
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from trees import read,data,sha,need,obj,front,direction,verify_overlay,lookup,rewrite,PRIVATE,JOINT,LOCKS,LIB
REV='878b8f9bbdd03b642ff9745283126232fa83210e'
UP='git+https://github.com/TrillionniumFoundation/Trillionnium-Chain.git?rev='+REV+'#'+REV
def decode(k):
    job=data(k+'-job')
    need(job['host']=='rog'and job['state']=='succeeded'and job['exit']==0 and job['tag']=='s159scope883locks'+k,'capture')
    report=json.loads(job['output']);need(report['script']==sha(read('lock_capture.py')),'reader')
    raw=lzma.decompress(base64.b64decode(report['data'],validate=True))
    need(report['bytes']==len(raw)and report['sha256']==sha(raw)==LOCKS[report['lock']],'full lockfile')
    return raw,report
def check():
    anchor=read('source.SHA256SUMS')
    need(sha(anchor)=='0a678669d05a5d7cb5adb10c85a670e90ead5a1701e93b759c16854e897cea67','source archive')
    pins={s.split('  ',1)[1]:s.split('  ',1)[0]for s in anchor.decode().splitlines()}
    for key in ['trees.py','trees.json','precursor.json','direction0.json','direction1.json','frontier.zb64']:
        need(pins[key]==sha(read(key)),'source witness')
    a,b=direction(0),direction(1);nodes=front();prior=data('precursor')
    roots=verify_overlay(nodes,prior,a,b)
    need(roots==data('trees')['roots'],'all four tree roots')
    undo={k:prior.get(k)for k in a};undo[LIB]=b[LIB]
    h,old=rewrite(nodes,undo);need(h==PRIVATE[1],'old candidate')
    locks={};historical={}
    for k in ['module','cargo']:
        raw,report=decode(k);name=report['lock']
        need(name not in a and name in b and b[name]!=prior[name],'old candidate unchanged, main updated')
        blob=obj('blob',raw)
        for v,pair,material in [('562',PRIVATE,old),('883',JOINT,nodes)]:
            bound=report['source'][v];inputs=data('inputs'+v)
            need(bound==dict(indexed_tree=pair[1],commit=pair[0],input_digest=sha(read('inputs'+v+'.json'))),'source binding')
            need(inputs['source_tree']==pair[1]and inputs['reference_commit']==pair[0]and inputs['locks']==LOCKS and
                 inputs['public_dependency']==REV and inputs['lock_format']==28,'pinned input')
            need(lookup(material,name)==['100644',blob],'Git tree membership')
        locks[name]=raw;historical[name]=dict(version=report['version'],main_previous_blob=prior[name][1],git_blob=blob,sha256=sha(raw),bytes=len(raw),captured=report['time'])
    bazel=json.loads(locks['MODULE.bazel.lock']);cargo=tomllib.loads(locks['codex-rs/Cargo.lock'].decode())
    need(bazel['lockFileVersion']==historical['MODULE.bazel.lock']['version']==28 and cargo['version']==historical['codex-rs/Cargo.lock']['version']==4,'actual versions')
    hashes=bazel['registryFileHashes']
    need(len(hashes)==265 and all(re.fullmatch('[a-f0-9]{64}',token)for token in hashes.values()),'registry file hash count')
    facts=bazel['facts']['@@rules_rs+//rs:extensions.bzl%crate']
    touched=set();types=collections.Counter();pins={}
    for p in cargo['package']:
        n=p['name'];s=p.get('source','')
        if not s:
            types['no_source']+=1;continue
        if s.startswith('registry+'):
            key=n+'_'+p['version'];types['registry']+=1
            need(re.fullmatch('[a-f0-9]{64}',p['checksum']),'registry checksum')
        else:
            need(s.startswith('git+'),'external type')
            key=s+'_'+n;types['git']+=1
        need(key in facts and key not in touched,'one corresponding key')
        meta=json.loads(facts[key]);touched.add(key)
        need(isinstance(meta,dict),'fact shape')
        if n.startswith('trnm-'):
            need(s==UP and p['version']=='0.1.0'and n not in pins and meta['strip_prefix']=='crates/'+n,'public source')
            src='trillionnium/crates/'+n+'/Cargo.toml'
            text=data('manifests')[src]
            for v in ['562','883']:need(sha(text.encode())==data('inputs'+v)['cargo_manifests'][src],'public manifest')
            declared=tomllib.loads(text)
            need(declared['package']['name']==n and declared.get('features',{})==meta['features'],'same feature table')
            names={r['name']for r in meta['dependencies']}
            direct={r.split()[0]for r in p['dependencies']}
            need(names>=direct,'direct dependency facts')
            pins[n]=dict(version=p['version'],revision=REV,active_manifest_features_not_inferred=True,
                feature_declarations=meta['features'],locked_dependencies=sorted(direct),declared_only=sorted(names-direct))
    need(set(pins)=={'trnm-protocol','trnm-release-bundle','trnm-crypto-primitives'},'three public crates')
    need(types==dict(registry=1310,git=9,no_source=214)and len(facts)==1540 and len(touched)==1319 and len(cargo['package'])==1533,'full inventory')
    return dict(roots=roots,locks=historical,cargo_packages=1533,cargo_classes=types,registry_files=len(hashes),
      selected_public=pins,crate_extension_facts=len(facts),matched_external_keys=len(touched),additional_keys=len(set(facts)-touched),
      key_presence_only=True,build_approval=False,all_features_verified=False,production_activation=False),locks
if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--extract',type=Path)
    args=ap.parse_args();report,locks=check()
    if args.extract:
        args.extract.mkdir(mode=0o700)
        for name,raw in locks.items():
            path=args.extract/name;path.parent.mkdir(mode=0o700,exist_ok=True)
            with path.open('xb')as fd:fd.write(raw)
    print(json.dumps(report,sort_keys=True,indent=1))
