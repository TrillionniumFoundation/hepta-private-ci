"""Read-only replay. No code is compiled or invoked from the inspected commits."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
MOD='hepta-agentd/src/'
NAMES={
 'canonical_objective_handoff_uses_real_publication_and_exact_retry_stays_unready',
 'canonical_objective_handoff_keeps_half_configuration_and_production_closed',
 'canonical_objective_handoff_rejects_provider_returned_substitution_before_runner',
}


def require(ok,msg):
    if not ok:raise ValueError(msg)


def load(n):
    return json.loads((HERE/n).read_bytes())


def git(repo,*args):
    return subprocess.check_output(['git','--no-replace-objects','-C',str(repo),*args])


def verify_git(repo,v):
    dependency=load('DEPENDENCY.json')
    raw=git(repo,'cat-file','blob',v['commits']['robust']+':'+dependency['path'])
    require(hashlib.sha256(raw).hexdigest()==dependency['sha256'],'compiled registry')
    for label,c in v['commits'].items():
        root=c+':codex-rs'
        def at(p):return git(repo,'rev-parse','--verify',root+p).decode().strip()
        require(at('')==v['codex_rs_trees'][label],'root')
        require(at('/hepta-agentd')==v['agentd_trees'][label],'agentd')
        for p,h in v['dependency_inputs'].items():require(at('/'+p)==h,p)
        names={}
        for item in git(repo,'ls-tree','-rz',c,'--','codex-rs/hepta-agentd/src').split(b'\0'):
            if item:
                meta,name=item.split(b'\t',1)
                names[Path(name.decode()).relative_to('codex-rs/hepta-agentd/src').as_posix()]=meta.split()[2].decode()
        for p,h in v['agentd_src'][label].items():require(names.get(p)==h,p)
    diff=git(repo,'diff','--no-renames','--name-status','-z',v['commits']['pinned'],
             v['commits']['robust'],'--','codex-rs/').split(b'\0')
    require(not diff.pop(),'delimiter')
    buckets={}
    for state,p in zip(diff[::2],diff[1::2],strict=True):
        name=p.decode()
        require(not name.endswith(('/Cargo.lock','/Cargo.toml')),'changed dependency declaration')
        directory=name.split('/')[1]
        buckets.setdefault(directory,Counter())['deleted' if state==b'D' else 'added_or_changed']+=1
    require(set(buckets)==set(v['changed_directories']),'changed roots')
    for d,c in buckets.items():
        for key in ('deleted','added_or_changed'):
            require(c[key]==v['changed_directories'][d][key],'changed count')


def tree(p,base,lines):
    import os
    entries=[]
    total=0
    for file in sorted(p.iterdir()):
        name=file.name.encode()
        if file.is_symlink():
            raw=os.readlink(file).encode()
            mode=b'120000'
        elif file.is_dir():
            mode=b'40000'
            oid,count=tree(file,base,lines)
            total+=count
        else:
            mode=b'100755' if file.stat().st_mode&0o111 else b'100644'
            raw=file.read_bytes()
            if file.suffix=='.rs':
                lines.append((file.relative_to(base).as_posix(),raw.decode(errors='replace')))
        if mode!=b'40000':
            oid=hashlib.sha1(b'blob %d\0'%len(raw)+raw).digest()
            total+=1
        entries.append((name+(b'/' if mode==b'40000' else b''),mode+b' '+name+b'\0'+oid))
    body=b''.join(value for _,value in sorted(entries))
    return hashlib.sha1(b'tree %d\0'%len(body)+body).digest(),total


def verify_tree(root,v):
    dependency=load('DEPENDENCY.json')
    raw=(root.parent/dependency['path']).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==dependency['sha256'] and
            hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==dependency['blob'],'external registry')
    files=[]
    digest,count=tree(root,root,files)
    require(digest.hex()==v['codex_rs_trees']['robust'] and count==10633,'exact codex-rs tree')
    calls=load('CALLS.json')
    require(len(files)==calls['files']==6843,'Rust cohort')
    for k,expected in calls['symbols'].items():
        actual=[]
        for name,text in sorted(files):
            if k not in text:continue
            for line,s in enumerate(text.splitlines(),1):
                if k in s:actual.append([name,line])
        require(sorted(actual)==sorted(expected),'call sites '+k)


def verify_receipts():
    v=load('VERSIONS.json')
    t=load('TREE.json')
    s=load('TEST.json')
    first=load('FIRST.json')
    require(first['status']==101 and not first['success'] and first['tests']==[] and
            first['args']==s['args'] and first['tree']==s['tree'],'first attempt')
    dependency=load('DEPENDENCY.json')
    require(dependency['blob']=='e4a5965a06b0af917130bd929158e714684a91bc' and
            dependency['path']=='docs/modules/MODULES.json' and dependency['bytes']==60117,'dependency')
    require(v['commits']['robust']==t['commit']==s['commit'],'commit')
    require(v['codex_rs_trees']['robust']==t['tree']==s['tree'],'tree')
    require(t['root_verified'] and t['git_blobs']==10633 and t['changed']==268 and
            t['deleted']==11 and t['links_restored']==1 and t['local_extra_excluded']==2,'materialization')
    require(v['agentd_src']['main']==v['agentd_src']['pinned'],'source prefix')
    require(v['agentd_src']['main']['objective_canonical_input.rs'] is None,'no old handoff')
    require(v['agentd_src']['robust']['objective_canonical_input.rs'] is not None,'new handoff')
    require(v['agentd_src']['main']['objective_input.rs']==v['agentd_src']['robust']['objective_input.rs'],
            'unchanged observer')
    require(s['args']==['test','--offline','--locked','-p','codex-hepta-agentd','--lib',
                        'canonical_objective_handoff_','--','--test-threads=1'],'test selection')
    require(s['success'] and s['status']==0 and len(s['tests'])==3,'test result')
    require({l.split(' ...')[0].split('::')[-1] for l in s['tests'] if l.endswith(' ... ok')}==NAMES,
            'selected tests')
    return v


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--repository',type=Path)
    args.add_argument('--tree',type=Path,help='clean, isolated robust codex-rs only, without target')
    a=args.parse_args()
    v=verify_receipts()
    if a.repository:verify_git(a.repository,v)
    if a.tree:verify_tree(a.tree,v)
    print(json.dumps(dict(archived_checks=True,repository_checked=bool(a.repository),
                          clean_tree_checked=bool(a.tree),scope='not a production readiness test')))
