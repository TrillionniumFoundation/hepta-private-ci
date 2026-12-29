"""Reconstruct the audit from a local, complete Git object database; no network or source execution."""
import hashlib,json,os,subprocess,sys,tarfile,tempfile,io
from pathlib import Path
from scan import PIN,EXPECTED
from augment import MID,need
from appended import PREVIOUS,LISTING,PIN as FINAL

HERE=Path(__file__).resolve().parent
ENV={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0','GIT_NO_REPLACE_OBJECTS':'1'}


def listing(repo,rev,digest):
    payload=subprocess.check_output(['git','-C',repo,'ls-tree','-r','-z','-l',rev],env=ENV)
    rows={}
    for row in payload.split(b'\0')[:-1]:
        info,rel=row.split(b'\t',1)
        mode,kind,oid,size=info.split()
        name=rel.decode()
        need(kind==b'blob' and mode in (b'100644',b'100755',b'120000'),'entry')
        need(name not in rows and not name.startswith('/') and not set(name.split('/'))&{'..','.',''},'name')
        rows[name]=(oid.decode(),int(size))
    material=''.join(sorted('%s\t%d\t%s\n'%(h,n,p) for p,(h,n) in rows.items())).encode()
    need(hashlib.sha256(material).hexdigest()==digest,rev)
    return rows


def get(proc,pair):
    h,n=pair
    proc.stdin.write((h+'\n').encode())
    proc.stdin.flush()
    need(proc.stdout.readline()==('%s blob %d\n'%(h,n)).encode(),'object header')
    obj=proc.stdout.read(n)
    need(len(obj)==n and proc.stdout.read(1)==b'\n','blob read')
    need(hashlib.sha1(b'blob %d\0'%n+obj).hexdigest()==h,'object id')
    return obj


def main(repo):
    base=listing(repo,PIN,EXPECTED)
    listing(repo,'9198f5afa9c35bb820e5c515b35ebae1a8277c2a',MID)
    latest=listing(repo,'05a9d85ead43c310a1b8d1a94fd62494fc23fa22',PREVIOUS)
    newest=listing(repo,FINAL,LISTING)
    with tempfile.TemporaryDirectory() as td:
        td=Path(td)
        ar=td/'base.tar.gz'
        inc=td/'delta'
        extra=td/'append'
        extra.mkdir()
        with subprocess.Popen(['git','-C',repo,'cat-file','--batch'],stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,env=ENV) as proc:
            with tarfile.open(ar,'w:gz',compresslevel=1) as f:
                for p,pair in base.items():
                    b=get(proc,pair)
                    entry=tarfile.TarInfo(PIN+'/'+p)
                    entry.size=len(b)
                    f.addfile(entry,io.BytesIO(b))
            for p,h,status in json.loads((HERE/'DELTA.json').read_bytes())['files']:
                need(latest[p][0]==h,'new blob')
                dest=inc/p
                dest.parent.mkdir(exist_ok=True,parents=True)
                dest.write_bytes(get(proc,latest[p]))
            for p,(h,n) in json.loads((HERE/'APPEND.json').read_bytes()).items():
                need(newest[p]==(h,n),'append')
                if not (extra/h).exists():(extra/h).write_bytes(get(proc,(h,n)))
            proc.stdin.close()
            need(proc.wait()==0,'cat-file')
        for script,tail in [('complete.py',[]),('appended.py',[extra])]:
            subprocess.run([sys.executable,'-B',HERE/script,ar,inc,td/'unused',*tail],check=True,env=ENV)


if __name__=='__main__':main(sys.argv[1])
