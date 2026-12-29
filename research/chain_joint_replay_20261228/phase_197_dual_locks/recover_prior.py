"""Construct a bounded reversible line delta for the two recorded main-tree lock blobs."""
from pathlib import Path
import subprocess as sp,hashlib,difflib,json,sys,time,zlib,re,base64,os
D=Path(__file__).resolve().parent
OLD={'MODULE.bazel.lock':'f936f3864e540dd8e6b80fe80274bfd77b31a08a','codex-rs/Cargo.lock':'f6e76802cbc4c30923a7324a28086d9860588155'}
def need(ok,k):
    if not ok:raise ValueError(k)
def sha(b):return hashlib.sha256(b).hexdigest()
def encode(x):return base64.b64encode(x).decode()
def run():
    need(os.nice(0)>=12 and D.name=='research-pass','scoped reading')
    before=time.strftime('%FT%TZ',time.gmtime())
    donor=D.parents[1]/'step151-main/joint';d=D.parent/'strict883'
    facts=json.loads((d/'inputs.json').read_bytes());observed={}
    for name,h in OLD.items():
        prior=sp.check_output(['git','--no-optional-locks','cat-file','blob',h],cwd=donor,timeout=30,
            env=dict(os.environ,GIT_ALLOW_PROTOCOL='file',GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0'))
        need(hashlib.sha1(b'blob '+str(len(prior)).encode()+b'\0'+prior).hexdigest()==h,'prior')
        need(not re.search(rb'/(?:home|Users)/|(?i:authorization:|[?&](?:token|key|access_token)=|https?://[^/\s"]+@)',prior),'bounded text')
        current=(d/'src'/name).read_bytes()
        need(sha(current)==facts['locks'][name],'current')
        a=current.splitlines(keepends=True);b=prior.splitlines(keepends=True)
        edits=[];restored=[]
        for tag,i,j,k,l in difflib.SequenceMatcher(None,a,b,autojunk=True).get_opcodes():
            if tag=='equal':
                edits.append([i,j]);restored.extend(a[i:j])
            elif k!=l:
                chunk=b''.join(b[k:l]);edits.append(encode(chunk));restored.append(chunk)
        need(b''.join(restored)==prior,'recovery')
        observed[name]=dict(sha256=sha(prior),bytes=len(prior),blob=h,input=sha(current),edits=edits)
    payload=dict(start=before,end=time.strftime('%FT%TZ',time.gmtime()),program=sha(Path(__file__).read_bytes()),files=observed)
    raw=(json.dumps(payload,sort_keys=True,separators=(',',':'))+'\n').encode()
    with (D/'recovered-locks.json').open('xb')as f:f.write(raw)
    print('PREVIOUS',sha(raw),encode(zlib.compress(raw,9)))
if __name__=='__main__':run()
