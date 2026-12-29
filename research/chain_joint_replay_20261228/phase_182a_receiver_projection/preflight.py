"""Create a private reflink-or-copy fixture. Keep the previous tree and target read-only."""
from pathlib import Path
import sys,subprocess as sp,time,json,base64,zlib,os,shutil
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from pair import index,meta,need,dump,sha,CASE,CFG,LOCK,gate
import witness
R=D.parents[1];W=D.parent;ORIG=R/'step165-order';S=D/'source';T=D/'artifacts'
IDENTITY='d24e368386b7adad3c1a445a640aa65316685761'
TEST='trnm_pon_node-171a6ff15b9604cf'
OLD='0c21a28236fc5aefbade06c1220f69a88037231f356999655ec6581d9c969d97'
def utc():return time.strftime('%FT%TZ',time.gmtime())
def fileinfo(p):return dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes()))
def write(name,b):
    p=D/name
    if p.exists():need(p.read_bytes()==b,'existing '+name)
    else:
        with p.open('xb')as f:f.write(b)
def emit(name,key):
    b=(D/name).read_bytes()
    print(key,sha(b),base64.b64encode(zlib.compress(b,9)).decode(),flush=True)
def setup():
    need(D.name=='order-grid'and W.name=='step125-bz-clock','dedicated replay')
    os.environ.update(CARGO_HOME=str(D/'cargo'),CARGO_TARGET_DIR=str(T),CARGO_NET_OFFLINE='true',
        PYTHONDONTWRITEBYTECODE='1',RUSTUP_OFFLINE='1',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file',
        GIT_OPTIONAL_LOCKS='0',CARGO_TERM_COLOR='never',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',
        CARGO_PROFILE_TEST_DEBUG='0',CARGO_BUILD_JOBS='1',TMPDIR=str(D/'tmp'),TMP=str(D/'tmp'),TEMP=str(D/'tmp'))
    need(os.nice(0)>=12,'low priority')
def check(p,initial=True):
    result,rows=index(p,True)
    need(result['index']==41916 and result['missing_evidence']==36222,'materialized scope')
    if initial:
        need(result['tree']==IDENTITY and rows[CASE][1]=='4cedd332746486be9c26a3b798cb4ce66d5ff461','prior tree')
    need(sha((p/LOCK).read_bytes())=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e','unchanged lock')
    need(sha((p/CFG).read_bytes())=='31f8d97b2f22efa969b597b175fb09e620b3d8dd0a041ce92868b5945b3fff90','unchanged qualification')
    return result,rows
def prepare():
    setup();t=utc();original,rows=check(ORIG/'source')
    space=shutil.disk_usage(D).free;need(space>85*2**30,'space at preflight')
    old=ORIG/'artifacts/debug/deps'/TEST
    need(fileinfo(old)['sha256']==OLD,'prior native test')
    need(not any(x.exists()for x in (S,T,D/'cargo',D/'tmp')),'clean start')
    print('COPY',t,original['tree'],space,flush=True)
    (D/'tmp').mkdir(mode=0o700)
    for src,dest in [(ORIG/'source',S),(ORIG/'artifacts',T),(W/'cargo',D/'cargo')]:
        sp.check_call(['cp','-a','--reflink=auto',str(src),str(dest)])
    need(all(not p.samefile(q)for p,q in [(S/CASE,ORIG/'source'/CASE),(T/'debug/deps'/TEST,old)]),'independent copies')
    for folder in (S,T,D/'cargo'):
        for p in folder.rglob('*'):
            if p.is_symlink():need(p.resolve().is_relative_to(folder),'self-contained symlinks in '+folder.name+' '+p.name)
    need(fileinfo(T/'debug/deps'/TEST)['sha256']==OLD,'copy digest')
    need(check(S)==(original,rows),'same source')
    need(not (S/'.git').is_symlink()and(S/'.git').is_dir(),'private git directory')
    tools={cmd:sp.check_output([cmd,'--version'],cwd=S).decode().strip()for cmd in ['rustc','cargo','rustfmt','cargo-clippy']}
    snapshot=witness.proof(rows,witness.paths({CASE,CFG,LOCK}))
    need(witness.root(snapshot,{})==IDENTITY,'collected parent')
    write('proof.json',dump(snapshot))
    record=dict(tree=original,collector=sha(Path(__file__).read_bytes()),start=t,done=utc(),nice=os.nice(0),jobs=1,
        binary=fileinfo(old),test=meta((S/CASE).read_bytes()),tools=tools,mode='independent src, cargo, artifacts',
        lock=meta((S/LOCK).read_bytes()),register=meta((S/CFG).read_bytes()),witness=sha(dump(snapshot)),
        begin_free=space,end_free=shutil.disk_usage(D).free)
    write('prep.json',dump(record));emit('prep.json','PREP')
if __name__=='__main__':prepare()
