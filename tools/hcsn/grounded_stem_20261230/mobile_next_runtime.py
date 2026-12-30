"""Pinned Java runtime, local JVM channels only. The downloader is a separate setup step."""
import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

HERE=Path(__file__).resolve().parent
ALLOWED=('https://repo.maven.apache.org/maven2/','https://dl.google.com/dl/android/maven2/')


def check(ok,message):
    if not ok:
        raise ValueError(message)


def deps(folder,fetch=False):
    rows=json.loads((HERE/'mobile_next_jars.json').read_bytes())
    check(len(rows)==35 and sum(n for u,h,n in rows)==174646854,'dependency inventory')
    folder=folder.resolve()
    if fetch:
        folder.mkdir(exist_ok=True,mode=0o700)
    jars=[]
    for url,pin,size in rows:
        check(url.startswith(ALLOWED),'dependency source')
        site=folder/url.split('/')[-1]
        if fetch and not site.exists():
            with urllib.request.urlopen(url,timeout=120) as res:
                check(res.geturl().startswith(ALLOWED),'foreign redirect')
                data=res.read(size+1)
            check(len(data)==size and hashlib.sha256(data).hexdigest()==pin,'download bytes')
            with site.open('xb') as dst:
                dst.write(data)
        with site.open('rb') as f:
            check(site.stat().st_size==size and hashlib.file_digest(f,'sha256').hexdigest()==pin,'jar bytes')
        if site.suffix=='.aar':
            with zipfile.ZipFile(site) as z:
                data=z.read('classes.jar')
            site=site.with_suffix('.aar.jar')
            if fetch and not site.exists():
                with site.open('xb') as dst:
                    dst.write(data)
            check(site.read_bytes()==data,'aar extraction')
        check(site.suffix=='.jar' and not site.is_symlink(),'jar file')
        jars.append(str(site))
    return os.pathsep.join(jars)


def offline():
    class Cmp(c.Structure):
        _fields_=[('arg',c.c_uint),('op',c.c_int),('a',c.c_uint64),('b',c.c_uint64)]
    sec=c.CDLL('libseccomp.so.2')
    sec.seccomp_init.restype=c.c_void_p
    ctx=c.c_void_p(sec.seccomp_init(c.c_uint32(0x7fff0000)))
    num=sec.seccomp_syscall_resolve_name(b'socket')
    rule=Cmp(0,1,socket.AF_UNIX,0)
    check(ctx and num>=0 and sec.seccomp_rule_add_array(ctx,0x50001,num,1,c.byref(rule))==0 and
          sec.seccomp_load(ctx)==0,'offline isolation')
    sec.seccomp_release(ctx)


def clean(folder):
    return dict(HOME=str(folder),TMPDIR=str(folder),LANG='C.UTF-8',PATH='/usr/bin:/bin')


def compile_ui(folder,cp):
    folder=folder.resolve()
    check(folder.name.startswith('mobile-next-') and folder.stat().st_mode&0o777==0o700,'private workspace')
    (folder/'owned.fixture').touch(exist_ok=False)
    cmd=['/usr/bin/javac','-J-Xmx384m','-J-XX:TieredStopAtLevel=1','-J-XX:+UseSerialGC','-J-XX:ActiveProcessorCount=2','-J-Duser.home='+str(folder),
         '-J-Djava.io.tmpdir='+str(folder),'--release','17','-proc:none','-cp',cp,
         '-d',str(folder),str(HERE/'mobile_next_ui.java')]
    subprocess.run(cmd,cwd=folder,check=True,env=clean(folder),timeout=150)


def launch(folder,role,repo,cp):
    profile=(folder/role).resolve()
    profile.mkdir(mode=0o700)
    cmd=['/usr/bin/java','-Xmx650m','-XX:TieredStopAtLevel=1','-XX:+UseSerialGC','-XX:ActiveProcessorCount=2','-Dfile.encoding=UTF-8',
         '-Djava.awt.headless=true','-Djava.io.tmpdir='+str(profile),'-Duser.home='+str(profile),
         '-Drobolectric.offline=true','-Drobolectric.dependency.dir='+str(repo.resolve()),
         '-Drobolectric.usePreinstrumentedJars=false','-cp',str(folder.resolve())+os.pathsep+cp,
         'org.junit.runner.JUnitCore','mobile_next_ui']
    return subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                            cwd=folder,env=clean(profile),bufsize=0)


if __name__=='__main__':
    if sys.argv[1]=='fetch':
        deps(Path(sys.argv[2]),True)
    else:
        check(sys.argv[1]=='probe','fetch or probe')
        offline()
        repo=Path(sys.argv[2])
        cp=deps(repo)
        with tempfile.TemporaryDirectory(prefix='mobile-next-') as d:
            folder=Path(d)
            compile_ui(folder,cp)
            site=folder/'stock00.tsv'
            site.write_bytes(b''.join((label+'\t20\t8\t0\n').encode() for label in
                                     ('West','South','North','East','Ocean','Hill')))
            before=site.read_bytes()
            proc=launch(folder,'probe',repo,cp)
            print('Starting JVM',flush=True)
            result=proc.communicate(b'open 00\nenter 3 100\ntap 6\nclose\nopen 00\ntap 7\nclose\nopen 00\nclose\nquit\n',
                                    timeout=380)[0]
            if proc.returncode!=0:
                print(result.decode(errors='replace')[-2700:])
            check(proc.returncode==0 and result.count(b'MOBILE written 1')==2 and
                  site.read_bytes()==before and b'OK (1 test)' in result,'runtime probe')
            print('Android edit-save-reopen-undo probe passed')
