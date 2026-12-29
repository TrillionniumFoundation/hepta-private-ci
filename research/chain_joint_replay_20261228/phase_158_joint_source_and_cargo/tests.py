"""Bind each filtered Cargo test to its driver, task receipt, observed source, and native log."""
import base64,zlib,re,json,sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parent))
from trees import need,sha,data,read,unpack,front,lookup,obj,LOCKS,PRIVATE,JOINT,LIB
MATRIX=[('agent-portfolio','agentd','research_joint_portfolio',7,281),
        ('agent-retain','agentd','retained_selection',4,284),
        ('bellman','bellman-operator','joint_',22,43),
        ('ndu','ndu','modality_portfolio',6,153)]
def digest(k):return type(k)is str and re.fullmatch('[a-f0-9]{64}',k)is not None
def sources():return unpack('tests','474b6c5a21a6e0f46be2e7f963fb9246da01b2ca046c292d8b2a0db863500fd6')
def verify_receipts(obs):
    jobs=data('jobs')
    need(set(jobs)=={'s151join','s151cargo','s158audit','s158observe1','s158sources1'},'job coverage')
    for k,q in jobs.items():
        need(q['task']==k and q['host']=='rog' and digest(q['driver_sha256']),'job metadata')
        if k!='s151cargo':need(q['exit']==0,'terminal observation')
    for job in ('s151join','s158audit'):
        row=data('rog-'+job+'-succeeded')
        need(row['host']=='rog'and row['state']=='succeeded'and row['exit']==0 and row['tag']==job and
             row['job_id']==jobs[job]['job']and sha(row['output'].encode())==jobs[job]['output_sha256'],'native receipt '+job)
        if job=='s151join':
            need('verified '+PRIVATE[1]+' 22612 'in row['output'] and 'verified '+JOINT[1]+' 22708 'in row['output']and
                 '\nmetadata 3\nroot format 0 'in row['output']and '\nready '+JOINT[1]+'\n'in row['output'],'joined format and metadata')
        else:need(row['output'].strip()=='sealed 9716 '+obs['cases_sha256']+' 39','case extraction receipt')
    for job in ('s151cargo','s158audit'):
        need(sha(read('rog-'+job+'.py.txt'))==jobs[job]['driver_sha256'],'driver hash')
    need(sha(read('cargo-prefix.log'))==jobs['s151cargo']['stdout_prefix_sha256']=='b558f450a8145554b6fcfd4e29cab63be8c340ed864bea8fa06b25f1e5aea204','execution prefix')
    need(sha(read('native.json'))=='7f3522ab0ba298727349b656e67a52cdbd183a173607f8a1f51ba9eaf1d709e7','observer output')
    bound=jobs['s158observe1']['bound']
    need(zlib.decompress(base64.b64decode(bound,validate=True))==read('native.json'),'native bytes')
    stdout='BOUND '+sha(read('native.json'))+' '+bound+'\nNODES '+obs['frontier_sha256']+' '+read('frontier.zb64').decode()+'\n'
    need(sha(stdout.encode())==jobs['s158observe1']['output_sha256'],'observer stdout')
    stdout='TESTS 474b6c5a21a6e0f46be2e7f963fb9246da01b2ca046c292d8b2a0db863500fd6 '+read('tests.zb64').decode()+'\n'
    need(sha(stdout.encode())==jobs['s158sources1']['output_sha256'],'test files stdout')
    need(obs['tree']==JOINT[1]!=obs['git_head'][1]and obs['files']==22708 and obs['total_bytes']==395246536,'indexed checkout')
    need(obs['modes']=={'100644':22613,'100755':94,'120000':1}and all(digest(obs[k])for k in ('manifest_sha256','index_sha256')),'mode counts')
    emitted=dict(data('join151-published')['files'])
    nodes=front()
    need(obs['locks']==LOCKS and all(lookup(nodes,p)==['100644',emitted[p]]for p in LOCKS),'two locked inputs')
    need(sha(read('cases158.json'))==obs['cases_sha256']=='0006ff22a105bbd9dc8a4a937d3440c753a6ea1553e51d45eacf95784d84cd20','reported test excerpt')
def case_sources(obs,captured,nodes):
    files=obs['sources'];tests=captured['tests']
    need(len(files)==len(tests)==8,'eight files')
    unique={}
    for path,(oid,digest,size)in files.items():
        need(lookup(nodes,path)==['100644',oid],'source in tree')
        body=tests[oid];raw=body.encode()
        need(obj('blob',raw)==oid and sha(raw)==digest and len(raw)==size,'source identity')
        lines=body.splitlines()
        for i,s in enumerate(lines):
            if not i or lines[i-1].strip()!='#[test]':continue
            hit=re.match(r'\s*(?:async )?fn\s+(\w+)\s*\(',s)
            if not hit:continue
            module=Path(path).name.removesuffix('_tests.rs')
            name=module+'::tests::'+hit[1]
            need(name not in unique,'duplicate function');unique[name]=[path,i+1]
    assigned={};complete={}
    for _,pkg,selector,n,_ in MATRIX:
        names={k:pos for k,pos in unique.items() if selector in k and pos[0].startswith('codex-rs/hepta-'+pkg+'/src/')}
        need(len(names)==n and not set(assigned)&set(names),'test functions in retained files')
        assigned.update(names);complete[selector]=sorted(names)
    need(assigned==obs['cases']and len(assigned)==39,'exact source line mapping')
    return complete
def cases(obs,excerpts,captured,nodes):
    sources=case_sources(obs,captured,nodes);prefix=read('cargo-prefix.log').decode()
    tasks=[json.loads(row)for row in obs['tasks_prefix'].splitlines()]
    events=[];result={};used=set()
    dates=re.findall(r'(?m)^verified '+JOINT[1]+r' 22708 (\S+)$',prefix)
    need(len(dates)==2 and dates[0]<=dates[1] and dates[1]<=obs['start']<=obs['end'],'same root before and after')
    events.append('metadata 3\nverified '+JOINT[1]+' 22708 '+dates[0]+'\n')
    last=dates[0]
    for (task,package,selector,n,filtered),rec,e,native in zip(MATRIX,tasks,excerpts,obs['receipts'],strict=True):
        expected=['cargo','+1.96.0','test','--locked','--offline','-j','2','--lib','-p','codex-hepta-'+package,selector,'--','--test-threads=1']
        need(rec==e['record']and rec['argv']==expected and rec['task']==task==native['task']and rec['file']==task+'.log'and rec['rc']==0,'command receipt')
        full=e['log']
        need(digest(native['prefix_sha256'])and rec['sha256']==native['full_sha256'] and
             native['suffix_bytes']==len(full.encode())and rec['bytes']==native['prefix_bytes']+native['suffix_bytes'],'raw lengths and hashes')
        need(sha(full.encode())==e['log_sha256'],'excerpt digest')
        binary,=native['native_binaries'];used.add(binary)
        need(re.fullmatch('codex_hepta_'+package.replace('-','_')+'-[0-9a-f]{16}',binary),'harness name')
        body=captured['retained'][binary]
        need(body['bytes']>0 and body['executable']and digest(body['sha256']),'observed retained binary')
        names=e['cases']
        need(names==sources[selector]and len(set(names))==n,'expected test identities')
        reconstructed='running '+str(n)+' tests\n'+''.join('test '+name+' ... ok\n'for name in names)
        result_line=f'\ntest result: ok. {n} passed; 0 failed; 0 ignored; 0 measured; {filtered} filtered out; finished in '
        need(re.fullmatch(re.escape(reconstructed+result_line)+r'[0-9]+\.[0-9]+s\n\n',full),'all result rows')
        begin,=re.findall('(?m)^start '+task+r' (\S+)$',prefix)
        end,=re.findall('(?m)^finish '+task+' 0 '+rec['sha256']+' '+re.escape(full[-340:])+r' (\S+)$',prefix)
        for instant in [begin,end]:datetime.fromisoformat(instant)
        need(last<=begin<=end<=dates[1],'non-overlap');last=end
        events.extend(['start '+task+' '+begin+'\n','finish '+task+' 0 '+rec['sha256']+' '+full[-340:]+' '+end+'\n'])
        result[task]=dict(start=begin,end=end,passed=n,filtered=filtered,selector=selector,executable=binary)
    events.append('verified '+JOINT[1]+' 22708 '+dates[1]+'\n')
    need(prefix==''.join(events)and used==set(captured['retained'])and len(used)==3,'full recorded prefix')
    return result
def verify():
    obs=data('native')
    verify_receipts(obs)
    checks=cases(obs,data('cases158'),sources(),front())
    return dict(commit=JOINT[0],joint=JOINT[1],locks=LOCKS,observed_files=obs['files'],files_with_tests=8,
        commands=checks,passed=sum(v['passed']for v in checks.values()),full_suite=False,b04_ordinary_executed_by_these_commands=False,
        production_activation=False,raw_preambles_exported=False,reran_cargo=False)
if __name__=='__main__':print(json.dumps(verify(),sort_keys=True,indent=1))
