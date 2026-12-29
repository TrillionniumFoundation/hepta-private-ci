"""Recompute #137 receipt intervals and #181 fixed-tree deadline arithmetic offline."""
import argparse
import ast
import base64
import csv
from decimal import Decimal
import io
import json
import lzma
from pathlib import Path
import re
import runpy
import statistics
import zlib

D=Path(__file__).resolve().parent
C=runpy.run_path(str(D/'capture.py'))
need,sha=(C[k]for k in ('need','sha'))
TREE='1ce7a71f52cb8c0de194a5fa8e92a5875d2df254'
ROSTER='aff7c61c74e6fd05be77b8ce28ecfb69e72ab255584fac8cf262c229f2426145'
LOCK='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
MODES=('delete','truncate','persist','wal')


def load():
    blob=(D/'records.xz64').read_bytes()
    need(sha(blob)=='02ef7b476a5fd0feaeab9fa8c233275a1a7ef0a1d28c7e179f3c7d88f7f329b4','frozen projection')
    return json.loads(lzma.decompress(base64.b64decode(blob.strip(),validate=True)))


def bind(bundle):
    for prior,files in C['COPIES'].items():
        parts=bundle[prior]
        digests=C['parse_manifest'](prior,parts['SHA256SUMS'])
        for f in files:
            need(sha(parts[f].encode())==digests[f],f)
    a=bundle['disc137']
    b=bundle['journalproof181']
    old=json.loads(a['publication.json'])
    need(old['dest']==old['after']=='1b2bedcd13554c7abe07aa0a37b3c27a923fe3a7','137 baseline')
    need(all(text in a['probe.c']for text in [
        'PRAGMA synchronous=FULL','PRAGMA journal_mode=%s','BEGIN IMMEDIATE','verify_state(reader,2);',
        'if (held && rc==SQLITE_BUSY)','sql(db,"ROLLBACK")','publication(3,1)','expiry=start+200000000',
        'file_size(DB "-journal"),file_size(DB "-wal"),file_size(DB "-shm")']),'C harness')
    rec=json.loads(b['receipts.json'])
    need(rec['rog']['binary']!=rec['desktop']['binary'],'distinct builds')
    for host,receipt in rec.items():
        script=bundle['launch'][host]
        need(receipt['launcher_sha256']==sha(script.encode()),'launcher')
        need(receipt['tree']==receipt['final']==TREE and receipt['roster']==ROSTER and receipt['size']==1002,'tree')
        need(len(receipt['calls'])==26 and receipt['terminal']==101 and receipt['outer_exit']==0,'actual failures')
        need(all(x in script for x in ["w=r/'step181-journal'","tmp=w/'tmp';tmp.mkdir(mode=0o700)",
              'TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp)',"CARGO_BUILD_JOBS='1'",LOCK]),'temp placement')
        need('findmnt' not in script and 'st_dev' not in script,'no 181 mount witness')
        witness=bundle['mount124'][host]
        need("step124-discovery" in witness['source_lines'][0] and 'FSTYPE,MAJ:MIN' in witness['source_lines'][1]
             and witness['result']==('ext4 259:2' if host=='rog'else 'ext4 8:2'),'neighbor only')
    return rec


def csv_text(rows):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


def events(text):
    calls=[]
    for line in text.splitlines():
        x=re.fullmatch(r'(\d+\.\d+) f(?:data)?sync\(\d+<\$DB([^>]*)>\)\s+= 0 <(\d+\.\d+)>',line)
        need(x,'sync trace')
        tag={'':'dir','/rendezvous':'db','/rendezvous-journal':'journal','/rendezvous-wal':'wal'}[x[2]]
        calls.append((int(Decimal(x[1])*10**9),tag,int(Decimal(x[3])*10**9)))
    return calls


def trial(tag,writer,reader):
    for record in (writer,reader):
        need(record['rc']==0 and sha(record['trace'].encode())==record['view_sha'] and
             sha(record['log'].encode())==record['sha'],'native receipt')
    mode,knob,action,cycle=writer['opts']
    need(mode in MODES and knob=='default' and action=='write' and cycle in ('fresh','reopen'),'137 selection')
    count=3 if mode=='wal'else 2
    need(reader['pid']!=writer['pid'] and reader['opts']==[mode,knob,'verify',str(count)],'independent reader')
    need(('persisted '+str(count)) in reader['log'] and not reader['trace'],'persisted state')
    [ro]=re.findall(r'^raw-mode (\w+)$',reader['log'],re.M)
    need(ro==('wal' if mode=='wal'else 'delete'),'mode on separate connection')
    out=writer['log']
    need(re.findall(r'^config (.*)$',out,re.M)==['36864 0 0 0 0 2 100']*(1+(cycle=='reopen')),'FULL')
    need('final '+str(count) in out,'final sequence')
    times=[(s,int(w),int(m))for s,w,m in re.findall(r'^stage (\S+) (\d+) (\d+)$',out,re.M)]
    need(all(a[1]<b[1] and a[2]<b[2] for a,b in zip(times,times[1:])),'marker order')
    boundaries=[(a,b)for a,b in zip(times,times[1:]) if a[0]=='commit']
    need(len(boundaries)==3 and all(t[0]=='returned'for _,t in boundaries),'commit markers')
    trace=events(writer['trace'])
    measures=[int(ns)for _,ns in re.findall(r'^(?:verified|blocked) (\d+) (\d+)$',out,re.M)]
    need(len(measures)==3 and ('blocked 3 ' in out)==(mode!='wal'),'three operations')
    need(all(0<n<200000000 for n in measures[:count]),'local success timing')
    files=[list(map(int,s.split()))for s in re.findall(r'^files (.+)$',out,re.M)]
    need(len(files)==4 and all(len(f)==4 for f in files),'snapshots')
    snapshots=[]
    for phase,values in zip(['opened','first','second','closed'],files):
        main,j,w,h=values
        snapshots.append(dict(run=tag,cycle=cycle,mode=mode,phase=phase,db=main,journal=j,wal=w,shm=h,
                              total_observed_bytes=sum(x for x in values if x>0)))
    close=next(w for stage,w,_ in times if stage=='close')
    post=[(f,n)for w,f,n in trace if boundaries[-1][1][1]<=w<close]
    if mode!='wal':
        need([f for f,_ in post]==([] if mode=='delete' else ['journal','dir']),'after busy and before close')
    ops=[]
    for i,((a,b),ns) in enumerate(zip(boundaries,measures)):
        nested=[(f,n)for w,f,n in trace if a[1]<=w<b[1]]
        names=[f for f,n in nested]
        if mode=='wal':
            route=['wal','dir','wal']if cycle=='reopen' and i==0 else ['wal']
        elif i==2:
            route=[]
        else:
            route=['journal','dir','journal','db']+([]if mode=='delete'else ['journal'])
        need(names==route and sum(n for _,n in nested)<=b[2]-a[2]+1000,'commit sync sequence')
        ops.append(dict(run=tag,cycle=cycle,mode=mode,sequence=i+1,held_reader=i==2,committed=i<count,
             completion='verified'if i<count else 'refused',operation_ns=ns,commit_ns=b[2]-a[2],sync_count=len(nested),
             sync_order='/'.join(names),sync_sum_ns=sum(n for _,n in nested),
             sync_ns='/'.join(str(n) for _,n in nested),separate_mode=ro,separate_sequence=count,
             after_third_return_before_close_sync='/'.join(f for f,_ in post) if i==2 else None,
             after_third_return_before_close_ns='/'.join(str(n)for _,n in post) if i==2 else None))
    return ops,snapshots


def storage(a):
    ops=[]
    snapshots=[]
    for tag in ('matA','replay'):
        job=json.loads(a['rog-d137'+tag+'-succeeded.json'])
        need(job['exit']==0 and job['state']=='succeeded','native run')
        [fields]=[s.split()for s in job['output'].splitlines()if s.startswith('bundle ')]
        _,length,h,packed=fields
        raw=zlib.decompress(base64.b64decode(packed,validate=True))
        need(len(raw)==int(length) and sha(raw)==h,'original 137 archive')
        data=json.loads(raw)
        need(data['source']=={f:sha(a[f].encode())for f in ['probe.c','schema.h']},'C and SQL')
        need(data['sqlite']=='92c5aac252614fe88e6c177c3067ce3bb981bd8cf93b8f9d15668ecb5a524d0e','sqlite library')
        rows=data['rows']
        need(len(rows)==24 and len(set(r['pid']for r in rows))==24,'137 processes')
        for w,r in zip(rows[::2],rows[1::2]):
            if w['opts'][1]!='default':
                continue
            u,v=trial(tag,w,r)
            ops.extend(u)
            snapshots.extend(v)
    lookup={(x['run'],x['cycle'],x['mode'],x['sequence']):x for x in ops}
    need(len(lookup)==len(ops)==48 and len(snapshots)==64,'137 cardinality')
    for (tag,cycle,mode,seq),x in lookup.items():
        ref=lookup[(tag,cycle,'delete',seq)]
        x['minus_delete_ns']=x['operation_ns']-ref['operation_ns'] if x['committed']==ref['committed'] else None
    groups={}
    for m in MODES:
        groups[m]=[]
        for i in (1,2,3):
            part=[x for x in ops if x['mode']==m and x['sequence']==i]
            elapsed=[x['operation_ns'] for x in part]
            diff=[x['minus_delete_ns'] for x in part if x['minus_delete_ns'] is not None]
            groups[m].append(dict(sequence=i,observations=len(part),minimum_ns=min(elapsed),median_ns=statistics.median(elapsed),
               maximum_ns=max(elapsed),pairs=len(diff),shorter=sum(ns<0 for ns in diff),
               committed=sum(x['committed']for x in part)))
    return ops,snapshots,groups


def margins(b):
    records=[]
    for name in ('announcements','queries'):
        for row in csv.DictReader(io.StringIO(b[name+'.csv'])):
            query=name=='queries'
            fields=(['server_commit_begin_at','server_commit_end_at','server_commit_ns','server_request_deadline_at']
                    if query else ['commit_start_at','commit_end_at','commit_ns','server_deadline_at'])
            begin,end,length,server=[int(row[k])for k in fields]
            caller=int(row['caller_deadline_at']) if row['caller_deadline_at'] else None
            need(end-begin==length and end-server==int(row['commit_minus_server_limit_ns']),'commit/server')
            if caller is not None:
                need(end-caller==int(row['commit_minus_caller_limit_ns']),'commit/caller')
            need(bool(caller) or (query and row['caller_process']=='child'),'independent clock')
            absolute=min(server,caller) if caller else server
            need(begin<absolute,'commit began in budget')
            records.append(dict(host=row['host'],mode=row['mode'],index=int(row['index']),kind=1 if query else 2,
                 position=1 if query else int(row['announcement']),exchange_ns=int(row['exchange_ns']),
                 response_bytes=int(row['response_bytes']),last_stage=row['last_stage'],commit_ns=length,
                 caller_room_at_commit_ns=caller-begin if caller else None,server_room_at_commit_ns=server-begin,
                 observed_limiting_window='server_only'if caller is None else ('caller' if caller<server else 'server'),
                 commit_slack_ns=absolute-end,excess_ns=max(0,end-absolute),
                 excess_fraction_ppm=(max(0,end-absolute)*1000000)//length))
    need(len(records)==18 and sum(r['kind']==1 for r in records)==2,'181 observations')
    return records


def placements(doc,rec):
    out=[]
    programs={}
    for host,job in sorted(doc['stores192'].items()):
        need(job['script_sha256']=='f15aa5989135fb1a35b417c3a8086fbc738a642fe93e4005888a98b6617d2bcd','192 script')
        need(all(x in job['inspection']for x in ('st.st_dev','findmnt','FSTYPE,MAJ:MIN','os.access(f,os.W_OK)',
                  'step181-journal/tmp','pin(f.read_bytes())')),'placement source')
        lines=job['output'].rstrip().splitlines()
        need(lines[0].startswith('UTC '),'placement time')
        when=lines[0].split()[1]
        paths={}
        for line in lines[1:8]:
            label,value=line.split(' ',1)
            raw=ast.literal_eval(value)
            row=dict(host=host,captured_at=when,location=label,present=raw is not None)
            if raw is not None:
                device,major,minor,space,writable=raw
                fs,number=device.split()
                need(number==f'{major}:{minor}' and type(writable)is bool and space>=0,'stat/findmnt')
                row.update(filesystem=fs,device=number,writable=writable,available_bytes=space)
            paths[label]=row
            out.append(row)
        need(list(paths)==['home','work','var-tmp','tmp','cache','desktop-lab','rog-lab'],'placement set')
        if host=='ai395':
            need(len(lines[8:])==0 and not paths['desktop-lab']['present'] and not paths['rog-lab']['present'],'ai395 scope')
            continue
        lab=paths[host+'-lab']
        need(lab['present'] and lab['filesystem']=='ext4' and lab['writable'],'actual lab')
        journal=lines[8]
        need(journal.startswith('journal ') and 'case-first' in journal and 'tmp' in journal,'181 locations')
        artifacts=[]
        for line in lines[9:]:
            if not line:
                continue
            kind,path,size,digest=line.split()
            need(kind=='program' and digest==rec[host]['binary'] and path.endswith('/'+rec[host]['executable']),'program identity')
            artifacts.append((path,int(size),digest))
        need(len(artifacts)==2 and {Path(p).parent.as_posix()for p,n,h in artifacts}=={'case-first','artifacts/debug/deps'}
             and len({n for p,n,h in artifacts})==1,'two retained copies')
        programs[host]=dict(paths=sorted(p for p,n,h in artifacts),bytes=artifacts[0][1],sha256=artifacts[0][2])
    need(len(out)==21 and set(programs)=={'desktop','rog'},'192 coverage')
    return out,programs


def assess(doc):
    rec=bind(doc)
    ops,sizes,groups=storage(doc['disc137'])
    b=doc['journalproof181']
    limits=margins(b)
    actual=json.loads(b['results.json'])
    mounts,programs=placements(doc,rec)
    need(actual['scratch_tree']==TREE,'181 source')
    configurations={}
    tests=list(csv.DictReader(io.StringIO(b['tests.csv'])))
    for h,v in actual['hosts'].items():
        events=[t for t in tests if t['host']==h]
        need(len(events)==26 and [int(t['exit'])for t in events]==rec[h]['codes'],'181 outcomes')
        local=[row for row in mounts if row['host']==h and row['present']]
        [lab]=[row for row in local if row['location']==h+'-lab']
        alt=[row['location']for row in local if row['writable'] and row['filesystem']=='ext4' and row['device']!=lab['device']]
        configurations[h]=dict(binary_sha256=v['physical_sha256'],retained_192=programs[h],
          outcomes={m:w['failures'] for m,w in v['modes'].items()},
          prior_step124_mount_only=doc['mount124'][h]['result'],step181_contemporaneous_mount=None,
          later_step192_lab_mount=lab['filesystem']+' '+lab['device'],surveyed_alternate_ext4=alt)
    configurations['ai395']=dict(retained_192=None,step181_contemporaneous_mount=None,
        surveyed_ext4=sorted({x['device']for x in mounts if x['host']=='ai395' and x.get('filesystem')=='ext4'}))
    report=dict(storage_137=groups,source_tree_181=TREE,devices_181=configurations,volume_trial_performed=False,
        eligible_direct_replacement=[],production_activation=False)
    return {'storage.csv':csv_text(ops),'footprint.csv':csv_text(sizes),'deadlines.csv':csv_text(limits),'mounts.csv':csv_text(mounts),
            'result.json':json.dumps(report,indent=2,sort_keys=True)+'\n'}


def verify_files():
    expected={'README.md','capture.py','verify.py','tests.py','rehearse.py','records.xz64',
              'storage.csv','footprint.csv','deadlines.csv','mounts.csv','result.json'}
    seen=set()
    for line in (D/'SHA256SUMS').read_text().splitlines():
        h,name=line.split('  ')
        need(name in expected and name not in seen and not (D/name).is_symlink() and sha((D/name).read_bytes())==h,'manifest '+name)
        seen.add(name)
    need(seen==expected,'manifest completeness')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--stage',type=Path)
    args=p.parse_args()
    verify_files()
    doc=load()
    if args.stage:
        need(doc==C['capture'](args.stage.resolve()),'stage projections')
    for name,value in assess(doc).items():
        need((D/name).read_text()==value,'derived '+name)
    print('PASS 137: 48 operations, 64 snapshots; 181: 16 announcements and 2 failed followup queries')
    print('Second-volume trial not run')
