"""Archive completed V97 files once; no research imports or analysis."""
import hashlib,json,os,resource,signal,stat,time,zipfile
ROOT='/home/qian-qi/.local/hepta-research-wsp601614-row-reduction-v97'
RUN=ROOT+'/run'
OUT=ROOT+'/afteronly-collection-v1'
COMPLETION_SHA='3cc8edf271c52a3c44330530b811bfd46ae5399ab3026230e0b522ab24bf42e1'
RESULT_SHA='124342cc0b30fa2804e9a0f0c81286b307f467f5f8498fd3f539f7b488442049'
ARTIFACTS=tuple('EVIDENCE_PART_%02d.bin'%i for i in range(28))+('EVIDENCE_INDEX.json','RESULT.json','host-input-attestation.json','host-process-resources.json')
OTHER=('INTENT.json','CHILD_START.json','child.stdout','child.stderr','COMPLETION.json')
T0=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(15)
def need(ok,message):
    if not ok:raise ValueError(message)
def budget():need(time.process_time()<5 and time.monotonic()-T0<14,'finite collection budget')
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def ident(st):return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def read(path,cap):
    budget();fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,'bounded regular original')
        chunks=[];total=0
        while True:
            budget();b=os.read(fd,65536)
            if not b:break
            total+=len(b);need(total<=cap,'bounded bytes');chunks.append(b)
        need(total==before.st_size and ident(before)==ident(os.fstat(fd)),'same whole original')
        return b''.join(chunks)
    finally:os.close(fd)
def main():
    for path in (ROOT,RUN,RUN+'/artifacts'):need(stat.S_ISDIR(os.lstat(path).st_mode),'ordinary source directories')
    completion_raw=read(RUN+'/COMPLETION.json',131072)
    need(hashlib.sha256(completion_raw).hexdigest()==COMPLETION_SHA,'actual completed owner identity')
    completion=json.loads(completion_raw)
    need(completion['analysis_completed'] and completion['child_exit_code']==0 and not completion['timed_out'] and not completion['interrupted'],'retain actual successful run')
    need(len(completion['present_artifacts'])==32,'exact artifact count')
    expected={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in completion['present_artifacts']}
    need(set(expected)==set(ARTIFACTS) and expected['RESULT.json']['sha256']==RESULT_SHA,'exact declared artifact set')
    os.mkdir(OUT,0o700)
    archive_path=OUT+'/V97_ORIGINALS.zip'
    fd=os.open(archive_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    records=[];total=0
    with os.fdopen(fd,'wb') as file:
        with zipfile.ZipFile(file,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
            for name in ARTIFACTS+OTHER:
                rel=('artifacts/'+name) if name in ARTIFACTS else name
                raw=completion_raw if name=='COMPLETION.json' else read(RUN+'/'+rel,4194304)
                info=pin(raw)
                if name in expected:need(info==expected[name],'owner artifact bytes')
                total+=len(raw);need(total<=16777216,'fixed original-byte aggregate')
                archive.writestr(rel,raw);records.append({'name':rel,**info});budget()
            need(len(records)==37,'all 32 artifacts and five owner files')
            index={'schema':'v97-after-only-original-byte-archive-v1','files':records,'original_bytes':total,'original_count':37,'actual_completion_sha256':COMPLETION_SHA,'analysis_replayed':False,'new_solver_model_feature_entropy_calls':0,'archive_member_names_are_fixed':True}
            index_raw=(json.dumps(index,sort_keys=True,indent=2)+'\n').encode()
            archive.writestr('ORIGINAL_FILE_INDEX.json',index_raw)
        file.flush();os.fsync(file.fileno())
    archive_raw=read(archive_path,33554432);budget()
    receipt={'schema':'v97-after-only-archive-receipt-v1','archive_path':archive_path,'archive':pin(archive_raw),'index':pin(index_raw),'original_count':37,'archive_count':38,'original_bytes':total,'actual_completion_sha256':COMPLETION_SHA,'new_analysis_calls':0,'cpu_seconds':time.process_time(),'wall_seconds':time.monotonic()-T0}
    raw=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
    fd=os.open(OUT+'/ARCHIVE_RECEIPT.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:need(os.write(fd,raw)==len(raw),'complete receipt');os.fsync(fd)
    finally:os.close(fd)
    budget();print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__':main()
