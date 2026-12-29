"""Offline copy of the measured diagnostic's signedcheck cache into a fresh tree."""
from pathlib import Path
from hashlib import file_digest,sha256
import json,os,re,shutil,stat,subprocess,sys
PRIOR='2dc22900727997967d89dcae010c09b70a6dfd0b'
TRIAL='89f17073951b94ff7b273f1cb852a0330def2a50'
PUBLIC='ab87d5f02570dba8c1ce3901ff7e3648a93699dc'
PIN='9b6caa6726d8335c621ea49f60c47e9c59088420afba40499a7a170b28d5971f'
PROFILE='1bf3ebfa7c3323155d36c8c6f4f58c8c2175e18cc593f4467a92a4b95ddf4af4'
CLI='ed80fc87de20fc8e228a1907d179559ada7d628235fe7a988dedd31d3b1e1e13'
UNIT='849a37dcf9c9d6959d3f16bde9325ef66290d8f8a0641f520f66e51ae889a503'
ARCHIVE='bf378a2a978b7df2b8a38e974e83b3b208112dee8e96cb411b4423e1d1f08b50'
CLI_LOG='b3f60f8b6889b211cacb02cb2823c46642f897d571710ef8eb738735e8150e43'
BUILD='trial130Build/signedcheck'
FREE=12*(1<<30)
def check(ok,why):
    if not ok: raise ValueError(why)
def file_sha(path):
    check(path.resolve()==path and path.is_file(),'file path')
    with path.open('rb') as f:return file_digest(f,'sha256').hexdigest()
def digest(obj):
    return sha256(json.dumps(obj,separators=(',',':'),sort_keys=True).encode()).hexdigest()
def tree(root,expected):
    env=dict(PATH='/usr/bin:/bin',GIT_OPTIONAL_LOCKS='0',GIT_CONFIG_NOSYSTEM='1',
             GIT_CONFIG_GLOBAL='/dev/null',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file')
    def git(*args):
        return subprocess.check_output(['git','-C',root,*args],env=env,stdin=subprocess.DEVNULL)
    check(git('rev-parse','refs/isolated/public-tree').decode().strip()==PUBLIC,'public')
    files=git('ls-tree','-rz','--full-tree',expected)
    index=git('ls-files','-s','-z','--','codex-rs')
    def convert(x):
        desc,name=x.split(b'\t',1)
        mode,blob,oid=desc.split()
        check(blob==b'blob','blob type')
        return mode+b' '+oid+b' 0\tcodex-rs/'+name+b'\x00'
    check(index==b''.join(convert(x) for x in files.split(b'\x00') if x),'staged tree')
    check(not git('diff','--no-ext-diff','--no-textconv','--name-only','--','codex-rs'),'checkout')
    check(file_sha(root/'.cargo/config.toml')==PROFILE,'signedcheck profile')
    return expected
def snapshot(root):
    target=root/BUILD
    pin=root/'protocol/pin130.json'
    check(file_sha(pin)==PIN and file_sha(root/'protocol-only.zip')==ARCHIVE,'unsealed')
    record=json.loads(pin.read_bytes())
    check(record['revision']==tree(root,PRIOR) and record['profile']==PROFILE,'old revision')
    check(file_sha(target/'codex')==record['cli']==CLI,'old CLI')
    check(file_sha(target/'deps'/record['program'])==record['unit']==UNIT,'old unit')
    for name,expected in record['scripts'].items():
        check(file_sha(root/'protocol'/name)==expected,'source')
    check(len(record['inventory'])==25,'binary count')
    for name,expected in record['inventory'].values():
        check(file_sha(target/'deps'/name)==expected,'test')
    logs={p.name:file_sha(p) for p in sorted((root/'isolated_logs').iterdir()) if p.is_file()}
    check(logs.get('cli_a.log')==CLI_LOG and logs.get('suite_b.log')==record['log']
          and logs.get('suite_b.xml')==record['junit'],'log')
    return dict(revision=PRIOR,profile=PROFILE,cli=CLI,program=UNIT,pin=PIN,
                binaries=25,inventory_sha=digest(record['inventory']),archive=ARCHIVE,
                log_count=len(logs),logs_sha=digest(logs)),record
def product_list(src):
    device=src.stat().st_dev
    sizes={}
    unique={}
    links=[]
    for root,dirs,files in os.walk(src,followlinks=False):
        for name in dirs+files:
            p=Path(root)/name
            key=p.relative_to(src).as_posix()
            st=p.lstat()
            check(st.st_dev==device,'device boundary')
            if stat.S_ISLNK(st.st_mode):
                check(p.resolve().is_relative_to(src),'external symlink')
                links.append(key)
            elif stat.S_ISREG(st.st_mode):
                sizes[key]=st.st_size
                unique[st.st_ino]=max(st.st_blocks*512,st.st_size)
            else:check(stat.S_ISDIR(st.st_mode),'special file')
    return sizes,unique,links
def replicate(old,new,record):
    src=old/BUILD
    dst=new/BUILD
    check(src.resolve()==src and dst.parent.resolve()==dst.parent and src.is_dir(),'canonical cache')
    check(not dst.exists() and not dst.is_symlink(),'cache already used')
    check(src.stat().st_dev==new.stat().st_dev,'device')
    sizes,unique,links=product_list(src)
    free=shutil.disk_usage(new).free
    check(free>FREE+sum(unique.values())+(1<<29),'insufficient free space')
    dst.parent.mkdir(mode=0o700,exist_ok=True)
    subprocess.run(['/usr/bin/cp','-a','--reflink=auto','--',src,dst],check=True,stdin=subprocess.DEVNULL)
    for key in links:
        newlink=dst/key
        if not newlink.resolve().is_relative_to(dst):
            check(newlink.is_symlink() and newlink.resolve().is_relative_to(src),'copy link')
            local=dst/newlink.resolve().relative_to(src)
            newlink.unlink()
            newlink.symlink_to(os.path.relpath(local,newlink.parent))
    copied,ids,ls=product_list(dst)
    check(sizes==copied and not set(unique)&set(ids) and sorted(links)==sorted(ls),'copy or shared inode')
    # Keep all prior libtests outside the search path, even if cargo changes their hashes.
    quarantine=new/'previous-binaries'
    quarantine.mkdir(mode=0o700)
    names={name for name,_ in record['inventory'].values()}
    names.update(p.name for p in (dst/'deps').glob('codex_hepta_agentd-????????????????')
                 if re.fullmatch('codex_hepta_agentd-[a-f0-9]{16}',p.name))
    for name in sorted(names):
        p=dst/'deps'/name
        check(p.resolve()==p and p.is_file(),'unstaged prior test')
        p.rename(quarantine/name)
    for name,expected in record['inventory'].values():
        check(file_sha(quarantine/name)==expected,'copied test')
    check(file_sha(dst/'codex')==CLI,'copied CLI')
    after=shutil.disk_usage(new).free
    check(after>FREE,'reserve violated')
    return dict(same_device=True,shared_files=0,distinct_files=len(unique),
                symlinks=len(links),entries=len(sizes),quarantined=len(names),size_bound=sum(unique.values()),
                free_before=free,free_after=after)
def main(op,source,dest):
    os.umask(0o077)
    old,new=Path(source).absolute(),Path(dest).absolute()
    check(old==old.resolve() and new==new.resolve() and old.is_dir() and new.is_dir()
          and not old.is_relative_to(new) and not new.is_relative_to(old),'separate roots')
    check(op in ('copy','verify','check'),'operation')
    previous,record=snapshot(old)
    receipt=new/'cache-check.json'
    check(tree(new,TRIAL)==TRIAL,'current tree')
    if op=='check':return dict(source=previous,candidate=TRIAL)
    if op=='copy':
        check(not receipt.exists() and not receipt.is_symlink(),'duplicate receipt')
        result=replicate(old,new,record)
        check(snapshot(old)[0]==previous and tree(new,TRIAL)==TRIAL,'source drift')
        with receipt.open('x') as f:
            json.dump(dict(source=previous,candidate=TRIAL,copy=result),f,sort_keys=True)
    sealed=json.loads(receipt.read_bytes())
    check(sealed['source']==previous and sealed['candidate']==TRIAL,'prior drift')
    return dict(phase=op,old_verified=True,cache_receipt=file_sha(receipt),**sealed)
if __name__=='__main__':
    print(json.dumps(main(*sys.argv[1:]),sort_keys=True))
