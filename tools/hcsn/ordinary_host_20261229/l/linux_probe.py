"""Linux private-network fixture prerequisite only. No source, credentials or external traffic."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

# Only after proving both a different namespace and exclusive loopback.
CHECK=r'''
import fcntl,os,socket,struct,sys
if os.readlink('/proc/self/ns/net')==sys.argv[1]:raise SystemExit(91)
if socket.if_nameindex()!=[(1,'lo')]:raise SystemExit(92)
if os.stat('/').st_uid or os.stat('/tmp').st_uid:raise SystemExit(93)
try:
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        v=fcntl.ioctl(s,0x8913,struct.pack('16sH22x',b'lo',0))
        flags=struct.unpack('16sH22x',v)[1]
        fcntl.ioctl(s,0x8914,struct.pack('16sH22x',b'lo',flags|1))
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:s.bind(('127.0.0.1',0))
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as u:u.bind('probe.sock')
except OSError:raise SystemExit(94)
'''

def test():
    if sys.platform!='linux' or not Path('/proc/self/ns/net').exists():return dict(ready=False,reason='linux-network-namespace-required')
    if not shutil.which('unshare',path='/usr/bin:/bin'):return dict(ready=False,reason='unshare-not-installed')
    codes={}
    for name,options in [('network',['--net']),('user_and_network',['--user','--map-current-user','--net','--keep-caps'])]:
        with TemporaryDirectory(dir='/tmp',prefix='') as tmp:
            env=dict(HOME=tmp,TMPDIR=tmp,PATH='/usr/bin:/bin',LANG='C')
            r=subprocess.run(['unshare',*options,'--',sys.executable,'-I','-B','-c',CHECK,
                              os.readlink('/proc/self/ns/net')],env=env,cwd=tmp,stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
            codes[name]=r.returncode
            if r.returncode==0:break
    return dict(ready=0 in codes.values(),codes=codes)

if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(test(),sort_keys=True))
