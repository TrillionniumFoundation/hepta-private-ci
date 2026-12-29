"""Compare historical Cargo dep-info, same-name harnesses and configured Bazel source sets."""
from pathlib import Path
import json,sys,zlib,base64,re,posixpath
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from trees import read,data,need,obj,sha,unpack,path_ok,JOINT
from check_owners import census,envelope,sig
from check_module import AG,ND
def original(inventory):
    pins={s.split('  ',1)[1]:s.split('  ',1)[0]for s in read('source.SHA256SUMS').decode().splitlines()}
    for name in ['native.json','tests.json','tests.zb64']:
        need(sha(read('cargo-'+name))==pins[name],'pinned historical evidence')
    old=data('cargo-native');tests=data('cargo-tests')
    raw=unpack('cargo-tests','474b6c5a21a6e0f46be2e7f963fb9246da01b2ca046c292d8b2a0db863500fd6')
    need((tests['commit'],tests['joint'])==JOINT and old['tree']==JOINT[1],'same tree')
    need(len(old['cases'])==39 and len(old['sources'])==8,'old selected tests')
    for name,(k,line)in old['cases'].items():
        blob,h,size=old['sources'][k];content=raw['tests'][blob]
        _,lib,p=k.split('/',2)
        need(inventory[lib][p]==['100644',blob] and sha(content.encode())==h and len(content.encode())==size and
             obj('blob',content.encode())==blob,'test data binding')
        entry=content.splitlines()[line-1]
        need(re.fullmatch(r'\s*(?:async )?fn\s+'+re.escape(name.split('::')[-1])+r'\s*\(.*',entry),'selector and source line')
    names={v['executable']for v in tests['commands'].values()}
    need(len(names)==3 and names==set(raw['retained'])and sum(v['passed']for v in tests['commands'].values())==39,'harness identification')
    return names,old['cases'],tests['commands']
def parse(k,row):
    body=zlib.decompress(base64.b64decode(row['normalized'],validate=True))
    need(sha(body)==row['normalized_sha256']and b'/home/'not in body and b'/Users/'not in body and b'# env-dep:'not in body,'normalized lines')
    need(all(q['bytes']>0 and len(q['sha256'])==64 for q in row['env_omitted']),'environment redaction')
    lines=[s for s in body.decode().splitlines()if s]
    targets=['$DEPS/'+k+'.d']+['$DEPS/'+n for n in row['observations']]
    inputs=lines[0].split(': ',1)[1].split()
    grants={s.split(': ',1)[0]:s.split(': ',1)[1].split()for s in lines if s.startswith('$DEPS/')}
    need(set(grants)==set(targets) and all(row==inputs for row in grants.values()),'same declared paths')
    need(lines[len(targets):]==[q+':'for q in inputs]and len(set(inputs))==len(inputs),'one source declaration per path')
    out={posixpath.normpath('codex-rs/'+q)for q in inputs}
    need(len(out)==len(inputs)and all(path_ok(p)and p.startswith('codex-rs/hepta-')for p in out),'canonical repository path')
    return out
def inspect(include_actions=False):
    inventory=census()[0]['883'];names,old,commands=original(inventory)
    record=envelope('cargo-sets','CARGOSETS')
    need(not record['restarted_test_programs']and record['program']==sha(read('cargo_sets.py'))and record['earlier_tree']==JOINT[1],'read-only source')
    delta=set(data('declared-tree')['delta'])
    cases=set(k for k,i in old.values())
    normal=set();harness=set();files={};rows={};executables=set()
    need(len(record['records'])==9 and record['begin']<=record['end'],'observations')
    for label,item in record['records'].items():
        which=item['side'];m=re.fullmatch('codex_hepta_(agentd|ndu|bellman_operator)-([0-9a-f]{16})',label)
        need(m and which in (0,1,2)and item['time']<=record['begin'],'post-run identity')
        owner='hepta-'+m[1].replace('_','-')
        values=parse(label,item)
        for path in values:
            _,lib,f=path.split('/',2);need(f in inventory[lib],'source census')
        if which==0:
            need(label in names and list(item['observations'])==[label],'historical name')
            need(any(row['executable']==label and row['start']<=item['time']<=row['end']for row in commands.values()),'mtime in earlier test interval')
            executables.add(label);harness.update(values)
        else:
            need(set(item['observations'])=={'lib'+label+'.rlib','lib'+label+'.rmeta'},'library declaration')
            normal.update(values)
        key=files.setdefault(owner,{})
        need(which not in key and not any(item['observations'].values()),'post-run path inventory')
        key[which]=values
    need(executables==names and len(files)==3,'harness set')
    fixtures={k for k in harness if not k.endswith('.rs')}
    need(fixtures=={'codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1'+tail+'.bin'for tail in ['','-rows']},'two file fixtures')
    need(normal<harness and cases<=harness-normal and not cases&normal,'test source membership')
    need((delta&harness)-(delta&normal)=={AG+'research_joint_portfolio_tests.rs'} and
        delta-harness=={ND+'bin/ndu-modality-portfolio.rs'},'changed source allocation')
    for owner,group in files.items():
        need(group[1]==group[2]and group[1]<group[0],'same regular source set twice')
        refs=group[0]-fixtures
        need(all(q.startswith('codex-rs/'+owner+'/src/')for q in refs),'local Rust ownership')
        matched=sorted(cases&refs)
        rows[owner]=dict(ordinary_files=len(group[1]),ordinary_set=sig(sorted(group[1])),test_rust_files=len(refs),
            ordinary_delta=sorted(delta&group[1]),test_delta=sorted(delta&refs),test_files=matched,
            cases=sum(1 for k,i in old.values()if k in matched))
        if include_actions:
            target='//codex-rs/'+owner+':'+owner
            observed=set(data('owner-actions-883')['observed']['actual'][target]['sources'])
            need(refs<=observed,'same Rust source names in Bazel inputs')
            rows[owner].update(configured_inputs=len(observed),outside_cargo_harness=sorted(observed-refs))
    return dict(observation=record['begin'],present_harness_outputs=0,source_name_match_only=True,
        ordinary_rust_files=len(normal),test_rust_files=len(harness-fixtures),fixture_paths=sorted(fixtures),
        ordinary_changed=len(normal&delta),test_changed=len(harness&delta),verified_case_sources=len(cases),
        historical_cases=len(old),libraries=rows,production_activation=False,rerun_performed=False)
if __name__=='__main__':
    need(sys.argv[1:]in ([],['--with-actions']),'selection')
    print(json.dumps(inspect(bool(sys.argv[1:])),sort_keys=True,indent=1))
