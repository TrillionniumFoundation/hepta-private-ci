"""Exact native selectors. Without --run or --replay print the static selection and stop."""
from pathlib import Path
import argparse,os,re,subprocess as sp,tempfile,json
D=Path(__file__).resolve().parent
u={'__name__':'physical','__file__':str(D/'physical.py')}
exec((D/'physical.py').read_bytes(),u)
need,sha,digest,executable,filehash,spec,inventory=(u[k]for k in ('need','sha','digest','executable','filehash','spec','inventory'))
expected={'pq_application_local_cli':(6,1),'pq_application_migration_v6':(4,1),'safetensors_080':(1,0),
 'pq_openssl_native':(5,0),'pq_root_v3_native':(9,0),'pq_account_native':(11,0),'tpq1_evp_interop':(6,0)}
def registered(group):
    selections=spec['selectors']
    return {'core':selections[:5],'more':selections[5:],'all':selections}[group]
def build(path):
    rec=json.loads(path.read_bytes());cat=inventory()
    need(rec['commit']==cat['sha'] and rec['tree']==cat['tree'] and rec['transferred_results']==0,'91 only')
    for name,h in rec['inputs'].items():need(filehash(D/name)==h,name)
    need(len(rec['harness'])==rec['elf_count']==389 and digest(rec['harness'])==rec['elf_digest'],'ELF roster')
    need(digest(sorted(r['target']for r in rec['harness'].values()))==cat['full_test_sha256'],'exact target triples')
    return rec
def case_args(case,ignored):
    return ['--exact',case,'--test-threads=1']+(['--ignored']if ignored else [])
def names(b):
    lines=b.decode().splitlines()
    keys=[s.removesuffix(': test')for s in lines if s.endswith(': test')]
    need(len(keys)==len(set(keys)),'unique selectors')
    return sorted(keys)
def verify_case(raw,case,rc):
    lines=raw.decode().splitlines()
    need(rc==0 and lines.count('running 1 test')==1 and lines.count('test '+case+' ... ok')==1,'exact one passed '+case)
    summaries=[l for l in lines if l.startswith('test result: ')]
    need(len(summaries)==1 and re.match(r'^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; [0-9]+ filtered out;',summaries[0]),'terminal '+case)
def read_native(space,out,group,rec):
    root=space/'source';target=space/'artifacts'
    dev=rec['cli_at_readback'];cli=target/dev['filename']
    def cli_bound():
        need(executable(cli)=={k:dev[k]for k in ('bytes','sha256')},'ordinary CLI file match')
    need(u['project'](root)==inventory(),'tracked source')
    need(filehash(space/'tests.jsonl')==rec['phases']['tests']['log_sha256'],'Cargo test input')
    cli_bound()
    out.mkdir(exist_ok=False)
    filenames={tuple(r['target']):name for name,r in rec['harness'].items()}
    invocations={}
    def call(label,elf,crate,args):
        files=out/(label+'.log')
        before=executable(elf)
        need(before=={k:rec['harness'][elf.name][k]for k in ('sha256','bytes')},'exact ELF for '+label)
        with tempfile.TemporaryDirectory(prefix='tr91-')as temp:
            need(Path(temp).stat().st_mode & 0o777==0o700,'private scratch')
            env=dict(os.environ,TMPDIR=temp,TEMP=temp,TMP=temp)
            data=sp.run([str(elf),*args],cwd=crate,env=env,stdout=sp.PIPE,stderr=sp.STDOUT)
        files.write_bytes(data.stdout)
        after=executable(elf)
        record=dict(name=elf.name,cwd=str(crate.relative_to(root)),arguments=args,sha256=sha(data.stdout),rc=data.returncode,
               before=before['sha256'],after=after['sha256'])
        with (out/'records.jsonl').open('a',encoding='utf8')as f:f.write(json.dumps([label,record],sort_keys=True)+'\n')
        need(after==before and data.returncode==0,'native invocation '+label)
        invocations[label]=record
        return data.stdout
    for label,p,t,case,ignored in registered(group):
        crate=root/'trillionnium/crates'/p
        elf=target/'debug/deps'/filenames[p,'test',t]
        if t+'-all'not in invocations:
            ls=names(call(t+'-all',elf,crate,['--list','--format','terse']))
            skip=names(call(t+'-ignored',elf,crate,['--list','--format','terse','--ignored']))
            need((len(ls),len(skip))==expected[t] and set(skip)<=set(ls),('native roster',t))
        need(case in names((out/(t+'-all.log')).read_bytes()) and
             (case in names((out/(t+'-ignored.log')).read_bytes()))==ignored,label)
        if label=='ordinary':
            cli_bound()
            need(os.fsencode(cli)in elf.read_bytes(),'compiled ordinary CLI path')
        raw=call(label,elf,crate,case_args(case,ignored))
        if label=='ordinary':cli_bound()
        verify_case(raw,case,0)
    cli_bound()
    with (out/'end.json').open('x')as f:json.dump(dict(group=group,invocations=len(invocations),cli=dev['sha256'],
        table_sha256=filehash(out/'records.jsonl'),tests_jsonl=rec['phases']['tests']['log_sha256'],
        runner=filehash(D/'cases.py'),elf_digest=rec['elf_digest']),f,sort_keys=True)
def replay(out,group,rec):
    end=json.loads((out/'end.json').read_bytes())
    index=out/'records.jsonl'
    need(end['group']==group and end['table_sha256']==filehash(index) and end['runner']==filehash(D/'cases.py'),'group')
    need(end['cli']==rec['cli_at_readback']['sha256'] and end['tests_jsonl']==rec['phases']['tests']['log_sha256']
         and end['elf_digest']==rec['elf_digest'],'pinned batch')
    lines=[json.loads(l)for l in index.read_bytes().splitlines()]
    log=dict(lines)
    need(len(log)==len(lines)==end['invocations'],'receipts')
    called=set();summary={};tables={}
    def consume(key,p,t,args):
        call=log[key];target=rec['harness'][call['name']]
        need(target['target']==[p,'test',t] and target['sha256']==call['before']==call['after'],'ELF '+key)
        need(call['cwd']=='trillionnium/crates/'+p and call['arguments']==args and call['rc']==0,'exact args '+key)
        b=(out/(key+'.log')).read_bytes()
        need(sha(b)==call['sha256'],'native output '+key);called.add(key)
        return b
    for label,p,t,case,ignored in registered(group):
        if t not in tables:
            ls=names(consume(t+'-all',p,t,['--list','--format','terse']))
            sk=names(consume(t+'-ignored',p,t,['--list','--format','terse','--ignored']))
            need((len(ls),len(sk))==expected[t] and set(sk)<=set(ls),'harness counts')
            tables[t]=[ls,sk]
        ls,sk=tables[t];need(case in ls and (case in sk)==ignored,'ignored scope '+case)
        verify_case(consume(label,p,t,case_args(case,ignored)),case,log[label]['rc'])
        summary[label]=dict(test=case,explicit_ignore=ignored,raw_sha256=log[label]['sha256'])
    need(set(log)==called,'exact receipts')
    print(json.dumps(dict(commit=rec['commit'],harness=rec['elf_digest'],labels=summary,passed=len(summary),
     explicitly_ignored_run=sum(x['explicit_ignore']for x in summary.values()),inherited=0,production_activation=False,
     records_sha256=end['table_sha256']),indent=1,sort_keys=True))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--group',choices=['core','more','all'],default='core')
    p.add_argument('--finished',type=Path)
    p.add_argument('--physical',type=Path)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--run',type=Path,help='new, separate output directory')
    mode.add_argument('--replay',type=Path,help='saved invocation directory')
    a=p.parse_args()
    if a.run or a.replay:
        need(a.physical is not None,'completed physical receipt')
        rec=build(a.physical)
        if a.run:
            need(a.finished is not None,'finished run')
            base=a.finished.resolve()
            need(not a.run.resolve().is_relative_to(base),'standalone output')
            read_native(base,a.run,a.group,rec)
        replay(a.run or a.replay,a.group,rec)
    else:print(json.dumps(registered(a.group),indent=1))
