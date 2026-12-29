"""Read a completed #91 run only. Source is a staged checkout, not necessarily HEAD."""
from pathlib import Path
import argparse,hashlib,json,os
D=Path(__file__).resolve().parent
u={'__name__':'source','__file__':str(D/'source.py')}
exec((D/'source.py').read_bytes(),u)
need,digest,sha,filehash,spec,projects,project=[u[k]for k in ('need','digest','sha','filehash','spec','projects','project')]
def inventory():
    value=json.loads((D/'projection.json').read_bytes())
    need(value['sources_sha256']==filehash(D/'sources.json') and value['tree']==spec['commits']['91']['tree'],'reference')
    return value
def stamp(p):
    s=p.stat()
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns
def executable(p):
    need(p.is_file() and not p.is_symlink() and os.access(p,os.X_OK),'executable '+p.name)
    tag=stamp(p)
    h=hashlib.sha256()
    with p.open('rb')as f:
        b=f.read(4);need(b==b'\x7fELF','Linux ELF')
        h.update(b)
        while b:=f.read(1024*1024):h.update(b)
    need(stamp(p)==tag,'changed while hashing '+p.name)
    return dict(bytes=tag[2],sha256=h.hexdigest())
def compiler(space,mode,catalog):
    src=space/'source';target=space/'artifacts'
    log=space/(mode+'.jsonl')
    start=stamp(log); h=hashlib.sha256()
    members=catalog['members']
    sources={tuple(x[:3]):x[3]for x in catalog['all_targets']}
    expected=projects(catalog['all_targets'],mode)
    seen=[];harness={};dependencies={};other_bins={};fresh=0;message_count=0;ended=False
    with log.open('rb')as f:
        for line in f:
            h.update(line)
            if not line.strip():continue
            r=json.loads(line)
            need(not ended,'unexpected record after terminal')
            reason=r['reason'];message_count+=1
            if reason=='build-finished':
                need(r['success']is True,mode+' unsuccessful');ended=True
            if reason!='compiler-artifact':continue
            m=Path(r['manifest_path']);name=m.parent.name;t=r['target']
            kind,=t['kind'];entry=t['name']
            if entry in spec['reference85']['external_crates']:
                dependencies[entry]=r['package_id'].rsplit('#',1)[-1]
            if name not in members:continue
            need(m.resolve()==src/'trillionnium'/'crates'/name/'Cargo.toml','manifest '+name)
            need(sorted(r['features'])==sorted(members[name]['features']),('all-features',name))
            rel=sources[name,kind,entry]
            need(Path(t['src_path']).resolve()==src/rel,'target '+rel)
            test=r['profile']['test'];need(type(test)is bool,'test profile')
            seen.append([name,kind,entry,'test'if test else 'other'])
            fresh+=int(r['fresh'])
            if test and mode=='tests':
                p=Path(r['executable'])
                need(p.is_absolute() and p.parent.resolve()==target/'debug/deps' and
                  str(p)in r['filenames']and p.name not in harness,'test output '+entry)
                harness[p.name]=[name,kind,entry]
            if not test and kind=='bin'and mode in ('build','tests'):
                expected_path=target/'debug'/entry
                if expected_path in [Path(o).resolve()for o in r['filenames']]:
                    other_bins[entry]=str(expected_path.relative_to(target))
    need(ended and stamp(log)==start,mode+' complete stable Cargo file')
    need(dependencies==spec['reference85']['external_crates'],('resolved dependencies',mode,dependencies))
    if sorted(seen)!=expected:
        from collections import Counter
        a=Counter(map(tuple,seen)); b=Counter(map(tuple,expected))
        raise ValueError((mode,'expected, actual',len(expected),len(seen),'missing',list((b-a).items())[:5],'extra',list((a-b).items())[:5]))
    need(digest(expected)==catalog['expected'][mode]['expected_sha256'],'projection')
    if mode=='tests':
        need(len(harness)==389 and digest(sorted(harness.values()))==catalog['full_test_sha256'],'389 tests')
    return dict(log_sha256=h.hexdigest(),size=start[2],messages=message_count,workspace_artifacts=len(seen),fresh=fresh,
       projection_sha256=digest(sorted(seen)),dependencies=dependencies,normal_bins=other_bins,
       test_profile_rows=sum(o[3]=='test'for o in seen)),harness
def verify(space):
    cat=inventory()
    need(project(space/'source')==cat,'current declarations')
    phases={}
    for m in ('check','build','tests'):
        phases[m],harness=compiler(space,m,cat)
    exe='trnm-pon-node'
    need(any(d['normal_bins'].get(exe)=='debug/'+exe for d in phases.values()),'ordinary binary path in cargo metadata')
    target=space/'artifacts'
    paths=[target/'debug/deps'/name for name in sorted(harness)]+[target/'debug'/exe]
    initial=[stamp(p)for p in paths]
    mapped={p.name:dict(target=harness[p.name],**executable(p))for p in paths[:-1]}
    ordinary=executable(paths[-1]);ordinary['filename']='debug/'+exe
    need(initial==[stamp(p)for p in paths],'stable ELF census')
    need(all(filehash(space/(k+'.jsonl'))==v['log_sha256']for k,v in phases.items()),'logs still fixed')
    return dict(commit=cat['sha'],tree=cat['tree'],source_kind=cat['identity'],phases=phases,
       profile='Linux workspace all features',harness=mapped,elf_digest=digest(mapped),elf_count=len(mapped),
       harness_bytes=sum(v['bytes']for v in mapped.values()),cli_at_readback=ordinary,
       selector_tests_run_by_this_program=0,transferred_results=0,production_activation=False,
       inputs={x:filehash(D/x)for x in ('sources.json','projection.json','source.py','physical.py')})
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--finished',required=True,type=Path,help='completed pinned91 directory only')
    dest=ap.add_mutually_exclusive_group()
    dest.add_argument('--out',type=Path)
    dest.add_argument('--check',type=Path)
    args=ap.parse_args()
    rec=verify(args.finished.resolve())
    raw=(json.dumps(rec,sort_keys=True,indent=1)+'\n').encode()
    if args.out:
        with args.out.open('xb')as f:f.write(raw)
    elif args.check:need(args.check.read_bytes()==raw,'repeat read')
    else:print(raw.decode(),end='')
    if args.out or args.check:print('PASS',sha(raw),rec['elf_count'],rec['harness_bytes'])
