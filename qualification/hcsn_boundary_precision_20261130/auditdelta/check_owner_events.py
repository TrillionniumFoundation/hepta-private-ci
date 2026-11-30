"""Exercise Mac kernel callbacks against a disposable writer, including genuine child exit."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import final_watch as target

CHILD = '''import hashlib,json,sys,time
from pathlib import Path
root=Path(sys.argv[0]).parent
(root/'ready').write_text('bound')
while not (root/'begin').is_file():time.sleep(.01)
time.sleep(.6)
folder=root/'rounds/0001'; work=folder/'work'; work.mkdir(parents=True)
report=folder/'conclusion.md'; report.write_text('a synthetic held record '*8)
digest=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
e={}
for n in ['one','two']:
    dest=work/n;dest.write_text(n);e[n]=digest(dest)
row={'round':1,'accepted':True,'elapsed_seconds':SYNTHETIC_SECONDS,'exit_code':0,'summary_sha256':digest(report),'evidence':e}
with (root/'session-index.jsonl').open('a') as f:f.write(json.dumps(row)+'\\n')
time.sleep(.35)
'''

def main():
    for duration,outcome in [(73000.,'target_verified'),(42.,'owner_stopped_before_target')]:
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'rounds').mkdir()
            (root/'session-index.jsonl').touch()
            s=root/'supervise.py';s.write_text(CHILD.replace('SYNTHETIC_SECONDS',str(duration)))
            target.OWNER_SHA=hashlib.sha256(s.read_bytes()).hexdigest()
            with subprocess.Popen([sys.executable,'-u',str(s)]) as child:
                reaper=threading.Thread(target=child.wait,daemon=True);reaper.start()
                limit=time.monotonic()+10
                while not (root/'ready').exists():
                    if time.monotonic()>limit:raise RuntimeError('fixture did not start')
                    time.sleep(.02)
                (root/'begin').touch()
                stream=io.StringIO()
                with contextlib.redirect_stdout(stream):
                    status=target.watch(root,child.pid)
                events=[json.loads(row) for row in stream.getvalue().splitlines()]
                assert events[-1]['event']==outcome and status==int(duration<72900)
                assert events[-1]['receipt']['indexed_evidence_files_verified']==2
                print(json.dumps(dict(synthetic=True,target_seconds=duration,actual_events=[e['event'] for e in events],
                                      status=status,verified_files=2),sort_keys=True))
if __name__=='__main__':main()
