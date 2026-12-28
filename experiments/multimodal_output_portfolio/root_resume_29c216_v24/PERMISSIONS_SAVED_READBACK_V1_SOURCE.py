"""Independent saved permission recovery verification; no model evaluation."""
from pathlib import Path
import argparse,hashlib,json,os,resource,signal,sys,time,zipfile
ROOT=Path('/home/qian-qi/work/ndu-joint-raw-gain-29c21622-v1r1')
SCRIPT=Path(str(ROOT)+'.PERMISSIONS_SAVED_READBACK_V1.py')
Q=ROOT/'source_qualification_once_v1r1_readonly_v1'
P=ROOT/'source_permissions_once_v1r1_v1'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(path,expected):
    assert path.is_file() and not path.is_symlink() and path.stat().st_nlink==1
    b=path.read_bytes();assert pin(b)==expected;return b
def main():
    p=argparse.ArgumentParser();p.add_argument('--expected-git-blob',required=True);args=p.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(90,110))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
    def expired(*unused):os._exit(124)
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(120)
    start=time.monotonic();source=SCRIPT.read_bytes()
    assert Path(__file__)==SCRIPT and hashlib.sha1(b'blob '+str(len(source)).encode()+bytes([0])+source).hexdigest()==args.expected_git_blob
    qr=read(Q/'RECEIPT.json',{'bytes':2757,'sha256':'d50a03a938fd75d1e08c4ddd977dd977cbf93ef1d3b15f04c62acddeaf0953c5'})
    pr=read(P/'RECEIPT.json',{'bytes':3044,'sha256':'75d210fdebb3856f9dbefa6cfcd04d9022405a88d5905093bd992488afcf643d'})
    receipts=[json.loads(qr),json.loads(pr)];archives=[];loaded=[]
    for directory,receipt in zip([Q,P],receipts):
        assert receipt['passed'] and receipt['closing_errors']==[] and receipt['original_install_exit_code']==124
        assert receipt['original_install_success_claimed'] is False and receipt['scientific_start_authorized'] is False
        arc=receipt['archive'];assert arc['path']==str(directory/'QUALIFICATION.original.zip')
        raw=read(Path(arc['path']),{k:arc[k] for k in ['bytes','sha256']})
        full={}
        with zipfile.ZipFile(Path(arc['path'])) as z:
            assert len(z.namelist())==len(set(z.namelist())) and z.namelist()==sorted(receipt['members'])
            for n,identity in receipt['members'].items():
                b=z.read(n);assert pin(b)==identity;full[n]=b
            assert z.testzip() is None
        archives.append({'archive':arc,'members':len(full),'all_members_SHA_CRC_EOF':True});loaded.append(full)
    qfull,pfull=loaded;qualified=json.loads(qfull['SOURCE_AFTER.json'])
    before=json.loads(pfull['SOURCE_BEFORE.json']);after=json.loads(pfull['SOURCE_AFTER.json'])
    assert before==qualified and before['members']==after['members']==241
    assert before['directories']==after['directories'] and set(before['files'])==set(after['files'])
    qresult=json.loads(qfull['RESULT.json']);result=json.loads(pfull['RESULT.json'])
    assert qresult['passed'] and qresult['AST_returns']==116 and qresult['warning_count']==0
    assert result['passed'] and result['permission_operations_completed']==197 and result['permission_seal_0444_complete']
    assert result['source_content_writes']==result['source_files_replaced_or_deleted']==result['source_directory_mutations']==0
    targets=sorted(n for n,v in before['files'].items() if v['stat']['mode']==0o600);assert len(targets)==197
    keep=('dev','ino','bytes','mtime_ns','uid','gid','nlink')
    for name,old in before['files'].items():
        new=after['files'][name];assert old['identity']==new['identity'] and new['stat']['mode']==0o444
        assert all(old['stat'][k]==new['stat'][k] for k in keep)
        if name not in targets:assert old==new
    plan=json.loads(pfull['PERMISSION_PLAN.json']);ops=json.loads(pfull['OPERATIONS.json'])
    assert plan['selected_count']==197 and [x['name'] for x in plan['targets']]==targets and len(ops)==394
    assert plan['qualification_receipt_sha256']==pin(qr)['sha256']
    for i,name in enumerate(targets):
        a,b=ops[2*i:2*i+2];assert a['ordinal']==b['ordinal']==i and a['name']==b['name']==name
        assert a['kind']=='request' and b['kind']=='return' and b['fd_fsync_returned']
        assert a['identity']==b['identity']==before['files'][name]['identity']
        assert a['stat']==before['files'][name]['stat'] and b['stat']==after['files'][name]['stat']
    qops=json.loads(qfull['OPERATIONS.json']);py=sorted(n for n in before['files'] if n.endswith('.py'))
    assert len(py)==116 and len(qops)==232
    for i,name in enumerate(py):
        a,b=qops[2*i:2*i+2];assert a['name']==b['name']==name and a['ordinal']==b['ordinal']==i
        assert a['kind']=='request' and b['kind']=='return' and b['warnings']==[] and b['executed_or_imported'] is False
        assert a['identity']==b['identity']==qualified['files'][name]['identity']
    output={'passed':True,'source_control_sha256':pin(source)['sha256'],'source_control_git_blob':args.expected_git_blob,
        'scope':'independent full saved source qualification and permissions transition readback; current-host preflight remains separate','complete_source_files':241,'AST_request_return_pairs':116,'permission_request_return_pairs':197,
        'final_readonly_files':241,'unchanged_original_readonly_files':44,'source_bytes_inode_owner_nlink_mtime_unchanged':True,
        'source_directories_unchanged':True,'archives':archives,'old_installer_exit_code':124,
        'old_installer_success_claimed':False,'scientific_calls':0,'wall_seconds':time.monotonic()-start}
    b=(json.dumps(output,sort_keys=True,indent=2)+chr(10)).encode();dest=ROOT/'SOURCE_PERMISSIONS_ROOT_READBACK_v1.json'
    with dest.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd);assert dest.read_bytes()==b
    print(json.dumps({'passed':True,'result':{'path':str(dest),**pin(b)},'scientific_calls':0}),flush=True);os._exit(0)
if __name__=='__main__':main()
