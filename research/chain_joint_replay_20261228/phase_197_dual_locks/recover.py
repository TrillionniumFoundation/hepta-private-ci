"""Recover both original lockfile pairs and verify full historical roots, key coverage and exact package deltas."""
from pathlib import Path
import sys,json,base64,re,zlib,tomllib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from trees import read,data,obj,need,sha,lookup,rewrite,front,direction,MAIN
from verify import check
def reconstruct():
    report,current=check()
    archived=data('prior-job')
    need(archived['exit']==0 and archived['state']=='succeeded'and archived['host']=='rog','native archive')
    label,h,encoded=archived['output'].split()
    raw=zlib.decompress(base64.b64decode(encoded,validate=True))
    need(label=='PREVIOUS'and h==sha(raw),'old-lock transport')
    note=json.loads(raw);need(note['program']==sha(read('recover_prior.py'))and set(note['files'])==set(current),'observation')
    prior=data('precursor')
    root,main=rewrite(front(),{k:prior.get(k)for k in direction(1)}|{'codex-rs/hepta-agentd/src/lib.rs':direction(0)['codex-rs/hepta-agentd/src/lib.rs']})
    need(root==MAIN[1],'prior main root')
    original={};details={}
    for name,row in note['files'].items():
        src=current[name];base=src.splitlines(keepends=True)
        need(sha(src)==row['input'],'present lock')
        blocks=[];end=0
        for part in row['edits']:
            if type(part)is str:
                blocks.append(base64.b64decode(part,validate=True));continue
            i,j=part;need(0<=end<=i<j<=len(base),'ordered retained fragment')
            blocks.extend(base[i:j]);end=j
        body=b''.join(blocks)
        need(len(body)==row['bytes']and sha(body)==row['sha256']and obj('blob',body)==row['blob'],'exact old lock')
        need(lookup(main,name)==['100644',row['blob']]==prior[name],'previous tree member')
        original[name]=body
        details[name]=dict(git_blob=row['blob'],sha256=row['sha256'],bytes=len(body),segments=len(row['edits']))
    bazel=[json.loads(x['MODULE.bazel.lock'])for x in [original,current]]
    cargo=[tomllib.loads(x['codex-rs/Cargo.lock'].decode())for x in [original,current]]
    need([x['lockFileVersion']for x in bazel]==[26,28]and [x['version']for x in cargo]==[4,4],'versions')
    tables=[{(x['name'],x['version'],x.get('source','')):x for x in doc['package']}for doc in cargo];old,new=tables
    need(all(len(table)==len(doc['package'])for table,doc in zip(tables,cargo,strict=True)),'all identities')
    added=new.keys()-old.keys();changed={k for k in new.keys()&old.keys()if new[k]!=old[k]}
    need(old.keys()<new.keys()and len(added)==8 and len(changed)==3,'observed package delta')
    need(not any(n.startswith('trnm-')for n,_,_ in old),'historical public dependencies')
    facts=[d['facts']['@@rules_rs+//rs:extensions.bzl%crate']for d in bazel]
    need(facts[0].keys()<facts[1].keys(),'additional fact keys')
    additions=facts[1].keys()-facts[0].keys()
    derived={s+'_'+n if s.startswith('git+')else n+'_'+v for n,v,s in added}
    need(additions==derived,'exact match between eight added keys')
    altered=[k for k in facts[0]if facts[0][k]!=facts[1][k]]
    need(len(altered)==7,'observed changed fact data')
    identities=lambda values:sorted(n+'@'+v for n,v,s in values)
    report.update(prior_main_commit=MAIN[0],prior_main_locks=details,prior_bazel_format=26,prior_cargo_format=4,
        prior_cargo_packages=len(old),added_package_identities=identities(added),changed_existing_package_entries=identities(changed),
        all_added_keys_match=True,removed_cargo_identities=0,added_fact_keys=len(additions),changed_existing_fact_entries=len(altered),
        prior_registry_files=len(bazel[0]['registryFileHashes']),prior_fact_count=len(facts[0]))
    return report,dict(main=original,candidate=current)
if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--extract',type=Path)
    args=ap.parse_args();result,pairs=reconstruct()
    if args.extract:
        args.extract.mkdir(mode=0o700)
        for label,locks in pairs.items():
            for name,body in locks.items():
                p=args.extract/label/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                with p.open('xb')as f:f.write(body)
    print(json.dumps(result,sort_keys=True,indent=1))
