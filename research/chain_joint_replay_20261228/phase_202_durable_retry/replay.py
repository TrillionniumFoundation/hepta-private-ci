"""Standard library replay of a sealed #202 two-bootstrap test and a separate query-only supplement."""
from pathlib import Path
import base64,hashlib,json,re,zlib
from witness import nodes, require, git_id

D=Path(__file__).resolve().parent
BASE='b83ec8ca57a014eaebce216e3daa77e5127c1b09'
SEAL='9a1484883d8dd87fc10f4903f34d528d9bb00d54fe866c8e8767c049a5ccfa24'
PREFIX='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
NATIVE='cell::discovery::sequence_tests::tcp_two_bootstraps_newer_owner_sequence_never_dials_superseded_endpoint'
COLD='cell::discovery::tests::reopened_rendezvous_serves_a_durable_record_to_a_fresh_tcp_client'
RETRY='cell::discovery::directory::deadline_tests::publish_commit_contention_keeps_original_deadline'
def sha(b):return hashlib.sha256(b).hexdigest()
def decode(s):return zlib.decompress(base64.b64decode(s,validate=True))
def read(name):return (D/name).read_bytes()
def item(name):
    record=json.loads(read(name+'.receipt.json'))
    require(record['host']=='ai395' and record['job_id']==read(name+'.job').decode().strip(),'receipt binding')
    require((record['state'],record['exit'])==('succeeded',0),'receipt state')
    return record['output']
def prior():
    manifest=read('manifest202')
    require(sha(manifest)==SEAL,'prior seal')
    entries={name:key for key,name in [line.split('  ')for line in manifest.decode().splitlines()]}
    for f in ['result.json','witness.py','tests.rs','directory_deadline_tests.rs']:
        require(sha(read('summary202.json' if f=='result.json' else f))==entries[f],'prior file')
    result=json.loads(read('summary202.json'))
    require(result['candidate_tree']==BASE,'candidate')
    return result
def verify_positive():
    initial=prior()
    source=item('source')
    path=PREFIX+'sequence_tests.rs'
    src=read('sequence_tests.rs')
    require(f'source {path} {sha(src)} {git_id("blob",src)}'in source,'source binding')
    [blob]=re.findall(r'^file (\S+)$',source,re.M)
    require(decode(blob)==src,'sequence source')
    out=item('positive')
    [(seal,z)]=re.findall(r'^seal (\S+) (\S+)$',out,re.M)
    plain=decode(z)
    require(sha(plain)==seal,'original log')
    doc=json.loads(plain)
    require(doc['disk']=='ext4 259:2'and doc['exe_sha256']==initial['binary_sha256']and doc['roster_sha256']==initial['roster_sha256'],'native placement')
    require(doc['argv']==[NATIVE,'--exact','--nocapture','--test-threads=1'],'native selector')
    require(sha(doc['log'].encode())==doc['log_sha256']and doc['exit']==101,'native output')
    log=doc['log']
    require('running 1 test'in log and 'FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 1002 filtered out;'in log,'native result')
    [elapsed]=re.findall(r'phase=startup role=peer setup_elapsed_ns=(\d+) outcome=Err\(Timeout\)',log)
    [failed]=re.findall(r'phase=setup_failed elapsed_ns=(\d+)',log)
    require(10**10<int(elapsed)<=int(failed)<=doc['elapsed_ns'],'setup time')
    require(all(phase not in log for phase in ('phase=announce','phase=discovery','phase=exchange')),'no announcement')
    return dict(argv=doc['argv'],exit=doc['exit'],binary=doc['exe_sha256'],duration_ns=doc['elapsed_ns'],startup_elapsed_ns=int(elapsed),setup_failed_ns=int(failed),sha256=doc['log_sha256'])
def initial_trees():
    tree_map=nodes({'nodes':json.loads(decode(read('git202.b64').strip()))})
    for f in ('tests.rs','directory_deadline_tests.rs','sequence_tests.rs','timing_probe.rs'):
        oid=BASE
        for part in (PREFIX+f).split('/'):
            mode,oid=tree_map[oid][part]
        require(mode=='100644' and oid==git_id('blob',read(f)),'test source')
    return tree_map
def apply(changes):
    chunks=changes.decode().split('diff --git ')
    require(chunks.pop(0)==''and len(chunks)==2,'diff count')
    revised={}
    for section in chunks:
        lines=section.splitlines(keepends=True)
        a,b=lines.pop(0).strip().split()
        path=a[2:]
        require(a=='a/'+path and b=='b/'+path and path in (PREFIX+'tests.rs',PREFIX+'directory_deadline_tests.rs'),'patch path')
        old=read(path.split('/')[-1])
        index=lines.pop(0)
        require(lines.pop(0)=='--- '+a+'\n' and lines.pop(0)=='+++ '+b+'\n','diff header')
        original=old.decode().splitlines(keepends=True)
        pos=0
        output=[]
        while lines:
            match=re.fullmatch(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@.*\n',lines.pop(0))
            require(match,'hunk')
            first,count,at,n=[int(x or 1)for x in match.groups()]
            require(pos<=first-1<=len(original),'hunk origin')
            output.extend(original[pos:first-1])
            pos=first-1
            require(len(output)==at-1,'hunk target')
            while lines and not lines[0].startswith('@@ '):
                row=lines.pop(0)
                require(row[:1]in (' ','+','-'),'line')
                if not row.startswith('+'):
                    require(row[1:]==original[pos],'context')
                    pos+=1
                if not row.startswith('-'):output.append(row[1:])
            require(pos==first-1+count and len(output)==at-1+n,'counts')
        data=''.join(output+original[pos:]).encode()
        require(index=='index '+git_id('blob',old)+'..'+git_id('blob',data)+' 100644\n','blob identity')
        revised[path]=data
    require(len(revised)==2 and revised[PREFIX+'tests.rs'].startswith(read('tests.rs')),'test extension')
    return revised
def resulting_tree(revised):
    trees=initial_trees()
    def rewrite(oid,level):
        data=bytearray()
        for name,(mode,child) in trees[oid].items():
            full=level+name
            if full in revised:
                child=git_id('blob',revised[full])
            elif mode=='40000'and any(path.startswith(full+'/')for path in revised):
                child=rewrite(child,full+'/')
            data.extend((mode+' '+name).encode()+b'\0'+bytes.fromhex(child))
        return git_id('tree',bytes(data))
    return rewrite(BASE,'')
def query_patch(text):
    [(tree,digest,z)]=re.findall(r'^PATCH (\S+) (\S+) (\S+)$',text,re.M)
    patch=decode(z)
    require(sha(patch)==digest,'patch digest')
    revised=apply(patch)
    require(resulting_tree(revised)==tree,'supplemental source tree')
    base=read('directory_deadline_tests.rs')
    new=revised[PREFIX+'directory_deadline_tests.rs']
    expect1=b'.expect("released retry publication")'
    expect2=b'.expect("released retry lookup")'
    require(new.count(expect1)==new.count(expect2)==1,'diagnostic contexts')
    # Rustfmt may break long calls onto several lines; compare exact non-whitespace forms.
    normal=lambda data:b''.join(data.split())
    require(normal(new.replace(expect1,b'.unwrap()').replace(expect2,b'.unwrap()'))==normal(base),'unchanged macro control flow')
    return tree,patch
def derive(trace):
    roles={}
    events=[]
    for ln in trace.splitlines():
        if 'cell_rendezvous_timing_event 'not in ln:continue
        d=dict(re.findall(r'(\w+)=(\S+)',ln))
        r=roles.setdefault(d['role'],[])
        require(int(d['sequence'])==len(r),'event continuity')
        r.append(d)
        events.append(d)
    counts={}
    commits=[]
    for role,group in roles.items():
        [buffer]=re.findall('cell_rendezvous_timing_buffer role='+role+r' .+? used=(\d+) overflow=0 ',trace)
        require(int(buffer)==len(group),'buffer count')
        counts[role]=dict(events=len(group),clock_cas=sum(e['stage']=='directory_clock_cas'and e['outcome']=='ok'for e in group),
                         reuse=sum(e['stage']=='directory_reuse_floor'for e in group),
                         completed_readbacks=sum(e['stage']=='directory_readback_commit'and e['outcome']=='ok'for e in group))
        for i,x in enumerate(group):
            if x['stage']!='directory_write_commit'or x['outcome']=='begin':continue
            y=group[i-1]
            require(y['stage']==x['stage']and y['outcome']=='begin'and x['deadline_ns']==y['deadline_ns'],'commit pairing')
            commits.append(dict(role=role,sequence=int(y['sequence']),ordinal=int(y['ordinal']),kind=y['kind'],outcome=x['outcome'],begin_ns=int(y['at_ns']),elapsed_ns=int(x['at_ns'])-int(y['at_ns']),expired=x['expired']))
    return dict(roles=counts,commits=sorted(commits,key=lambda x:x['begin_ns'])),events
def inspect():
    result={'original_tree':BASE,'original_sequence':verify_positive()}
    t=item('query')
    tree,patch=query_patch(t)
    require(read('query.patch')==patch,'patch file')
    result['supplement_tree']=tree
    for name in ['query-dev','query-rustfmt','query-format','staged-query','build-query','query-lint']:
        require(name+' 0 ' in t,'step: '+name)
    require('tree '+BASE+' 5695 36222' in t and 'tree '+tree+' 5695 36222'in t,'source counts')
    [(binary,exe,roster)]=re.findall(r'^ready query (\S+) (\S+) (\S+) 1004$',t,re.M)
    result['supplement_binary']=exe
    result['supplement_roster']=roster
    [attempts]=re.findall(r'^ATTEMPTS (\S+)$',t,re.M)
    attempts=[json.loads(a)for a in decode(attempts).splitlines()]
    logs={}
    for i,h,z in re.findall(r'^TRIAL (\d+) (\S+) (\S+)$',t,re.M):
        b=decode(z)
        require(sha(b)==h,'trial digest')
        logs[int(i)]=b.decode()
    require(len(attempts)==len(logs)==2,'denominator')
    for i,(entry,name) in enumerate(zip(attempts,[COLD,RETRY])):
        log=logs[i]
        require(entry['argv']==[name,'--exact','--nocapture','--test-threads=1'],'exact selector')
        require(entry['sha256']==exe and entry['binary']==binary,'test image')
        rc=entry['rc']
        require(rc in (101,0)and f'run supplement-{i} {rc} 'in t,'test exit')
        require(entry['output_sha256']==sha(log.encode())and entry['bytes']==len(log.encode()),'trial output')
        require('running 1 test'in log and name in log,'actual run')
        expected='ok. 1 passed; 0 failed' if rc==0 else 'FAILED. 0 passed; 1 failed'
        require(f'test result: {expected}; 0 ignored; 0 measured; 1003 filtered out;'in log,'trial result')
    require('terminal '+str(max(r['rc']for r in attempts))+' '+tree in t,'terminal')
    result['supplement_attempts']=attempts
    result['probe'],events=derive(logs[0])
    return result,events,logs
def verify_files():
    entries={}
    for line in read('SHA256SUMS').decode().splitlines():
        key,name=line.split('  ')
        require(name not in entries and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',name),'member path')
        require((D/name).is_file()and not (D/name).is_symlink()and sha(read(name))==key,'member digest')
        entries[name]=key
    require(set(entries)=={p.name for p in D.iterdir()if p.name not in ('SHA256SUMS','__pycache__')},'exact members')
if __name__=='__main__':
    verify_files()
    from combine import combine
    result,events,logs=combine()
    require(result==json.loads(read('result.json')),'derived summary')
    require(events==[json.loads(r)for r in read('events.jsonl').splitlines()],'events')
    print('verified',BASE,result['supplement_tree'],result['original_sequence']['exit'],[a['rc']for a in result['supplement_attempts']])
