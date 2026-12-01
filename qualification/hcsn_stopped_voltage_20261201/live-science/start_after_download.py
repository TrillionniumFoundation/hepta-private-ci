"""Arm the scientist on the actual macOS downloader process exit, after local tests."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import select
import subprocess
import time
from urllib.request import urlopen

def ready():
    response=json.load(urlopen('http://127.0.0.1:11434/api/tags',timeout=10))
    return any(x['name']=='qwen3:14b' and x['digest'].removeprefix('sha256:').startswith('bdbd181c33f2')
               for x in response.get('models',[]))

def main(root,pid,release):
    root=root.resolve()
    if hashlib.sha256((root/'source-release.zip').read_bytes()).hexdigest()!=release:
        raise ValueError('Different research source package')
    tests=(root/'native_qa.log').read_text()
    if 'Ran 23 tests' not in tests or not tests.rstrip().endswith('OK'):
        raise ValueError('Research preflight did not pass')
    if not ready():
        process=subprocess.run(['/bin/ps','-p',str(pid),'-o','command='],capture_output=True,text=True)
        if 'ollama pull qwen3:14b' not in process.stdout:
            if not ready():raise ValueError("Expected exact public model downloader is not running")
        else:
            with closing(select.kqueue()) as queue:
                event=select.kevent(pid,filter=select.KQ_FILTER_PROC,flags=select.KQ_EV_ADD|select.KQ_EV_ONESHOT,
                    fflags=select.KQ_NOTE_EXIT)
                try:queue.control([event],0,0)
                except ProcessLookupError:
                    if not ready():raise
                if not ready():
                    status=dict(state='waiting_for_original_model_download_exit',time=time.time(),downloader_pid=pid,
                         armed_pid=os.getpid(),release_sha256=release,credited_seconds=0)
                    (root/'download_gate.json').write_text(json.dumps(status))
                    print(json.dumps(status),flush=True)
                    queue.control([],1,None)
    if not ready():raise RuntimeError('Downloader ended without registering the exact official model')
    print('Exact model registered. Starting continuous hypotheses, experiments and review.',flush=True)
    os.chdir(root)
    os.execv('/opt/homebrew/bin/python3',['/opt/homebrew/bin/python3',str(root/'scientist.py'),str(root)])

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('pid',type=int);p.add_argument('release')
    args=p.parse_args();main(args.root,args.pid,args.release)
