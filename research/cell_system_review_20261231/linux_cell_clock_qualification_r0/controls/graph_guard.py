"""Actual selected Cargo graphs and bound crate sources, before any Rust build."""
import hashlib
import os
from pathlib import Path
import re
import time
import tomllib
import custody as C
import source_guard as Q
import clock_common as K

FORBIDDEN_PACKAGES={'codex-utils-hia-native','v8','rusty_v8','serde_v8'}
def forbidden(name):
    return name in FORBIDDEN_PACKAGES or name.startswith(('deno_','v8_'))

def registry_source(package,lock,cache,end):
    root=Path(package['manifest_path']).parent.resolve(strict=True)
    C.need(root.is_relative_to(cache/'registry/src'),'bound Cargo registry source')
    marker=root/'.cargo-checksum.json';raw=C.read(marker,8*C.MiB);index=C.strict(raw)
    C.need(index['package']==lock['checksum'] and type(index['files']) is dict,'original lock checksum and full crate file index')
    names,dirs=C.namespace(root)
    extra=names-set(index['files'])
    C.need(set(index['files'])<=names and extra<= {'.cargo-ok','.cargo-checksum.json'},'exact registry source namespace')
    rows=[];total=0
    for n,wanted in sorted(index['files'].items()):
        C.need(time.monotonic()<end,'finite dependency source deadline');C.relative(n)
        p=Q.stream_pin(root/n,256*C.MiB);total+=p['bytes']
        C.need(p['sha256']==wanted and total<=C.GiB,'full checksum-bound crate bytes')
        rows.append({'path':n,**p})
    for n in sorted(extra):rows.append({'path':n,**Q.stream_pin(root/n,8*C.MiB)})
    C.need(C.read(marker,8*C.MiB)==raw and C.namespace(root)[0]==names,'stable registry source namespace')
    return {'root':str(root),'kind':'registry','package_checksum':lock['checksum'],'files':rows,'bytes':sum(x['bytes'] for x in rows)}

def git_source(package,cache,evidence,git,environment,end,serial):
    manifest=Path(package['manifest_path']).resolve(strict=True)
    C.need(manifest.is_relative_to(cache/'git/checkouts'),'bound Cargo Git checkout')
    expected=package['source'].rsplit('#',1)[-1];C.need(K.hex40(expected),'full exact locked Git commit')
    label='dependency_git_'+str(serial)
    head,_=Q.control([git,'-C',manifest.parent,'rev-parse','HEAD'],evidence,label+'_head',env=environment)
    root_raw,_=Q.control([git,'-C',manifest.parent,'rev-parse','--show-toplevel'],evidence,label+'_root',env=environment)
    root=Path(root_raw.decode().strip()).resolve(strict=True)
    C.need(head.decode().strip()==expected and root.is_relative_to(cache/'git/checkouts') and manifest.is_relative_to(root),'exact Git dependency root/commit')
    raw,_=Q.control([git,'-C',root,'ls-tree','-r','-z',expected],evidence,label+'_tree',cap=16*C.MiB,env=environment)
    rows=[];total=0
    for part in raw.split(b'\0'):
        if not part:continue
        C.need(time.monotonic()<end,'finite Git-source deadline')
        meta,n=part.split(b'\t',1);mode,kind,obj=meta.decode().split();n=n.decode();C.relative(n)
        C.need(mode in ('100644','100755') and kind=='blob','no unbound dependency link/gitlink')
        p=Q.stream_pin(root/n,256*C.MiB,True);st=(root/n).lstat()
        C.need(p['git_blob']==obj and ('100755' if st.st_mode&0o111 else '100644')==mode,'exact tracked dependency object')
        rows.append({'path':n,'mode':mode,**p});total+=p['bytes'];C.need(total<=C.GiB and len(rows)<=50000,'finite Git source')
    names,dirs=C.namespace(root) if not (root/'.git').exists() else (None,None)
    observed=set()
    def walk_error(error):raise error
    for here,ds,fs in os.walk(root,followlinks=False,onerror=walk_error):
        if Path(here)==root:ds[:]=[d for d in ds if d!='.git'];fs=[f for f in fs if f!='.git']
        for d in ds:C.need((Path(here)/d).is_dir() and not (Path(here)/d).is_symlink(),'ordinary Git dependency directory')
        for f in fs:
            p=Path(here)/f;C.need(p.is_file() and not p.is_symlink(),'ordinary Git dependency file');observed.add(p.relative_to(root).as_posix())
    expected_names={r['path'] for r in rows}
    C.need(expected_names<=observed and observed-expected_names<={'.cargo-ok'},'full Git source namespace')
    return {'root':str(root),'kind':'git','revision':expected,'files':rows,'bytes':total}

def parse_selected_tree(raw,metadata,source,mode):
    C.need(type(raw) is bytes and len(raw)<=32*C.MiB,'bounded actual selected Cargo tree')
    packages=metadata['packages'];by_pair={}
    for p in packages:by_pair.setdefault((p['name'],p['version']),[]).append(p)
    selected={};features={}
    for line in raw.decode().splitlines():
        C.need(line and '\t' in line,'actual tree explicit package/feature delimiter')
        display,f=line.split('\t',1)
        if f.endswith(' (*)'):f=f[:-4]
        m=re.fullmatch(r'([A-Za-z0-9_-]+) v([^\s]+)(?: \([^\r\n]*\))?',display)
        C.need(m is not None,'canonical Cargo package display')
        pair=m.group(1),m.group(2);possible=by_pair.get(pair,[])
        C.need(len(possible)==1,'unambiguous selected package source identity')
        p=possible[0];chosen=set(f.split(',')) if f else set()
        C.need(all(x and not any(y in x.lower() for y in ('hia','v8','deno')) for x in chosen),'no active HIA/V8 features')
        C.need(not forbidden(p['name']),'no selected HIA/V8 package')
        selected[p['id']]=p;features.setdefault(p['id'],set()).update(chosen)
    C.need(1<=len(selected)<=2000,'finite complete actual selected graph')
    roots=[p for p in selected.values() if p['name']==K.PACKAGE]
    C.need(len(roots)==1 and Path(roots[0]['manifest_path']).resolve()==source/'codex-rs/hepta-infer-worker-host/Cargo.toml','exact root package path')
    C.need(features[roots[0]['id']]==({K.FEATURE} if mode=='clock' else {'default'}),'exact root selected features')
    return selected,features

def audit(metadata_raw,tree_raw,capsule,source,cache,evidence,mode,environment,git,end):
    C.need(mode in ('clock','default'),'two predefined graph modes')
    metadata=C.strict(metadata_raw);C.need(metadata['version']==1,'original Cargo metadata version1')
    C.need(Path(metadata['workspace_root']).resolve()==source/'codex-rs','same complete workspace')
    selected,features=parse_selected_tree(tree_raw,metadata,source,mode)
    upper=C.strict(C.read(capsule/'inputs/STATIC_MANIFEST_CLOSURE_R0.json',2*C.MiB))
    lock_upper=C.strict(C.read(capsule/'inputs/STATIC_LOCK_UPPER_CLOSURE_R0.json',2*C.MiB))
    original_lock=C.read(capsule/'inputs/Cargo.lock.original',2*C.MiB)
    C.need(C.read(source/'codex-rs/Cargo.lock',2*C.MiB)==original_lock,'resolver did not mutate frozen lock')
    lock=tomllib.loads(original_lock.decode());all_lock={}
    for r in lock['package']:all_lock[(r['name'],r['version'],r.get('source'))]=r
    permitted_external={(r['name'],r['version'],r.get('source')) for r in lock_upper['packages']}
    local=upper['active_local'];rows=[];sources={};total_files=total_bytes=0
    for identity,p in sorted(selected.items()):
        C.need(time.monotonic()<end,'original graph/source audit deadline')
        manifest=Path(p['manifest_path']).resolve(strict=True);src=p.get('source')
        key=(p['name'],p['version'],src)
        if src is None:
            C.need(manifest.is_relative_to(source),'local package must lie in frozen source')
            relative=manifest.relative_to(source).as_posix()
            C.need(relative in local and local[relative]['package']==p['name'],'actual local closure inside reviewed upper graph')
            allowed=set(local[relative]['features'])
            if p['name']==K.PACKAGE:allowed|={'default',K.FEATURE}
            if p['name']=='codex-hepta-agentd':allowed|={'default','production-cognitive-write'}
            C.need(features[identity]<=allowed,'no unreviewed active local feature')
            source_row={'kind':'local','path':relative,**Q.stream_pin(manifest,C.MiB,True)}
        else:
            C.need(key in permitted_external and key in all_lock,'actual external package/version/source pinned in lock upper closure')
            if src.startswith('registry+'):
                source_row=registry_source(p,all_lock[key],cache,end)
            elif src.startswith('git+'):
                source_row=git_source(p,cache,evidence,git,environment,end,len(sources))
            else:raise ValueError('unreviewed package source protocol')
            root=source_row['root']
            if root not in sources:
                sources[root]=source_row;total_files+=len(source_row['files']);total_bytes+=source_row['bytes']
                C.need(total_files<=500000 and total_bytes<=6*C.GiB,'complete selected dependency source count/bytes')
            else:C.need(sources[root]==source_row,'same shared external checkout')
            source_row={'kind':source_row['kind'],'root':root,'complete_source_record':C.pin(C.encode(sources[root]))}
        C.need(all(f in p['features'] for f in features[identity]),'every actual active feature declared by that package')
        rows.append({'id':identity,'name':p['name'],'version':p['version'],'source':src,
                     'manifest_path':str(manifest),'active_features':sorted(features[identity]),'source_binding':source_row})
    outcome={'schema':'hepta.clock4.actual-selected-graph.r0','status':'passed','mode':mode,
        'metadata':C.pin(metadata_raw),'tree':C.pin(tree_raw),'packages':rows,'package_count':len(rows),
        'external_sources':sources,'external_source_files':total_files,'external_source_bytes':total_bytes,
        'Cargo_lock':C.pin(original_lock),'unexpected_HIA_or_V8':False,'Rust_candidate_builds_before_this_gate':0,
        'scope':'actual selected Cargo tree features plus exact upstream source bytes; not every metadata workspace node'}
    C.save(evidence/'graphs'/('ACTUAL_GRAPH_'+mode.upper()+'.json'),outcome,32*C.MiB)
    return outcome

def recheck_saved_sources(outcome,source,cache,end):
    for p in outcome['packages']:
        r=p['source_binding']
        if r['kind']=='local':C.need(Q.stream_pin(source/r['path'],C.MiB,True)=={k:r[k] for k in ('bytes','sha256','git_blob')},'same local manifest after build')
    for root,r in outcome['external_sources'].items():
        for row in r['files']:
            C.need(time.monotonic()<end,'original dependency recheck deadline')
            p=Q.stream_pin(Path(root)/C.relative(row['path']),256*C.MiB,r['kind']=='git')
            C.need(all(p[k]==row[k] for k in p),'same selected dependency full bytes after build')
    return {'packages':outcome['package_count'],'files':outcome['external_source_files'],
            'bytes':outcome['external_source_bytes'],'same_full_saved_source_hashes':True}
