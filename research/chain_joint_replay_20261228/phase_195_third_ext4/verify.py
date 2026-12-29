"""Standalone offline verification for the third fixed #181 build. Executes no worker scripts."""
import ast
import base64
import hashlib
import json
import lzma
from pathlib import Path
import re
import runpy
import zlib

D=Path(__file__).resolve().parent
P=runpy.run_path(str(D/'prior181.py'))
sha,table,need,stats=(P[k] for k in ('sha','table','need','stats'))
TARGET=P['TARGET']
BASE='db73cd192f57f1ed6e9f98d14e9fa1b15deb5087'
LOCK='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
ROSTER='aff7c61c74e6fd05be77b8ce28ecfb69e72ab255584fac8cf262c229f2426145'


def one(regex,text):
    [val]=re.findall(regex,text,re.M)
    return val


def text(name):
    return (D/name).read_text()


def archived():
    manifest=(D/'MANIFEST181').read_bytes()
    need(sha(manifest)=='713ff0bc4e09c655a50cecaee2001ed2e755bef2ed2dc0a5e22a568b6c58f2d8','181 seal')
    earlier={name:h for h,name in (line.split('  ')for line in manifest.decode().splitlines())}
    for before,now in [('verify.py','prior181.py'),('probe.py','probe.py'),('inputs.xz64','inputs.xz64'),('results.json','earlier181.json')]:
        need(earlier[before]==sha((D/now).read_bytes()),'prior member')
    source=json.loads(lzma.decompress(base64.b64decode(text('inputs.xz64').strip(),validate=True)))
    need(sha(P['source'](source).encode())==earlier['experiment.patch'],'recomputed experiment')
    return source


def receipt(label):
    worker=json.loads(text(label+'.receipt.json'))
    need(worker['host']=='ai395' and worker['job_id']==text(label+'.job').strip(),'job')
    need(worker['state']=='succeeded' and worker['exit']==0,'wrapper status')
    return worker


def obtained():
    job=receipt('obtain')
    lines=job['output']
    code=text('obtain.py')
    need('https://github.com/TrillionniumFoundation/Trillionnium-Chain.git' in code and
         all(k in code for k in ['credential.helper=',"GIT_CONFIG_GLOBAL='/dev/null'","GIT_TERMINAL_PROMPT='0'",
          "GIT_ALLOW_PROTOCOL='https'","'--filter=blob:none'","'!/evidence/'"]),'public sparse worktree')
    need('parent '+BASE+' '+P['PARENT'] in lines and 'checked '+BASE+' '+P['PARENT']+' '+LOCK+' 41916 sparse' in lines,'source pin')
    need('step fetch 0 'in lines and 'step checkout 0 'in lines and 'step status 0 'in lines,'checkout')
    return one(r'^storage (\w+ \d+:\d+) \d+$',lines)


def controller(src):
    state=receipt('build')
    report=state['output']
    source=text('build.py')
    need(all(s in report for s in ['tool rustc 1.95.0 ','tool cargo 1.95.0 ','tool rustfmt ','tool clippy ','lock '+LOCK]),'tools')
    need(all(x in source for x in ["CARGO_NET_OFFLINE='true'","GIT_ALLOW_PROTOCOL='file'","CARGO_BUILD_JOBS='1'",
         "CARGO_PROFILE_DEV_DEBUG='0'","CARGO_PROFILE_TEST_DEBUG='0'","CARGO_INCREMENTAL='0'",
         "TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp)",BASE,TARGET]),'launcher')
    patch=ast.literal_eval(one(r'^patch=(.+)\.encode\(\)',source))
    need(patch==src['journal_patch']+src['tests_patch'],'exact patch')
    mounts=re.findall(r'^tmp-filesystem (\w+ \d+:\d+) (\d+)$',report,re.M)
    need(len(mounts)==28 and set(x[0]for x in mounts)=={obtained()}=={'ext4 259:2'},'28 storage observations')
    roots=re.findall(r'^tree (\w+) 5694 36222$',report,re.M)
    tree,blob,digest=one(r'^tree-candidate (\w+) (\w+) (\w+)$',report)
    program,h,roster,length=one(r'^ready first (\S+) (\w+) (\w+) (\d+)$',report)
    need(roster==ROSTER and length=='1002','roster')
    terminal,final=one(r'^terminal (\d+) (\w+)\s*$',report)
    gates={}
    for gate in ['first-dev','first-rustfmt','first-format','staged-first','build-first','first-lint']:
        rc,n,g=one('^'+gate+r' (\d+) (\d+) (\w+) ',report)
        gates[gate]=[int(rc),int(n),g]
    calls=[dict(label=label,rc=int(rc),sha256=sh)for label,rc,sh in re.findall(r'^run ((?:wal|delete)-test-\d+) (\d+) (\w+) ',report,re.M)]
    info=dict(outer_exit=state['exit'],state=state['state'],terminal=int(terminal),final=final,roots=roots,tree=tree,
         blob=blob,digest=digest,executable=program,binary=h,roster=roster,size=int(length),calls=calls,
         controls=[l.strip()for l in source.splitlines()],stages=gates,codes=json.loads(one('^codes (.+)$',report)),
         selected=int(one(r'^selected (\d+)$',report)),patch_sha256=sha(patch.encode()))
    P['control'](src,info)
    return info


def unpack():
    report=receipt('collect')['output']
    line,raw=report.strip().splitlines()
    payload=zlib.decompress(base64.b64decode(raw,validate=True))
    need(line==f'seal {len(raw)} {sha(raw.encode())} {len(payload)} {sha(payload)}','collected archive')
    data=json.loads(payload)
    need(sha(data['attempts'].encode())==data['sha'],'journal')
    rows=list(map(json.loads,data['attempts'].splitlines()))
    need(len(rows)==len(data['logs'])==len(set(x['file']for x in rows))==26,'complete calls')
    return rows,data['logs']


def snapshot_fields(text):
    state=P['snapshot_detail'](text)
    for side,content in re.findall(r'^\s*(left|right): (\[\[Integer\(1\).*)$',text,re.M):
        data=[bytes(json.loads(x))for x in re.findall(r'Blob\((\[[0-9, ]+\])\)',content)]
        manifest,owner,sequence,wire,digest=data[3:8]
        need(wire[:4]==b'CDP1' and wire[164:196]==manifest and wire[196:228]==owner
             and wire[247:255]==sequence and hashlib.sha256(wire).digest()==digest,'wire snapshot')
        state[side+'_row_matches_wire']=True
    return state


def observed(host,info,rows,logs):
    # The previous receipt limited the observed snapshot assertion to one host
    # and lookup. This run also records publication snapshots if present.
    ORDER,NAMES=(P[k]for k in ('ORDER','NAMES'))
    cases=[]
    for k,((i,arm),r,meta) in enumerate(zip(ORDER,rows,info['calls'],strict=True)):
        label=f'{arm}-test-{i}'
        flags=['--exact','--nocapture','--test-threads=1']+(['--ignored']if i==11 else [])
        need(r['label']==meta['label']==label and r['file']==label+'.log' and r['argv']==[NAMES[i],*flags],'schedule')
        need(r['binary']==info['executable'] and r['sha256']==info['binary'],'executable')
        s=logs[r['file']]
        need(len(s.encode())==r['bytes'] and sha(s.encode())==r['output_sha256']==meta['sha256'],'log')
        need(info['codes'][k]==r['rc']==meta['rc'] and r['rc'] in [0,101],'outcome')
        need('test '+NAMES[i]+' ...' in s,'selector')
        h=re.findall(r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; .*?finished in ([0-9.]+)s',s)
        need(h and h[-1][:4]==(('ok','1','0','0')if not r['rc']else ('FAILED','0','1','0')),'outer harness')
        need(i==11 or len(h)==1,'no unexpected children')
        if i==11 and not r['rc']:
            kids=re.findall(r'consumer pid=(\d+) sequence=(\d+) case=(\w+) retained=1',s)
            need(len(h)==3 and len({x[0]for x in kids})==2 and sorted((s,k)for _,s,k in kids)==
                 [(s,k)for s in ('1','2')for k in ('byte','connection')],'actual restart')
        failure=None
        if r['rc']:
            sites=re.findall(r'/discovery/([a-z_]+.rs:\d+:\d+):',s)
            failure=sites[-1] if sites else 'unlocated'
        row=dict(host=host,order=k,mode=arm,index=i,selector=NAMES[i],label=label,exit=r['rc'],
                 harness_seconds=h[-1][-1],invocation_ns=r['elapsed_ns'],child_runs=len(h)-1,failure_location=failure,
                 log_sha256=r['output_sha256'])
        if i in (2,5,9):
            budget=50000000 if i==9 else 100000000
            phrase='reader must still block COMMIT: Ok(' if i==9 else 'contended operation succeeded after its deadline: ()'
            row.update(reader_test_budget_ns=budget,invocation_shorter_than_budget=r['elapsed_ns']<budget,
                       returned_ok_under_reader_assertion=phrase in s)
            if 'left: [[Integer(1)' in s:
                need(i in (2,5) and host=='ai395' and arm=='wal' and failure=='directory.rs:712:5','snapshot case')
                row.update(**snapshot_fields(s))
            if phrase in s:
                need(r['rc']==101 and failure==('directory.rs:801:22'if i==9 else 'directory.rs:712:5'),'actual reader failure')
        cases.append(row)
    return cases


def captures(log):
    blocks=[]
    for part in re.split(r'(?=^cell_rendezvous_timing schema=)',log,flags=re.M)[1:]:
        panicking=bool(re.search(r'^cell_rendezvous_timing_buffer role=caller .* panicking=true$',part,re.M))
        blocks.extend(P['V']['captures'](part,panicking))
    return blocks


def queries(cases,logs):
    """Preserve child-local elapsed time without assuming a common origin with the parent."""
    rows=[]
    probe=P['V']
    for case in cases:
        if case['index']<10:
            continue
        log=logs[case['label']+'.log']
        ext=re.findall(r'cell_discovery phase=exchange ordinal=(\d+) kind=1 last_stage=(\w+) elapsed_ns=(\d+) received_bytes=(\d+) failure=(.+)$',log,re.M)
        slots=[]
        for group,events in enumerate(captures(log)):
            srv=events['server']
            for observed in srv:
                if observed['kind']!=1 or observed['stage']!='server_directory_records' or observed['outcome']!='begin':
                    continue
                ordinal=observed['ordinal']
                local=[e for e in srv if e['ordinal']==ordinal]
                slots.append((group,ordinal,local))
        need(len(ext)==len(slots),'query alignment')
        for (client,stage,elapsed,received,err),(group,ordinal,srv) in zip(ext,slots):
            clock=probe['single'](srv,'request_deadline','fixed')
            end=next(x for x in srv if x['stage']=='server_directory_records' and x['outcome']!='begin')
            frame=probe['single'](srv,'server_frame_ready','observed')
            writer=next(x for x in srv if x['stage']=='server_final_write' and x['outcome']!='begin')
            tx=None
            if any(e['stage']=='directory_write_commit' for e in srv):
                tx=probe['interval'](srv,'directory_write_commit')
            rows.append(dict(label=case['label'],group=group,kind=1,client_ordinal=int(client),server_ordinal=ordinal,
                child_caller=case['index']==11,exchange_ns=int(elapsed),received=int(received),stage=stage,error=err,
                directory_result=end['outcome'],server_commit_ns=tx[1]-tx[0] if tx else None,
                commit_minus_server_limit_ns=tx[1]-clock['deadline_ns'] if tx else None,
                server_readback=any('readback' in x['stage'] for x in srv),
                server_frame_bytes=frame['value'],server_final_write=writer['outcome'],server_io_kind=writer['io_kind']))
    return rows


def trace_stages(rows,logs):
    """Measure disjoint intervals up to and including COMMIT on one server connection."""
    parts=[]
    probe=P['V']
    for row in rows:
        log=logs[row['label']+'.log']
        blocks=captures(log)
        srv=[e for e in blocks[row['capture']]['server'] if e['ordinal']==row['server_ordinal']]
        keys=['server_announce_signature','directory_owner_lock','directory_begin_immediate',
              'directory_clock_cas','directory_write_commit']
        spans=[probe['interval'](srv,k) for k in keys]
        sign,lock,immediate,cas,commit=spans
        entry=row['directory_start_at']
        need(sign[1]<=entry<=lock[0]<=lock[1]<=immediate[0]<=immediate[1]<=cas[0]<=cas[1]<=commit[0],
             'server interval nesting')
        need(commit==(row['commit_start_at'],row['commit_end_at']),'same commit')
        steps=dict(entry_to_lock_ns=lock[0]-entry,lock_ns=lock[1]-lock[0],lock_to_begin_ns=immediate[0]-lock[1],
             begin_immediate_ns=immediate[1]-immediate[0],begin_to_cas_ns=cas[0]-immediate[1],clock_cas_ns=cas[1]-cas[0],
             cas_to_commit_ns=commit[0]-cas[1])
        need(sum(steps.values())==row['before_commit_ns'],'partition before commit')
        late=max(0,commit[1]-min(row['caller_deadline_at'],row['server_deadline_at']))
        parts.append(dict(label=row['label'],announcement=row['announcement'],signature_ns=sign[1]-sign[0],
            **steps,before_commit_ns=row['before_commit_ns'],commit_ns=row['commit_ns'],
            commit_share_directory_ppm=1000000*row['commit_ns']//row['directory_ns'],
            caller_room_at_commit_ns=row['caller_deadline_at']-commit[0],
            server_room_at_commit_ns=row['server_deadline_at']-commit[0],excess_ns=late,
            readback_ns=row['readback_ns'],final_write_result=row['final_write_result']))
    return parts


def recompute():
    src=archived()
    rec=controller(src)
    rows,logs=unpack()
    cases=observed('ai395',rec,rows,logs)
    wire=P['network']('ai395',cases,logs)
    dims=[]
    for mode in P['ARMS']:
        dims.extend(P['sizes']('ai395',mode,logs[mode+'-test-0.log']))
    pairs=P['contrast'](wire)
    other=json.loads(text('earlier181.json'))
    need(other['scratch_tree']==TARGET and all(rec['binary']!=x['physical_sha256']for x in other['hosts'].values()),
         'physical artifacts')
    details=dict(source=BASE,tree=TARGET,blob=rec['blob'],binary=rec['binary'],roster=rec['roster'],lock=LOCK,
                 stages=rec['stages'],lab_device=obtained(),mount_observations=28,terminal=rec['terminal'],outer_exit=rec['outer_exit'],
                 snapshots=[x for x in cases if 'observed_revision'in x],
                 successful=sum(c['exit']==0 for c in cases),modes={},shared_successes=len(pairs),
                 production_activation=False,independent_operator=None,same_host_volume_comparison=False)
    for mode in P['ARMS']:
        items=[x for x in cases if x['mode']==mode]
        hits=[x for x in wire if x['mode']==mode and x['last_stage']=='complete']
        details['modes'][mode]=dict(calls=len(items),passed=sum(x['exit']==0 for x in items),failures=[x['index']for x in items if x['exit']],
           complete_announcements=len(hits),statistics={k:stats([x[k]for x in hits])for k in
             ('exchange_ns','header_ns','commit_ns','readback_ns')} if hits else None)
    if pairs:
        details['paired']={k:dict(**stats([p[k]for p in pairs]),shorter=sum(p[k]<0 for p in pairs))
                       for k in ('exchange_ns','header_ns','commit_ns','readback_ns')}
    return {'tests.csv':table(cases),'announcements.csv':table(wire),'sizes.csv':table(dims),'paired.csv':table(pairs),
            'stages.csv':table(trace_stages(wire,logs)),'queries.csv':table(queries(cases,logs)),
            'result.json':json.dumps(details,sort_keys=True,indent=2)+'\n'}


def verify_files():
    expected={'README.md','MANIFEST181','prior181.py','probe.py','inputs.xz64','earlier181.json','verify.py','tests.py',
              'tests.csv','announcements.csv','sizes.csv','paired.csv','stages.csv','queries.csv','result.json'}
    expected.update(label+ext for label in ('obtain','build','collect') for ext in ('.py','.job','.receipt.json'))
    seen=set()
    for line in text('SHA256SUMS').splitlines():
        h,name=line.split('  ')
        need(name in expected and name not in seen and not (D/name).is_symlink() and sha((D/name).read_bytes())==h,'manifest')
        seen.add(name)
    need(seen==expected,'receipt set')


if __name__=='__main__':
    verify_files()
    output=recompute()
    need(all(text(name)==v for name,v in output.items()),'recomputation')
    result=json.loads(output['result.json'])
    print('PASS records',TARGET,result['successful'],'of 26, test exit',result['terminal'])
