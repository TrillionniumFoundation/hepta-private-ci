"""Four bounded source-transport stages and one exact create-only installation.

Invoked as exact -c source with one complete JSON stdin. No imported project
module or candidate call; parsing AST is the only Python-source operation.
"""
from pathlib import Path, PurePosixPath
import ast,base64,gzip,hashlib,io,json,os,resource,signal,stat,sys,time,traceback,zipfile

ROOT=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1')
ARCHIVE=Path('/data/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1')
LAYOUT={'all_zip_writes_high_water_capped': True,
 'archive_failure_manifest_cap': 1048576,
 'archive_manifest_cap': 1048576,
 'archive_member_utf8_bytes_max': 512,
 'archive_split': 37580963840,
 'capacity_samples_are_not_summed': True,
 'cloud_allocation_claimed': False,
 'cross_volume_atomic_commit_claimed': False,
 'exactly_two_parts_including_empty': True,
 'failure_prefix_may_be_partial': True,
 'filesystem_overhead_bound_is_conditional': True,
 'free_bytes_min': {'data': 38923141120, 'home': 103079215104},
 'free_inodes_min': {'data': 16, 'home': 1120000},
 'full_chain_frontier_future_caps_require_matching_successor_sources': True,
 'future_frontier_install_directories_each': 3595,
 'future_frontier_install_files_each': 519,
 'future_frontier_install_logical_cap_each': 134217728,
 'future_frontier_installations_counted': 2,
 'future_original_staging_caps_enforced': True,
 'future_parent_actual_origin_records_cap': 64,
 'future_parent_normal_records_cap': 4,
 'future_parent_original_record_bytes_cap': 16777216,
 'metadata_archive_cap': 2164260864,
 'metadata_output_cap': 2147483648,
 'multi_disk_zip': False,
 'new_output_name_parts_max': 8,
 'nonrefundable_prewrite_reservation': True,
 'parts_created_exclusively': True,
 'physical_st_blocks_measured': False,
 'private_legacy_root': '/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1/legacy58_source',
 'producer_and_parent_source_installations_precede_entry_free_sample': True,
 'producer_archive': '/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1/archive_parts/ORIGINALS.manifest.json',
 'producer_archive_cap': 54760833024,
 'producer_archive_kind': 'two-part-single-disk-logical-ZIP_STORED',
 'producer_archive_parts': [{'cap': 37580963840,
                             'offset': 0,
                             'ordinal': 0,
                             'path': '/data/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1/archive_parts/ORIGINALS.part00',
                             'volume': 'data'},
                            {'cap': 17179869184,
                             'offset': 37580963840,
                             'ordinal': 1,
                             'path': '/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1/archive_parts/ORIGINALS.part01',
                             'volume': 'home'}],
 'producer_archive_report': '/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1/first_four_modal_joint_v1/ARCHIVE_REPORT.json',
 'producer_evidence_cap': 51539607552,
 'producer_output_root': '/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1/first_four_modal_joint_v1',
 'producer_receipt': '/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1/first_four_modal_joint_v1/RECEIPT.json',
 'producer_receipt_cap': 2097152,
 'producer_report_cap': 268435456,
 'producer_run': '/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1/first_four_modal_joint_v1/run',
 'producer_run_metadata_cap': 2147483648,
 'reader_archive_cap': 3238002688,
 'reader_output_cap': 3221225472,
 'reader_output_root': '/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1/first_saved_v1',
 'roots': {'data': '/data/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1',
           'home': '/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1'},
 'schema': 'ndu.four-modal-joint.segmented-logical-zip.layout.v1',
 'segmentation_control_directory_reserve': 128,
 'segmentation_control_reserve_bytes': 16777216,
 'segmentation_control_reserve_files': 16,
 'source_root': '/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-joint-segmented-29c21622-v1/source_package',
 'storage_exclusivity_claimed': False,
 'third_reassembled_archive_created': False,
 'two_filesystems_required': True}
SOURCE=ROOT/'source_package'
START=time.monotonic();END=None;WRITTEN=[]
def need(ok,msg):
    if not ok:raise ValueError(msg)
def close():
    global END
    if END is None:END=min(START+240,time.monotonic()+60)
    signal.signal(signal.SIGALRM,lambda *a:os._exit(124));signal.signal(signal.SIGXCPU,lambda *a:os._exit(124))
    check();signal.setitimer(signal.ITIMER_REAL,END-time.monotonic())
def alarm(*a):
    close();raise TimeoutError('Source installation work expired; the same closing clock is armed')
def check():
    if END is not None:
        if time.monotonic()>=END:os._exit(124)
    elif time.monotonic()>=START+180:alarm()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def data(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
def parse(b):
    def pairs(xs):
        d={}
        for k,v in xs:need(k not in d,'Duplicate JSON key');d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def token(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def sync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def owned(p):
    s=p.lstat();need(stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and p.resolve(strict=True)==p,'Owned nonsymlink directory')
def directory(p,exclusive=False):
    p.mkdir(mode=0o700,exist_ok=not exclusive);owned(p)
def read(p,cap,wanted=None):
    check();need(p.resolve(strict=True)==p,'No path symlinks')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,'Bounded regular source')
        rows=[];total=0
        while True:
            check();b=os.read(fd,min(1<<20,cap+1-total))
            if not b:break
            rows.append(b);total+=len(b);need(total<=cap,'Complete EOF cap')
        after=os.fstat(fd)
    finally:os.close(fd)
    raw=b''.join(rows);need(token(before)==token(after)==token(p.stat()) and len(raw)==before.st_size,'Stable complete source')
    if wanted is not None:need(pin(raw)==wanted,'Whole source pin')
    return raw
def write(p,b,mode=0o444):
    check();owned(p.parent);fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        v=memoryview(b)
        while v:
            check();n=os.write(fd,v);need(n>0,'Write progress');v=v[n:]
        os.fchmod(fd,mode);os.fsync(fd)
    finally:os.close(fd)
    WRITTEN.append(str(p));return pin(b)
def safe(n):
    p=PurePosixPath(n);need(type(n) is str and 0<len(n)<=512 and p.as_posix()==n and not p.is_absolute()
        and '..' not in p.parts and '\\' not in n and '\0' not in n,'Safe relative source name')
def main():
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm)
    signal.setitimer(signal.ITIMER_REAL,180)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CPU,(150,180))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});sys.dont_write_bytecode=True
    error=None;result=None;mode=None;stage=ROOT/'source_staging_v1'
    try:
        raw=sys.stdin.buffer.read((1<<20)+1);need(len(raw)<=1<<20,'Whole normal stdin under1MiB')
        packet=parse(raw);need(set(packet)=={'schema','mode','contract','part'}
            and packet['schema']=='ndu.four-modal-joint-forward.source-install.v1','Exact finite installation packet')
        mode=packet['mode'];c=packet['contract'];need(set(c)=={'root','source_manifest','source_zip','transport','parts','storage_layout'}
            and c['root']==str(ROOT) and c['storage_layout']==LAYOUT and len(c['parts'])==4 and c['transport']['bytes']<=2<<20
            and c['source_zip']['bytes']<=16<<20,'Exact complete bounded source contract')
        owned(ROOT.parent)
        owned(ARCHIVE.parent)
        need(ROOT.parent!=ARCHIVE.parent and str(ROOT)==LAYOUT['roots']['home']
            and str(ARCHIVE)==LAYOUT['roots']['data'],'Two fixed new task-owned volume roots')
        link={'schema':'ndu.four-modal-joint.segmented-logical-zip.link.v1','storage_layout':LAYOUT,
            'source_manifest':c['source_manifest'],'source_zip':c['source_zip']}
        if mode=='stage0':
            # One wholly new task namespace; no adoption of old failed prefixes.
            need(not ROOT.exists() and not ROOT.is_symlink() and not ARCHIVE.exists() and not ARCHIVE.is_symlink(),
                'New home task root and archive area must be absent before stage0')
            directory(ROOT,True);sync(ROOT);sync(ROOT.parent)
            directory(ARCHIVE,True);sync(ARCHIVE);sync(ARCHIVE.parent)
            directory(stage,True);write(stage/'CONTRACT.json',data(c))
            write(ROOT/'PLACEMENT_LINK.json',data(link));write(ARCHIVE/'PLACEMENT_LINK.json',data(link))
            sync(ROOT);sync(ARCHIVE)
        else:
            owned(ROOT);owned(ARCHIVE);owned(stage)
            need(read(stage/'CONTRACT.json',1<<20)==data(c),'Same fixed original staging contract')
        need(ROOT.stat().st_dev!=ARCHIVE.stat().st_dev,'Two independent actual filesystems; no summing one capacity twice')
        for task_root in (ROOT,ARCHIVE):
            need(read(task_root/'PLACEMENT_LINK.json',1<<20)==data(link)
                and stat.S_IMODE((task_root/'PLACEMENT_LINK.json').stat().st_mode)==0o444,
                'Both original immutable area/source/layout links remain exact')
        if mode in ('stage0','stage1','stage2','stage3'):
            i=int(mode[-1]);p=packet['part'];need(set(p)=={'index','base64'} and p['index']==i,'Only this one fixed transport part')
            body=base64.b64decode(p['base64'],validate=True)
            need(len(body)<=512<<10 and pin(body)==c['parts'][i],'Full transport-part bytes, not a truncated manifest')
            name=stage/('%02d.part'%i);write(name,body);sync(stage);sync(ROOT)
            if mode=='stage0':sync(ROOT.parent)
            read(name,512<<10,c['parts'][i])
            result={'mode':mode,'part':c['parts'][i],'source_manifest':c['source_manifest'],'candidate_calls':0}
        else:
            need(mode=='install' and packet['part'] is None,'Only create-only full install after all four stages')
            compressed=b''.join(read(stage/('%02d.part'%i),512<<10,p) for i,p in enumerate(c['parts']))
            need(pin(compressed)==c['transport'],'All transport bytes before extraction')
            with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as f:
                source_zip=f.read((16<<20)+1);need(len(source_zip)<=16<<20 and f.read(1)==b'','Whole bounded gzip EOF')
            need(pin(source_zip)==c['source_zip'] and source_zip[-22:-18]==b'PK\x05\x06'
                and source_zip[-2:]==b'\0\0','Exact full original source ZIP, no tail')
            files={};asts=0;total=0
            with zipfile.ZipFile(io.BytesIO(source_zip)) as z:
                need(not z.comment and 1<=len(z.infolist())<=2049,'Finite source members')
                for entry in z.infolist():
                    check();n=entry.filename;safe(n)
                    need(n not in files and not entry.is_dir() and not entry.flag_bits&1
                        and entry.compress_type==zipfile.ZIP_STORED and entry.file_size<=16<<20,'Full regular stored source member')
                    body=z.read(entry);total+=len(body);need(total<=32<<20,'Full expanded source bound')
                    files[n]=body
                    if n.endswith('.py'):ast.parse(body,filename=n);asts+=1
            mf=parse(files['SOURCE_MANIFEST.json']);need(pin(files['SOURCE_MANIFEST.json'])==c['source_manifest']
                and set(files)==set(mf['files'])|{'SOURCE_MANIFEST.json'}
                and all(pin(files[n])==p for n,p in mf['files'].items())
                and parse(files['STORAGE_LAYOUT.json'])==LAYOUT,'Whole manifest/all source bytes and fixed two-volume segmented layout before mutation')
            directory(SOURCE,True);dirs={SOURCE}
            for n,body in sorted(files.items()):
                check();dest=SOURCE/n
                for parent in reversed(dest.parents):
                    if SOURCE in parent.parents and parent not in dirs:directory(parent);dirs.add(parent)
                write(dest,body)
            # Every file has its own fsync. Every finite directory is closed once.
            for d in sorted(dirs,key=lambda x:len(x.parts),reverse=True):sync(d)
            sync(ROOT)
            for n,body in files.items():
                got=read(SOURCE/n,16<<20,pin(body));need(got==body and stat.S_IMODE((SOURCE/n).stat().st_mode)==0o444,'Full installed bytes and explicit readonly mode')
            need({p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob('*') if p.is_file()}==set(files),'No missing/unexpected installed source')
            write(ROOT/'SOURCE_ORIGINALS.zip',source_zip);sync(ROOT);read(ROOT/'SOURCE_ORIGINALS.zip',16<<20,c['source_zip'])
            # Retain/recheck all four exact transport parts and contract; no deletion.
            need(b''.join(read(stage/('%02d.part'%i),512<<10,p) for i,p in enumerate(c['parts']))==compressed,'Original transport remains whole')
            result={'mode':mode,'source_manifest':c['source_manifest'],'source_zip':c['source_zip'],
                'payloads':len(mf['files']),'files':len(files),'AST':asts,'expanded_bytes':total,
                'complete_installed_SHA_CRC_EOF':True,'source_mode':292,'candidate_calls':0,'old_paths_changed':False,
                'storage_layout':LAYOUT,'placement_link':pin(data(link))}
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    close();receipt={'passed':error is None and result is not None,'result':result,'error':error,
        'durable_written':WRITTEN,'wall_seconds':time.monotonic()-START,'automatic_retry':False,
        'partial_source_preserved_on_failure':True,'new_scientific_calls':0}
    if stage.exists():
        try:
            dest=stage/('RESULT_'+str(mode)+'.json');write(dest,data(receipt),0o600);sync(stage);read(dest,4<<20)
        except BaseException as exc:receipt['passed']=False;receipt['closing_error']=repr(exc)
    check();print(json.dumps(receipt,sort_keys=True),flush=True);check();os._exit(0 if receipt['passed'] else 1)

if __name__=='__main__':main()
