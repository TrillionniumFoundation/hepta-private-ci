"""Bounded qualification / separately authorized permission sealing of fixed source.
This file is external to frozen a293 source. No candidate import, exec, or repair.
"""
from pathlib import PurePosixPath
from io import BytesIO
import argparse, ast, hashlib, json, os, resource, signal, stat, sys, time, traceback, warnings, zipfile

ROOT = '/home/qian-qi/work/ndu-joint-raw-gain-29c21622-v1r1'
SOURCE = ROOT + '/source_package'
SOURCE_SHA = 'a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4'
ZIP_PATH = ROOT + '.SOURCE_ORIGINALS.zip'
ZIP_PIN = {'bytes':982486,'sha256':'f745c0695abf26dd0c4f80867213754f7905eaf3c737a01504a2cb6d8506452a'}
INVENTORY_PATH = ROOT + '/SOURCE_INSTALL_INSPECTION_v1.json'
INVENTORY_PIN = {'bytes':91039,'sha256':'8de217a5d76ab14d6c13eabbe75cd1b3769603794feac4c93be3042dc257009a'}
INSTALLER_PIN = {'bytes':5052,'sha256':'32e690b64654b97f21ad832c27dc8856fe6d8cbf161b5680a219c3de6b45b380'}
SCRIPT = ROOT + '.SOURCE_QUALIFICATION_V1.py'
OLD_JOB = '1a2bb1a8e24-49c7-41f0'
INSPECTION_JOB = '1a2bb1ef37d-49c7-424e'
CONFIG = {
 'qualify': {'output':ROOT+'/source_qualification_once_v1r1_readonly_v1',
             'key':'ndu-joint-raw-gain-source-qualification-29c21622-v1r1-readonly-v1',
             'work':60,'close':15,'total':75,'normal':90},
 'seal-permissions': {'output':ROOT+'/source_permissions_once_v1r1_v1',
             'key':'ndu-joint-raw-gain-source-permissions-29c21622-v1r1-v1',
             'work':120,'close':15,'total':135,'normal':150},
}
FILE_CAP, RUN_CAP, ZIP_CAP = 1<<20, 4<<20, 8<<20
RFLAGS = os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC
B = None

def need(ok, message):
    if not ok: raise ValueError(message)

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def encode(value):
    return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=True,allow_nan=False)+'\n').encode('ascii')

def decode(raw):
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,'Duplicate JSON key');result[key]=value
        return result
    def bad(value): raise ValueError('Nonfinite JSON '+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def error(exc):
    return {'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}

class Budget:
    def __init__(self,c):
        self.c=c;self.entry=time.monotonic();self.phase='work';self.expired=False
        self.deadline=self.entry+c['work'];self.work_end=None;self.hard_bound=self.entry+c['total']
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        resource.setrlimit(resource.RLIMIT_CPU,(40,45))
        resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
        resource.setrlimit(resource.RLIMIT_FSIZE,(ZIP_CAP,ZIP_CAP))
        signal.signal(signal.SIGALRM,self.handler);signal.signal(signal.SIGXCPU,self.handler)
        signal.setitimer(signal.ITIMER_REAL,max(.000001,self.deadline-time.monotonic()))
    def handler(self,signum,frame):
        if self.phase=='closing':
            if signum==signal.SIGXCPU or time.monotonic()>=self.deadline: os._exit(124)
            signal.setitimer(signal.ITIMER_REAL,max(.000001,self.deadline-time.monotonic()))
            return
        if self.expired:
            if signum==signal.SIGXCPU or time.monotonic()>=self.hard_bound: os._exit(124)
            signal.setitimer(signal.ITIMER_REAL,max(.000001,self.hard_bound-time.monotonic()))
            return
        self.abort_work()
    def abort_work(self):
        if not self.expired:
            self.expired=True
            self.hard_bound=min(self.hard_bound,self.entry+self.c['total'],time.monotonic()+self.c['close'])
            signal.setitimer(signal.ITIMER_REAL,max(.000001,self.hard_bound-time.monotonic()))
        elif time.monotonic()>=self.hard_bound: os._exit(124)
        raise TimeoutError('Source-only work wall/CPU expired; absolute hard closing bound armed')
    def guard(self):
        if self.phase=='closing':
            if time.monotonic()>=self.deadline: os._exit(124)
        elif self.expired or time.monotonic()>=self.deadline:
            self.abort_work()
    def close(self):
        old=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGXCPU})
        try:
            self.work_end=time.monotonic()
            self.deadline=min(self.entry+self.c['total'],self.work_end+self.c['close'],
                              self.hard_bound if self.hard_bound is not None else float('inf'))
            self.phase='closing';self.guard()
            signal.setitimer(signal.ITIMER_REAL,max(.000001,self.deadline-time.monotonic()))
        finally: signal.pthread_sigmask(signal.SIG_SETMASK,old)

def guard(): B.guard()

def parts(name):
    p=PurePosixPath(name)
    need(type(name) is str and name and '\\' not in name and not p.is_absolute()
         and str(p)==name and all(x not in ('','..','.') for x in p.parts),'Confined relative name')
    return p.parts

def directory_fd(path):
    need(path.startswith('/') and str(PurePosixPath(path))==path,'Canonical absolute directory')
    fd=os.open('/',RFLAGS|os.O_DIRECTORY)
    try:
        for name in PurePosixPath(path).parts[1:]:
            guard();new=os.open(name,RFLAGS|os.O_DIRECTORY,dir_fd=fd);os.close(fd);fd=new
        return fd
    except BaseException: os.close(fd);raise

def leaf_fd(root,name):
    seq=parts(name);fd=os.dup(root)
    try:
        for item in seq[:-1]:
            guard();new=os.open(item,RFLAGS|os.O_DIRECTORY,dir_fd=fd);os.close(fd);fd=new
        return os.open(seq[-1],RFLAGS,dir_fd=fd)
    finally: os.close(fd)

def sig(st):
    return {'dev':st.st_dev,'ino':st.st_ino,'bytes':st.st_size,'mtime_ns':st.st_mtime_ns,
            'ctime_ns':st.st_ctime_ns,'mode':stat.S_IMODE(st.st_mode),'uid':st.st_uid,
            'gid':st.st_gid,'nlink':st.st_nlink}

def read_fd(fd,cap,expected=None):
    guard();before=os.fstat(fd)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,'Bounded single-link regular file')
    os.lseek(fd,0,os.SEEK_SET);chunks=[];count=0
    while True:
        guard();block=os.read(fd,min(1<<20,cap+1-count))
        if not block: break
        chunks.append(block);count+=len(block);need(count<=cap,'File byte cap')
    after=os.fstat(fd);need(sig(before)==sig(after) and count==before.st_size,'Stable EOF read')
    raw=b''.join(chunks)
    if expected is not None: need(pin(raw)==expected,'Complete byte/SHA identity')
    return raw,sig(after)

def read_at(root,name,cap,expected=None):
    fd=leaf_fd(root,name)
    try: return read_fd(fd,cap,expected)
    finally: os.close(fd)

def read_path(path,cap,expected=None):
    p=PurePosixPath(path);fd=directory_fd(str(p.parent))
    try: return read_at(fd,p.name,cap,expected)
    finally: os.close(fd)

def listing(root):
    files={};dirs={'':sig(os.fstat(root))}
    def walk(fd,prefix,depth):
        guard();need(depth<=20,'Source depth bound')
        with os.scandir(fd) as it:
            names=[]
            for entry in it:
                need(len(names)<512,'Directory entry bound');names.append(entry.name)
        for name in sorted(names):
            guard();parts(name);rel=prefix+'/'+name if prefix else name
            observed=os.stat(name,dir_fd=fd,follow_symlinks=False)
            if stat.S_ISDIR(observed.st_mode):
                need(len(dirs)<128,'Source directory bound')
                sub=os.open(name,RFLAGS|os.O_DIRECTORY,dir_fd=fd)
                try:
                    need(sig(observed)==sig(os.fstat(sub)),'Stable directory open')
                    dirs[rel]=sig(observed);walk(sub,rel,depth+1)
                finally: os.close(sub)
            else:
                need(stat.S_ISREG(observed.st_mode) and observed.st_nlink==1,'No special/symlink/hardlink source')
                need(len(files)<512,'Source file bound');files[rel]=sig(observed)
    walk(root,'',0);return files,dirs

def snapshot(root,wanted):
    listed,dirs=listing(root);need(set(listed)==set(wanted),'Exact241 source file set')
    files={}
    for name in sorted(wanted):
        raw,st=read_at(root,name,wanted[name]['bytes'],wanted[name])
        need(st==listed[name],'Source stable after listing: '+name)
        files[name]={'identity':pin(raw),'stat':st}
    after,dirs_after=listing(root)
    need(after==listed and dirs_after==dirs,'Stable complete source snapshot')
    return {'files':files,'directories':dirs,'members':len(files)}

def raw_write(fd,data):
    view=memoryview(data)
    while view:
        guard();n=os.write(fd,view);need(n>0,'Positive write');view=view[n:]

class Writer:
    def __init__(self,fd):
        self.fd=fd;self.files={};self.total=0
    def raw(self,name,data):
        guard();need(len(parts(name))==1 and name not in self.files,'Unique flat output')
        need(type(data) is bytes and len(data)<=FILE_CAP and len(self.files)<32 and self.total+len(data)<=RUN_CAP,'Complete output caps')
        fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=self.fd)
        try: raw_write(fd,data);os.fsync(fd)
        finally: os.close(fd)
        os.fsync(self.fd);actual,_=read_at(self.fd,name,FILE_CAP,pin(data))
        need(actual==data,'Full output readback');self.files[name]=pin(data);self.total+=len(data);return self.files[name]
    def value(self,name,value): return self.raw(name,encode(value))

def expected_request(mode,sha,qualification_sha=None):
    c=CONFIG[mode];args=['-I','-B','-u',SCRIPT,'--mode',mode,'--script-sha',sha]
    if mode=='seal-permissions':
        args+=['--qualification-receipt-sha',qualification_sha,
               '--authorize-permissions','root-authorized-exact197-permissions-v1']
    return {'host':'rog','executable':'/usr/bin/python3.14','args':args,'cwd':'/home/qian-qi/work',
            'idempotency_key':c['key'],'timeout_seconds':c['normal'],'memory_max_bytes':256<<20,
            'cpu_quota_percent':100,'nice':15}

def original_source(writer):
    zraw,zstat=read_path(ZIP_PATH,ZIP_PIN['bytes'],ZIP_PIN)
    with zipfile.ZipFile(BytesIO(zraw)) as z:
        names=z.namelist()
        need(len(names)==len(set(names))==241 and 'SOURCE_MANIFEST.json' in names,'Exact241 unique source ZIP')
        need(all(not n.endswith('/') and len(n.encode())<=240 and parts(n) for n in names),'ZIP confined names')
        need(sum(i.file_size for i in z.infolist())<=16<<20 and all(not i.flag_bits&1 for i in z.infolist()),'ZIP raw/encryption bound')
        mf=z.read('SOURCE_MANIFEST.json')
        need(pin(mf)=={'bytes':43555,'sha256':SOURCE_SHA},'Frozen a293 manifest')
        wanted=dict(decode(mf)['files']);wanted['SOURCE_MANIFEST.json']=pin(mf)
        need(set(wanted)==set(names),'ZIP/MF complete agreement')
        for name in names:
            guard();need(pin(z.read(name))==wanted[name],'Whole member SHA/CRC/EOF '+name)
        need(wanted['executor/prepare_install.py']==INSTALLER_PIN,'Old installer preserved')
    invraw,invstat=read_path(INVENTORY_PATH,INVENTORY_PIN['bytes'],INVENTORY_PIN)
    inv=decode(invraw)
    need(inv['schema']=='ndu.joint-raw-gain.source-install-inspection.v1'
         and inv['original_install_job']==OLD_JOB and inv['original_install_exit_code']==124
         and inv['archive']==ZIP_PIN and inv['source_manifest_sha256']==SOURCE_SHA
         and inv['original_install_success_claimed'] is False
         and inv['all_expected_source_bytes_present'] is True
         and inv['missing']==inv['mismatched']==inv['extra']==[],'Original completed inventory')
    observed={}
    for item in inv['installed']:
        n=item['name'];need(n in wanted and n not in observed and item['actual']==item['expected']==wanted[n],'All original inventory entries')
        need(type(item['mode']) is int and item['mode'] in (0o444,0o600),'Fixed original modes')
        observed[n]=item
    need(set(observed)==set(wanted),'Full inventory241')
    selected=sorted(n for n in observed if observed[n]['mode']==0o600)
    need(len(selected)==197 and len(observed)-len(selected)==44,'Fixed197 writable /44 sealed original files')
    writer.raw('SOURCE_MANIFEST.original.json',mf)
    writer.raw('PRIOR_INSPECTION.original.json',invraw)
    writer.value('SOURCE_ARCHIVE_READBACK.json',{'archive':ZIP_PIN,'source_manifest_sha256':SOURCE_SHA,
                 'members':wanted,'all_241_members_SHA_CRC_EOF_verified':True})
    return wanted,selected,observed,{'archive':{'identity':pin(zraw),'stat':zstat},'inventory':{'identity':pin(invraw),'stat':invstat}}

def previous_qualification(receipt_sha,script_sha,wanted):
    need(type(receipt_sha) is str and len(receipt_sha)==64 and all(c in '0123456789abcdef' for c in receipt_sha),'Actual qualification receipt SHA required')
    qroot=CONFIG['qualify']['output']
    raw,_=read_path(qroot+'/RECEIPT.json',FILE_CAP)
    need(pin(raw)['sha256']==receipt_sha,'Exact previous qualification receipt')
    receipt=decode(raw)
    need(receipt['schema']=='ndu.joint-source-control.receipt.v1' and receipt['mode']=='qualify'
         and receipt['passed'] is True and receipt['source_manifest_sha256']==SOURCE_SHA
         and receipt['control_source_sha256']==script_sha and receipt['original_install_exit_code']==124
         and receipt['original_install_success_claimed'] is False and receipt['closing_errors']==[]
         and receipt['all_members_SHA_CRC_EOF_verified'] is True,'Actual complete qualification receipt')
    arc=receipt['archive'];need(arc['path']==qroot+'/QUALIFICATION.original.zip','Fixed qualification archive path')
    zr,_=read_path(arc['path'],ZIP_CAP,{'bytes':arc['bytes'],'sha256':arc['sha256']})
    full={}
    with zipfile.ZipFile(BytesIO(zr)) as z:
        names=z.namelist();need(len(names)==len(set(names)) and len(names)<=32 and set(names)==set(receipt['members']),'Previous full qualification archive')
        need(sum(i.file_size for i in z.infolist())<=RUN_CAP
             and all(i.file_size<=FILE_CAP and not i.flag_bits&1 for i in z.infolist()),'Previous qualification archive bounds')
        for name in names:
            guard();parts(name);data=z.read(name)
            need(pin(data)==receipt['members'][name],'Previous qualification full SHA/CRC/EOF')
            full[name]=data
    result=decode(full['RESULT.json']);before=decode(full['SOURCE_BEFORE.json']);after=decode(full['SOURCE_AFTER.json'])
    records=decode(full['OPERATIONS.json'])
    need(result['passed'] is True and result['mode']=='qualify' and result['AST_returns']==116
         and result['source_manifest_sha256']==SOURCE_SHA and result['source_archive']==ZIP_PIN
         and result['control_source_sha256']==script_sha and result['original_install_job']==OLD_JOB
         and result['source_members']==241 and result['permission_operations_completed']==0
         and result['scientific_start_authorized'] is False and result['error'] is None
         and result['closing_errors']==[] and before==after,'Complete readonly source qualification')
    py=sorted(n for n in wanted if n.endswith('.py'))
    need(len(py)==116 and len(records)==232,'All116 qualification request/returns')
    for i,name in enumerate(py):
        request,returned=records[2*i:2*i+2]
        need(request=={'kind':'request','ordinal':i,'name':name,'identity':wanted[name],'operation':'AST_compile_only'},'Exact AST request')
        need(returned['kind']=='return' and returned['ordinal']==i and returned['name']==name
             and returned['identity']==wanted[name] and returned['AST_compile_only'] is True
             and returned['executed_or_imported'] is False,'Exact AST successful return')
    return after,{'receipt':{'path':qroot+'/RECEIPT.json',**pin(raw)},'archive':arc,'members':len(full),
                  'normal_job_and_full_streams_must_also_be_accepted_by_root':True}

def ast_qualify(source_fd,wanted,before,records,state):
    py=sorted(n for n in wanted if n.endswith('.py'));need(len(py)==116,'Exactly116 AST operations')
    for ordinal,name in enumerate(py):
        guard();raw,st=read_at(source_fd,name,wanted[name]['bytes'],wanted[name])
        need(st==before['files'][name]['stat'],'Source unchanged immediately before AST')
        request={'kind':'request','ordinal':ordinal,'name':name,'identity':pin(raw),'operation':'AST_compile_only'}
        records.append(request);state['pending']=request
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            tree=ast.parse(raw,filename=SOURCE+'/'+name)
            compiled=compile(tree,SOURCE+'/'+name,'exec',dont_inherit=True)
            del compiled,tree
        rows=[{'category':x.category.__name__,'message':str(x.message),'filename':x.filename,'lineno':x.lineno} for x in caught]
        records.append({'kind':'return','ordinal':ordinal,'name':name,'identity':pin(raw),
                        'AST_compile_only':True,'executed_or_imported':False,'warnings':rows})
        state['AST_returns']+=1;state['warnings']+=len(rows);state['pending']=None
        for x in caught: warnings.showwarning(x.message,x.category,x.filename,x.lineno,file=sys.stderr,line=x.line)

def permission_seal(source_fd,wanted,before,selected,records,state):
    keep=('dev','ino','bytes','mtime_ns','uid','gid','nlink')
    for ordinal,name in enumerate(selected):
        guard();fd=leaf_fd(source_fd,name)
        try:
            raw,pre=read_fd(fd,wanted[name]['bytes'],wanted[name])
            need(pre==before['files'][name]['stat'] and pre['mode']==0o600,'Exact selected fd before chmod')
            req={'kind':'request','ordinal':ordinal,'name':name,'identity':pin(raw),'stat':pre,'new_mode':0o444}
            records.append(req);state['pending']=req
            guard();os.fchmod(fd,0o444);os.fsync(fd)
            raw,post=read_fd(fd,wanted[name]['bytes'],wanted[name])
            returned={'kind':'return','ordinal':ordinal,'name':name,'identity':pin(raw),'stat':post,'fd_fsync_returned':True}
            records.append(returned)
            need(post['mode']==0o444 and all(post[k]==pre[k] for k in keep),'Only permission/ctime changed on same fd')
            state['permission_operations_completed']+=1;state['pending']=None
        finally: os.close(fd)

def compare_after(mode,before,after,selected):
    need(before['directories']==after['directories'] and set(before['files'])==set(after['files']),'Unchanged source namespace')
    if mode=='qualify':
        need(after==before,'Readonly qualification changed no source metadata/bytes');return
    keep=('dev','ino','bytes','mtime_ns','uid','gid','nlink')
    for name,old in before['files'].items():
        new=after['files'][name]
        need(old['identity']==new['identity'] and new['stat']['mode']==0o444,'Full same source and final0444')
        need(all(old['stat'][k]==new['stat'][k] for k in keep),'Source inode/owner/content attributes unchanged')
        if name not in selected: need(old==new,'Originally0444 files untouched')

def preserve(out_fd,writer,output):
    guard();names=sorted(writer.files)
    need(set(os.listdir(writer.fd))==set(names),'All run files in final archive')
    fd=os.open('QUALIFICATION.original.zip',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=out_fd)
    with os.fdopen(fd,'wb') as f:
        with zipfile.ZipFile(f,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
            for name in names:
                guard();raw,_=read_at(writer.fd,name,FILE_CAP,writer.files[name])
                info=zipfile.ZipInfo(name,date_time=(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED
                z.writestr(info,raw);need(f.tell()<=ZIP_CAP,'Archive byte cap')
        f.flush();os.fsync(f.fileno())
    os.fsync(out_fd);raw,_=read_at(out_fd,'QUALIFICATION.original.zip',ZIP_CAP)
    with zipfile.ZipFile(BytesIO(raw)) as z:
        need(z.namelist()==names,'Final complete archive names')
        for name in names:
            guard();need(pin(z.read(name))==writer.files[name],'Final complete archive SHA CRC EOF')
    return {'path':output+'/QUALIFICATION.original.zip',**pin(raw)}

def main():
    global B
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=tuple(CONFIG),required=True)
    parser.add_argument('--script-sha',required=True)
    parser.add_argument('--qualification-receipt-sha')
    parser.add_argument('--authorize-permissions')
    args=parser.parse_args();c=CONFIG[args.mode];B=Budget(c)
    writer=None;out_fd=None;source_fd=None;before=None;after=None;wanted=None;selected=[]
    input_before=None;original_modes=None;primary=None;closing_errors=[];records=[]
    state={'AST_returns':0,'warnings':0,'permission_operations_completed':0,'pending':None}
    try:
        need(len(args.script_sha)==64 and all(x in '0123456789abcdef' for x in args.script_sha),'Full control source SHA')
        need(os.path.abspath(__file__)==SCRIPT,'Exact external control script path')
        need(sys.implementation.name=='cpython' and sys.version_info[:2]==(3,14)
             and os.path.realpath(sys.executable)=='/usr/bin/python3.14','Actual CPython3.14')
        if args.mode=='qualify':
            need(args.qualification_receipt_sha is None and args.authorize_permissions is None,'Readonly mode has no permission authorization')
        else:
            need(args.authorize_permissions=='root-authorized-exact197-permissions-v1','Separate explicit root permission authorization')
        control,control_stat=read_path(SCRIPT,FILE_CAP)
        need(pin(control)['sha256']==args.script_sha,'External control source identity')
        parent=directory_fd(ROOT)
        try:
            name=PurePosixPath(c['output']).name
            os.mkdir(name,0o700,dir_fd=parent);os.fsync(parent)
            out_fd=os.open(name,RFLAGS|os.O_DIRECTORY,dir_fd=parent);os.fsync(out_fd)
        finally: os.close(parent)
        os.mkdir('run',0o700,dir_fd=out_fd);os.fsync(out_fd)
        run_fd=os.open('run',RFLAGS|os.O_DIRECTORY,dir_fd=out_fd);os.fsync(run_fd);writer=Writer(run_fd)
        writer.raw('CONTROL_SOURCE.original.py',control)
        writer.value('EXPECTED_NORMAL_REQUEST.json',{'role':'expected request; actual normal is independently retained by root',
                     'request':expected_request(args.mode,args.script_sha,args.qualification_receipt_sha)})
        writer.value('ENVIRONMENT.json',{'sys_executable':sys.executable,'resolved_executable':os.path.realpath(sys.executable),
                     'version':sys.version,'implementation':sys.implementation.name,'control_source':pin(control),'control_stat':control_stat,
                     'budget':c,'CPU_soft_hard':[40,45],'AS_bytes':256<<20,'candidate_imports_or_calls':0})
        wanted,selected,original_modes,input_before=original_source(writer)
        writer.value('HISTORY.json',{'original_install_job':OLD_JOB,'original_install_exit_code':124,
                     'original_install_success_claimed':False,'inspection_job':INSPECTION_JOB,'inspection_file':INVENTORY_PIN,
                     'no_previous_execution_retried':True,'scientific_start_authorized':False})
        source_fd=directory_fd(SOURCE);before=snapshot(source_fd,wanted)
        writer.value('SOURCE_BEFORE.json',before)
        need(all(before['files'][n]['stat']['mode']==original_modes[n]['mode'] for n in wanted),'All current modes still match frozen inventory')
        if args.mode=='qualify':
            ast_qualify(source_fd,wanted,before,records,state)
        else:
            qualified,proof=previous_qualification(args.qualification_receipt_sha,args.script_sha,wanted)
            writer.value('PREVIOUS_QUALIFICATION.json',proof)
            need(qualified==before,'Same current inode/owner/mode/bytes as complete actual readonly qualification')
            plan={'authorization':args.authorize_permissions,'qualification_receipt_sha256':args.qualification_receipt_sha,
                  'selected_count':197,'unselected_count':44,'all_requests_fixed_before_any_fchmod':True,
                  'targets':[{'ordinal':i,'name':n,'identity':wanted[n],'before':before['files'][n]['stat'],
                              'new_mode':0o444} for i,n in enumerate(selected)],
                  'no_per_file_durable_ACK_claimed':True,'no_automatic_retry_or_rollback':True}
            writer.value('PERMISSION_PLAN.json',plan)
            permission_seal(source_fd,wanted,before,selected,records,state)
    except BaseException as exc:
        primary=error(exc)
        if state['pending'] is not None:
            records.append({'kind':'exception','request':state['pending'],'error':primary,
                            'no_missing_successful_return_reconstructed':True})
    finally:
        B.close()
        if writer is None:
            guard();print(json.dumps({'passed':False,'error':primary,'original_install_success_claimed':False},sort_keys=True),flush=True)
            sys.stderr.flush();guard();os._exit(1)
        def closing(name,fn):
            guard()
            try: value=fn();guard();return value
            except BaseException as exc:
                closing_errors.append({'phase':name,'error':error(exc)});return None
        if primary is not None:
            closing('primary-error',lambda:writer.value('FAILED_PREFIX.json',{'error':primary,'state':state}))
        closing('operations',lambda:writer.value('OPERATIONS.json',records))
        if before is not None:
            after=closing('source-after',lambda:snapshot(source_fd,wanted))
            if after is not None:
                closing('source-after-file',lambda:writer.value('SOURCE_AFTER.json',after))
                closing('source-relation',lambda:compare_after(args.mode,before,after,selected))
        def input_check():
            z,zs=read_path(ZIP_PATH,ZIP_PIN['bytes'],ZIP_PIN)
            inv,ivs=read_path(INVENTORY_PATH,INVENTORY_PIN['bytes'],INVENTORY_PIN)
            now={'archive':{'identity':pin(z),'stat':zs},'inventory':{'identity':pin(inv),'stat':ivs}}
            need(now==input_before,'Original source ZIP and inventory unchanged')
            me,_=read_path(SCRIPT,FILE_CAP);need(pin(me)['sha256']==args.script_sha,'Control source unchanged')
            return writer.value('INPUTS_AFTER.json',now)
        if input_before is not None: closing('input-after',input_check)
        mode_counts={};non0444=[]
        if after is not None:
            for name,item in after['files'].items():
                mode=item['stat']['mode'];mode_counts[str(mode)]=mode_counts.get(str(mode),0)+1
                if mode!=0o444: non0444.append({'name':name,'mode':mode,'mode_octal':oct(mode)})
        complete=(state['AST_returns']==116 and len(records)==232) if args.mode=='qualify' else (state['permission_operations_completed']==197 and len(records)==394 and not non0444)
        passed=primary is None and not closing_errors and before is not None and after is not None and complete
        usage=resource.getrusage(resource.RUSAGE_SELF)
        result={'schema':'ndu.joint-source-control.result.v1','mode':args.mode,'passed':passed,
                'source_manifest_sha256':SOURCE_SHA,'source_archive':ZIP_PIN,'source_members':0 if after is None else after['members'],
                'control_source_sha256':args.script_sha,'original_install_job':OLD_JOB,'original_install_exit_code':124,
                'original_install_success_claimed':False,'AST_returns':state['AST_returns'],'warning_count':state['warnings'],
                'permission_operations_completed':state['permission_operations_completed'],'mode_counts_decimal':mode_counts,
                'non0444':non0444,'permission_seal_0444_complete':after is not None and not non0444,
                'source_content_writes':0,'source_files_replaced_or_deleted':0,'source_directory_mutations':0,
                'candidate_imports_or_calls':0,'model_codec_native_or_new_target_calls':0,
                'preflight_still_required':True,'scientific_start_authorized':False,'automatic_retry':False,
                'error':primary,'closing_errors':closing_errors,'pending_operation':state['pending'],
                'work_wall_seconds':B.work_end-B.entry,'absolute_closing_deadline_from_entry':B.deadline-B.entry,
                'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss}
        result_pin=closing('result',lambda:writer.value('RESULT.json',result))
        archive=closing('complete-archive',lambda:preserve(out_fd,writer,c['output'])) if result_pin is not None else None
        outer=Writer(out_fd)
        if archive is not None:
            closing('archive-report',lambda:outer.value('ARCHIVE_REPORT.json',{'archive':archive,'members':writer.files,
                    'all_members_SHA_CRC_EOF_verified':True}))
        final_passed=passed and result_pin is not None and archive is not None and not closing_errors
        receipt={'schema':'ndu.joint-source-control.receipt.v1','mode':args.mode,'passed':final_passed,
                 'source_manifest_sha256':SOURCE_SHA,'control_source_sha256':args.script_sha,'result':result_pin,
                 'archive':archive,'members':dict(writer.files),'all_members_SHA_CRC_EOF_verified':archive is not None,
                 'original_install_job':OLD_JOB,'original_install_exit_code':124,'original_install_success_claimed':False,
                 'closing_errors':closing_errors,'wall_seconds':time.monotonic()-B.entry,'scientific_start_authorized':False,
                 'hard_deadline_retains_only_completed_durable_prefix':True,'automatic_retry':False}
        guard()
        try: receipt_pin=outer.value('RECEIPT.json',receipt)
        except BaseException: guard();os._exit(1)
        guard();print(json.dumps({'passed':final_passed,'mode':args.mode,'output':c['output'],'receipt':receipt_pin,
                     'AST_returns':state['AST_returns'],'permission_operations_completed':state['permission_operations_completed'],
                     'permission_seal_0444_complete':result['permission_seal_0444_complete']},sort_keys=True),flush=True)
        sys.stderr.flush();guard();os._exit(0 if final_passed else 1)

if __name__=='__main__': main()




