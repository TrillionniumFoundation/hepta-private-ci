"""Replay recovered bytes with Python and Git. Temporary output only."""
from pathlib import Path
import hashlib,json,sys,subprocess as sp,tempfile
D=Path(__file__).resolve().parent
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def digest(body):return hashlib.sha256(body).hexdigest()
def validate():
    expected=(D/'report.json').read_bytes();doc=json.loads(expected)
    signatures={}
    with tempfile.TemporaryDirectory()as tmp:
        for opt in ['-IB','-IBO']:
            root=Path(tmp)/opt.lstrip('-')
            output=sp.run([sys.executable,opt,'recover.py','--extract',str(root)],cwd=D,capture_output=True,timeout=40)
            need(output.returncode==0 and not output.stderr and output.stdout==expected,('recovery',opt,output.stderr[-300:]))
            seen={}
            for sub,key in [('main','prior_main_locks'),('candidate','locks')]:
                for name,row in doc[key].items():
                    body=(root/sub/name).read_bytes()
                    blob=sp.check_output(['git','hash-object','--stdin'],input=body,cwd=tmp,timeout=10).decode().strip()
                    need(blob==row['git_blob']and digest(body)==row['sha256']and len(body)==row['bytes'],'file content')
                    seen[(sub,name)]=blob
            need(len(seen)==4 and len(set(seen.values()))==4 and (not signatures or signatures==seen),'four independent restored files')
            signatures=seen
    print('validated 4 lockfiles x 2 Python modes and Git hash-object, 1319 external fact keys, no builds')
if __name__=='__main__':validate()
