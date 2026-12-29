"""Optional local-only transport check. Never send application data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import sys
import socket
import json
import subprocess

def no_host_config():
    for fixed in ('/etc/codex','/tmp/.codex','/.codex','/tmp/.git','/.git'):
        try:os.lstat(fixed)
        except FileNotFoundError:continue
        except OSError:return False
        return False
    return True

def new_port():
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1',0))
        return s.getsockname()[1]

def check(script):
    if not no_host_config():return dict(exit=89,ready=False)
    with TemporaryDirectory(dir='/tmp',prefix='') as temp:
        env=dict(HOME=temp,TMPDIR=temp,INT02_LOOPBACK_PORT=str(new_port()),PATH='/usr/bin:/bin')
        p=subprocess.run([sys.executable,'-I','-B','-c',script],env=env,cwd=temp,
                         stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
    return dict(exit=p.returncode,ready=p.returncode==0)

if __name__=='__main__':
    guard=Path(__file__).with_name('guard.in').read_text()
    print(json.dumps(check(guard),sort_keys=True))
