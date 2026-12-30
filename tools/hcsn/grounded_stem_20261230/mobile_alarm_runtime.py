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
    rows=json.loads((HERE/'mobile_alarm_jars.json').read_bytes())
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
    check(folder.name.startswith('mobile-alarm-') and folder.stat().st_mode&0o777==0o700,'private workspace')
    (folder/'owned.fixture').touch(exist_ok=False)
    cmd=['/usr/bin/javac','-J-Xmx384m','-J-XX:TieredStopAtLevel=1','-J-XX:+UseSerialGC','-J-XX:ActiveProcessorCount=2','-J-Duser.home='+str(folder),
         '-J-Djava.io.tmpdir='+str(folder),'--release','17','-proc:none','-cp',cp,
         '-d',str(folder),str(HERE/'mobile_alarm_ui.java')]
    subprocess.run(cmd,cwd=folder,check=True,env=clean(folder),timeout=150)


def launch(folder,role,repo,cp):
    profile=(folder/role).resolve()
    profile.mkdir(mode=0o700)
    cmd=['/usr/bin/java','-Xmx650m','-XX:TieredStopAtLevel=1','-XX:+UseSerialGC','-XX:ActiveProcessorCount=2','-Dfile.encoding=UTF-8',
         '-Djava.awt.headless=true','-Djava.io.tmpdir='+str(profile),'-Duser.home='+str(profile),
         '-Drobolectric.offline=true','-Drobolectric.dependency.dir='+str(repo.resolve()),
         '-Drobolectric.usePreinstrumentedJars=false','-cp',str(folder.resolve())+os.pathsep+cp,
         'org.junit.runner.JUnitCore','mobile_alarm_ui']
    return subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                            cwd=folder,env=clean(profile),bufsize=0)


import time
import select
from collections import Counter

class Worker:
    def __init__(self,folder,role,repo,cp):
        self.p=launch(folder,role,repo,cp)
        self.pending=b''
        self.lines=[]
        self.count=Counter()

    def reply(self,cmd=None,limit=120):
        if cmd:
            self.p.stdin.write((cmd+'\n').encode('ascii'))
            self.count[cmd.split()[0]]+=1
        deadline=time.monotonic()+limit
        while True:
            if b'\n' not in self.pending:
                timeout=deadline-time.monotonic()
                check(timeout>0 and select.select([self.p.stdout],[],[],timeout)[0],'JVM timeout')
                chunk=os.read(self.p.stdout.fileno(),8192)
                check(chunk,'JVM stopped')
                self.pending+=chunk
                check(len(self.pending)<65536,'large response')
                continue
            head,self.pending=self.pending.split(b'\n',1)
            if head.startswith(b'MOBILE '):
                return head[7:].decode('ascii')
            self.lines.append(head[:160])
            self.lines=self.lines[-8:]

    def end(self):
        try:
            data=self.p.communicate(b'quit\n',timeout=100)[0]
            check(self.p.returncode==0 and b'OK (1 test)' in data,'JUnit exit')
        finally:
            if self.p.poll() is None:
                self.p.kill()
                self.p.wait()



if __name__=='__main__':
    check(len(sys.argv)==3 and sys.argv[1]=='fetch','fetch DEPS')
    deps(Path(sys.argv[2]),True)
