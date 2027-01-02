"""Clock-only binding and source custody; the unbound draft refuses all actions."""
import difflib
import hashlib
import os
from pathlib import Path
import shutil
import stat
import time
import custody as C
import source_guard as Q

REPOSITORY='TrillionniumFoundation/hepta-private-ci'
TARGET='x86_64-unknown-linux-gnu'
PACKAGE='codex-hepta-infer-worker-host'
FEATURE='linux-cell-clock'
PREFIX='research/cell_system_review_20261231/linux_cell_clock_qualification_r0'
WORKFLOW='.github/workflows/hepta-linux-cell-clock-r0.yml'
MARKER='[LINUX-CELL-CLOCK-R0-ONCE]'
LOCKS=('codex-rs/Cargo.lock','MODULE.bazel.lock')

def hex40(value):
    return type(value) is str and len(value)==40 and all(c in '0123456789abcdef' for c in value)

def load_capsule(root,msha):
    root=Path(root).resolve(strict=True);raw=C.read(root/'CAPSULE_MANIFEST.json',2*C.MiB)
    C.need(type(msha) is str and C.pin(raw)['sha256']==msha,'exact declared control capsule')
    manifest=C.strict(raw);rows=manifest['files']
    C.need(type(rows) is dict and 20<=len(rows)<=80,'finite explicit control/input closure')
    C.check_namespace(root,set(rows)|{'CAPSULE_MANIFEST.json'})
    for n,p in rows.items():C.relative(n);C.need(C.pin(C.read(root/n,32*C.MiB))==p,'frozen input '+n)
    binding=C.strict(C.read(root/'BINDING.json',2*C.MiB));protocol=C.strict(C.read(root/'PROTOCOL.json',2*C.MiB))
    C.need(binding['execution_enabled'] is True,'UNBOUND clock draft cannot install/build/test')
    C.need(C.encode(protocol['binding'])==C.encode(binding),'exact typed protocol binding')
    C.need(binding['production_revision']==Q.SOURCE_REVISION and hex40(binding['production_tree']),'fixed complete source')
    C.need(hex40(binding['trigger_parent']) and binding['workflow_path']==WORKFLOW and binding['sole_marker']==MARKER and
           type(binding['operation_key']) is str and binding['operation_key'].startswith('hepta-linux-clock-r0-'),'unique publication binding')
    paths=binding['trigger_changed_paths']
    C.need(type(paths) is list and len(paths)==len(set(paths))<=2000,'complete unique publication paths')
    for n in paths:C.relative(n)
    C.need({PREFIX+'/'+n for n in rows}|{PREFIX+'/CAPSULE_MANIFEST.json',WORKFLOW}<=set(paths),'all capsule paths in commit')
    C.need(protocol['expected_tests']['expected_count']==7 and protocol['expected_tests']['retries']==0 and
           protocol['expected_tests']['test_threads']==1,'fixed seven-test contract')
    return root,manifest,binding,protocol

def actions(binding):
    a={k:os.environ[k] for k in ('GITHUB_REPOSITORY','GITHUB_SHA','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','GITHUB_EVENT_NAME','GITHUB_REF')}
    C.need(a['GITHUB_REPOSITORY']==REPOSITORY and a['GITHUB_EVENT_NAME']=='push' and
           a['GITHUB_REF']=='refs/heads/main' and a['GITHUB_RUN_ATTEMPT']=='1' and
           a['GITHUB_RUN_ID'].isdecimal() and hex40(a['GITHUB_SHA']),'original push attempt1')
    return {'repository':a['GITHUB_REPOSITORY'],'sha':a['GITHUB_SHA'],'run_id':a['GITHUB_RUN_ID'],
            'run_attempt':1,'event':'push','ref':'refs/heads/main','operation_key':binding['operation_key']}

def work_for(a,binding):
    p=Path(os.environ['RUNNER_TEMP']).resolve(strict=True);C.need(stat.S_ISDIR(p.lstat().st_mode),'ordinary runner root')
    return p/('hepta-linux-clock-r0-'+a['run_id']+'-1')

def free_guard(p,start=False):
    C.need(shutil.disk_usage(p).free>=(60 if start else 8)*C.GiB,'actual free floor before phase/custody')

def log_bounds(root):
    """Bound all original streams, including setup and nested control logs.

    Live files are observed with lstat only here. Stable complete byte hashes
    remain the job of their terminal receipts and original archive reader.
    """
    root=Path(root);C.need(stat.S_ISDIR(root.lstat().st_mode),'ordinary evidence log root')
    rows=[];total=entries=0
    def walk_error(error):raise error
    for here,ds,fs in os.walk(root,followlinks=False,onerror=walk_error):
        for name in ds:
            C.need(stat.S_ISDIR((Path(here)/name).lstat().st_mode),'ordinary log-scan directory')
        for name in fs:
            entries+=1;C.need(entries<=200000,'bounded complete evidence namespace')
            p=Path(here)/name
            if p.suffix not in ('.stdout','.stderr'):continue
            st=p.lstat()
            C.need(stat.S_ISREG(st.st_mode) and 0<=st.st_size<=32*C.MiB,'each original stream at most32MiB')
            total+=st.st_size;C.need(total<=256*C.MiB,'all evidence streams at most256MiB')
            rows.append({'path':p.relative_to(root).as_posix(),'bytes':st.st_size})
    return {'schema':'hepta.clock4.complete-log-bounds.r1','files':len(rows),'bytes':total,
            'each_cap_bytes':32*C.MiB,'aggregate_cap_bytes':256*C.MiB,
            'paths':sorted(rows,key=lambda r:r['path']),'scope':'complete recursive lstat bounds; not stable content hashes'}

def source_inventory_after(source,initial,root,label,end,allowed=()):
    C.need(label.replace('_','').isalnum(),'literal snapshot label')
    expected={r['path']:r for r in initial['files']};names,links=Q.source_namespace(source)
    C.save(root/'source'/(label+'.namespace.json'),{'missing':sorted(set(expected)-names),'extra':sorted(names-set(expected))},32*C.MiB)
    C.need(names==set(expected) and links==Q.source_link_rows(initial),'same full namespace/link object')
    rows=[];changes=[];total=changed=0
    for n in sorted(expected):
        C.need(time.monotonic()<end,'source snapshot original deadline')
        row={'path':n,**Q.source_member_pin(source,n)};rows.append(row);total+=row['bytes']
        C.need(total<=4*C.GiB,'complete source bound')
        if row!=expected[n]:
            C.need(row['mode']!='120000' and expected[n]['mode']!='120000','original link cannot change')
            raw=C.read(source/n,16*C.MiB);changed+=len(raw);C.need(changed<=64*C.MiB,'changed bytes cap')
            saved='source/changed/'+label+'/'+n;C.write_new(root/saved,raw,16*C.MiB)
            changes.append({'path':n,'before':expected[n],'after':row,'saved_path':saved,'allowed':n in allowed})
    result={'revision':initial['revision'],'files':rows,'bytes':total,'label':label,'changes':changes,'changed_bytes':changed}
    C.save(root/'source'/(label+'.inventory.json'),result,32*C.MiB)
    C.need(all(x['allowed'] for x in changes),'only declared preparation edits')
    return result

def changed_proposal(source,initial,mutable,final,root):
    delta=[]
    for n in sorted(mutable):
        delta.extend(difflib.unified_diff(mutable[n]['content'].splitlines(True),C.read(source/n,16*C.MiB).decode().splitlines(True),
                     fromfile='reviewed-input/'+n,tofile='actual-preparation/'+n))
    C.write_new(root/'source/FIX_FMT_BAZEL.diff',''.join(delta).encode(),16*C.MiB)
    C.save(root/'source/PREPARATION_PROPOSAL.json',{'status':'review-required' if final['changes'] else 'reviewed-bytes-unchanged',
           'actual_changes':final['changes'],'source_revision':initial['revision'],'new_test_permission':False},32*C.MiB)

def failure_source_capture(source,initial,mutable,root,end):
    """Best-effort reads only, within the original remaining worker budget.

    Capture the six declared source/lock images first, then attempt the full
    tracked snapshot. Neither a partial snapshot nor a changed file can grant
    permission to continue the failed build/test sequence.
    """
    source=Path(source);root=Path(root);free_guard(root)
    C.need(time.monotonic()<end and stat.S_ISDIR(source.lstat().st_mode),'bounded original source failure capture')
    rows=[];diff=[];total=0;names=sorted(mutable)
    for name in names:
        if time.monotonic()>=end:break
        try:
            relative=C.relative(name);parent=source
            for part in relative.parts[:-1]:
                parent/=part;C.need(stat.S_ISDIR(parent.lstat().st_mode),'ordinary failure-source ancestor')
            path=source/relative;C.need(stat.S_ISREG(path.lstat().st_mode),'ordinary declared mutable source')
            raw=C.read(path,16*C.MiB);actual=Q.source_member_pin(source,name)
            C.need(C.pin(raw)=={k:actual[k] for k in ('bytes','sha256')},'same full failed-stage source bytes')
            proposed_total=total+len(raw);C.need(proposed_total<=64*C.MiB,'all declared failed-source bytes cap')
            saved='source/failure_known/'+name;C.write_new(root/saved,raw,16*C.MiB)
            total=proposed_total
            row={'path':name,'saved_path':saved,'actual':actual,
                 'before':{k:v for k,v in mutable[name].items() if k!='content'}}
            try:
                current=raw.decode('utf-8')
                diff.extend(difflib.unified_diff(mutable[name]['content'].splitlines(True),current.splitlines(True),
                            fromfile='reviewed-input/'+name,tofile='failed-stage/'+name))
                row['text_diff_available']=True
            except UnicodeError as error:
                row['text_diff_available']=False;row['text_diff_error']=type(error).__name__+': '+str(error)
            rows.append(row)
        except BaseException as error:
            rows.append({'path':name,'error':{'type':type(error).__name__,'message':str(error)}})
    raw_diff=''.join(diff).encode()
    C.write_new(root/'source/FAILED_STAGE_SOURCE.diff',raw_diff,16*C.MiB)
    known={'schema':'hepta.clock4.failed-source-capture.r1','scope':'original saved bytes only; no retry or source acceptance',
           'source_revision':initial['revision'],'declared_paths':names,'rows':rows,'saved_bytes':total,
           'complete_declared_mutable_set':len(rows)==len(names) and all('actual' in r for r in rows),
           'unvisited_paths':names[len(rows):],'full_tracked_snapshot':None,'new_build_test_permission':False}
    C.save(root/'source/FAILED_DECLARED_SOURCE.json',known,32*C.MiB)
    try:
        C.need(time.monotonic()<end,'remaining original time for full failed-source snapshot');free_guard(root)
        final=source_inventory_after(source,initial,root,'after_failure',end,mutable)
        known['full_tracked_snapshot']={'status':'complete','files':len(final['files']),
            'inventory':C.pin(C.read(root/'source/after_failure.inventory.json',32*C.MiB)),
            'actual_changes':final['changes']}
    except BaseException as error:
        known['full_tracked_snapshot']={'status':'incomplete-or-rejected','error':{'type':type(error).__name__,'message':str(error)},
            'any_partial_files_retained':True}
    C.save(root/'source/FAILED_SOURCE_CAPTURE_RESULT.json',known,32*C.MiB)
    C.fsync_dir(root/'source');return known

def product_copy(source,destination,cap,end):
    import archive_stream as A
    before=A.stream_pin(source,cap,end);st=Path(source).lstat()
    fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC);destination=Path(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with os.fdopen(fd,'rb') as inp,destination.open('xb') as out:
        C.need(A.identity(os.fstat(inp.fileno()))==A.identity(st),'held original copy source');h=hashlib.sha256();n=0
        while True:
            A.deadline(end);b=inp.read(A.CHUNK)
            if not b:break
            n+=len(b);C.need(n<=before['bytes'],'copy bound');h.update(b);out.write(b)
        out.flush();os.fsync(out.fileno())
        C.need({'bytes':n,'sha256':h.hexdigest()}==before and A.identity(os.fstat(inp.fileno()))==A.identity(st),'complete held source copy')
    C.need(A.stream_pin(source,cap,end)==before==A.stream_pin(destination,cap,end),'original and full copy exact')
    C.fsync_dir(destination.parent);return before
