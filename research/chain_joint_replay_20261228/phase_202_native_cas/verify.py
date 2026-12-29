"""Offline, standard-library verification. Does not run any worker program."""
import ast
import base64
from pathlib import Path
import hashlib
import json
import re
import zlib
import witness
import contract

D=Path(__file__).resolve().parent
require=witness.require
sha=lambda b:hashlib.sha256(b).hexdigest()
OLD='bfe65a15dbffd956c818c689b3d6ba99cdd0276f'
NEW='b83ec8ca57a014eaebce216e3daa77e5127c1b09'
REF='db73cd192f57f1ed6e9f98d14e9fa1b15deb5087'
LOCK='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
def item(label):
    obj=json.loads((D/(label+'.receipt.json')).read_text())
    require(obj['job_id']==(D/(label+'.job')).read_text().strip() and obj['host']=='ai395','host binding')
    require((obj['state'],obj['exit'])==('succeeded',0),'worker exit')
    return obj['output']
def data():
    seal,archive=item('collect').strip().splitlines()
    _,size_a,hash_a,size_d,hash_d=seal.split()
    require(len(archive)==int(size_a)and sha(archive.encode())==hash_a,'archive')
    plain=zlib.decompress(base64.b64decode(archive,validate=True))
    require(len(plain)==int(size_d)and sha(plain)==hash_d,'decoded')
    return json.loads(plain)
def rawpatch():
    b=item('build')
    [d]=re.findall(r'^PATCH_Z (\S+)$',b,re.M)
    [key]=re.findall(r'^PATCH_SHA256 (\S+)$',b,re.M)
    patch=zlib.decompress(base64.b64decode(d,validate=True))
    require(sha(patch)==key,'build patch digest')
    return patch
def checkpatch(doc,patch):
    chunks=patch.decode().split('diff --git ')
    require(chunks.pop(0)=='','git diff format')
    seen=[]
    for fragment in chunks:
        lines=fragment.splitlines(keepends=True)
        left,right=lines.pop(0).strip().split()
        name=left[2:]
        require(left=='a/'+name and right=='b/'+name and name in doc['names'],'patch target')
        seen.append(name)
        fresh=name not in doc['prev']['leaves']
        prior=doc['prev']['leaves'].get(name,'').splitlines(keepends=True)
        if fresh: require(lines.pop(0)=='new file mode 100644\n','added file')
        require(lines.pop(0).startswith('index '),'index')
        require(lines.pop(0)=='--- '+('/dev/null' if fresh else left)+'\n'and lines.pop(0)=='+++ '+right+'\n','header')
        out=[]
        pos=0
        while lines:
            hdr=lines.pop(0)
            m=re.fullmatch(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@.*\n',hdr)
            require(m,'hunk')
            a,n,b,k=(int(x or 1) for x in m.groups())
            start=a-1 if n else a
            require(pos<=start<=len(prior),'position')
            out.extend(prior[pos:start])
            pos=start
            require(len(out)==b-1,'output start')
            while lines and not lines[0].startswith('@@ '):
                row=lines.pop(0)
                require(row[:1]in (' ','+','-'),'line prefix')
                if row[:1]!='+':
                    require(pos<len(prior)and prior[pos]==row[1:],'unchanged context')
                    pos+=1
                if row[:1]!='-':
                    out.append(row[1:])
            require(pos==start+n and len(out)==b-1+k,'line counts')
        out.extend(prior[pos:])
        require(''.join(out)==doc['current']['leaves'][name],'application')
    require(seen==doc['names'],'diff order')
def attempts(doc):
    build=item('build')
    prep=item('prepare')
    for t in [prep,build]:
        require('tree '+OLD+' 5694 36222'in t and LOCK in t,'base metadata')
        require('tool rustc 1.95.0 'in t and 'tool cargo 1.95.0 'in t,'toolchain')
        require('tmp-filesystem ext4 259:2 'in t,'disk')
    require('tree '+NEW+' 5695 36222' in build and 'candidate '+NEW in build,'staged tree')
    calls=[json.loads(row) for row in doc['calls'].splitlines()]
    expected=['client-dev','client-rustfmt','client-format','staged-client','build-client','client-lint']
    require([r['log']for r in calls]==[v+'.log' for v in expected],'steps')
    for i,r in enumerate(calls):
        line=' '.join(map(str,[expected[i],r['rc'],r['size'],r['sha256']]))
        require(r['rc']==0 and line in (build if i else prep),'command log')
    require(calls[0]['cmd'][-1]=='--dev' and calls[3]['cmd'][-1]=='--staged','preflight')
    require(calls[2]['cmd'][-1]=='--check','fmt')
    for r in calls[4:]:
        require('--offline'in r['cmd']and '--locked'in r['cmd'],'locked build')
    require(calls[4]['cmd'][-2:]==['--lib','--no-run'] and calls[5]['cmd'][-5:]==['--lib','--tests','--','-D','warnings'],'lint')
    [exe]=list(doc['rosters'])
    roster=doc['rosters'][exe]
    require(len(roster.splitlines())==1003 and f'{exe} {sha(roster.encode())} 1003' in build,'roster digest')
    [raw_names]=re.findall(r'^selected 14 (\[.*\])$',build,re.M)
    names=ast.literal_eval(raw_names)
    require(len(set(names))==len(names)==14,'selected')
    require(names[:11]==sorted(row[:-6]for row in roster.splitlines() if row.startswith('cell::discovery::directory::')and row.endswith(': test')),'directory')
    require(names[11:]==['cell::discovery::tests::'+tail for tail in (
      'discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets',
      'provider_identity_survives_budget_refusal_and_consumer_process_restart',
      'first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts')],'TCP selection')
    require(sha(doc['attempts'].encode())==doc['sha'],'attempts')
    rows=[json.loads(raw)for raw in doc['attempts'].splitlines()]
    require(len(rows)==len(doc['logs'])==14,'attempt count')
    compact=[]
    codes=[]
    for i,(name,r)in enumerate(zip(names,rows)):
        expected=[name,'--exact','--nocapture','--test-threads=1']+(['--ignored']if i==12 else [])
        require(roster.splitlines().count(name+': test')==1 and expected==r['argv'],'selector')
        require(r['sha256']==exe and 'ready client '+r['binary']+' '+exe in build,'binary')
        label=f'client-test-{i}'
        require(label==r['label']and label+'.log'==r['file'],'execution label')
        log=doc['logs'][r['file']]
        require(len(log.encode())==r['bytes']and sha(log.encode())==r['output_sha256'],'log identity')
        code=r['rc']
        require(code in [0,101] and f'run {label} {code} '+r['output_sha256']in build,'exit')
        require('running 1 test' in log and name in log,'test ran')
        outcome='ok. 1 passed; 0 failed' if code==0 else 'FAILED. 0 passed; 1 failed'
        require('test result: '+outcome+'; 0 ignored; 0 measured; 1002 filtered out;' in log,'test result')
        codes.append(code)
        compact.append(dict(index=i,selector=name,exit=code,elapsed_ns=r['elapsed_ns'],output_sha256=r['output_sha256']))
    require([i for i,v in enumerate(codes)if v]==[5,8,10,11,12,13],'failure grouping')
    failed={i:doc['logs'][f'client-test-{i}.log']for i,code in enumerate(codes)if code}
    for i,point in [(5,'769:5'),(8,'897:14'),(10,'848:14')]:
        require('directory.rs:'+point+':' in failed[i]and 'Invalid("discovery absolute deadline")'in failed[i],'directory location')
    for i,ns in [(11,204822868),(13,200762970)]:
        require(failed[i].count('phase=exchange')==1 and f'phase=exchange ordinal=1 kind=2 last_stage=reply_header elapsed_ns={ns} received_bytes=0' in failed[i]and 'WouldBlock'in failed[i],'first publication')
    require('tests.rs:280:68:'in failed[12]and 'CacheWriterBusy'in failed[12]and 'phase=exchange'not in failed[12],'fixture refusal')
    for name,ids in [('interim',[5]),('checkpoint',list(failed))]:
        partial=item(name)
        for i in ids:
            require(f'client-test-{i}.log '+failed[i][:1300]in partial,'interim binding')
    require('codes '+str(codes)in build and f'terminal {max(codes)} {NEW}' in build,'aggregate')
    return dict(source=REF,base_tree=OLD,candidate_tree=NEW,lock_sha256=LOCK,binary_sha256=exe,
                roster_sha256=sha(roster.encode()),roster_size=1003,passes=codes.count(0),failures=codes.count(101),
                new_passes=codes[:2].count(0),original_directory_passes=codes[2:11].count(0),original_tcp_passes=codes[11:].count(0),
                attempts=compact)
def evaluate(doc,patch):
    require(doc['parent']==OLD and doc['tree']==NEW,'pinned ancestry')
    witness.verify(doc)
    prefix='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
    originals={prefix+n:(D/n).read_bytes()for n in ('tests.rs','directory_deadline_tests.rs','directory_wait.rs')}
    witness.retained(doc,originals)
    contract.check(doc)
    checkpatch(doc,patch)
    outcome=attempts(doc)
    from validate_retry import backtrace
    outcome['directory_rechecks']=backtrace(doc)['attempts']
    return outcome
def check_files():
    names=set()
    for entry in (D/'SHA256SUMS').read_text().splitlines():
        h,name=entry.split('  ')
        require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',name) and name not in names,'path')
        p=D/name
        require(p.is_file() and not p.is_symlink() and sha(p.read_bytes())==h,'member digest')
        names.add(name)
    require(names=={p.name for p in D.iterdir() if p.name not in ('SHA256SUMS','__pycache__')},'file set')
if __name__=='__main__':
    check_files()
    patch=rawpatch()
    require(patch==(D/'candidate.patch').read_bytes(),'published diff')
    result=evaluate(data(),patch)
    require(result==json.loads((D/'result.json').read_text()),'summary')
    print('verified',result['candidate_tree'],'passed',result['passes'],'failed',result['failures'])
