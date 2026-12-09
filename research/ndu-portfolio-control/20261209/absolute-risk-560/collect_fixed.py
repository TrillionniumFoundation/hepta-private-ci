"""Publish the fixed whole-population readout and its source-weighted numerical audit."""
from pathlib import Path
from decimal import localcontext
import hashlib,io,json,os,tarfile,time,sys
from analyze import analyze
from bridge import go
def wait(files):
    for _ in range(1440):
        if all(x.is_file() for x in files):return
        time.sleep(5)
    raise TimeoutError('missing source terminations')
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def publish(p,v):
    q=p.with_suffix('.partial');q.write_text(json.dumps(v,indent=2)+'\n');q.replace(p)
def main(s):
    out=s/'fixed-final';out.mkdir(exist_ok=True)
    wait([s/f'shard-{i}/RESULT.json' for i in range(4)])
    if not (out/'RESULT.json').exists():
        with localcontext() as c:
            c.prec=80;publish(out/'RESULT.json',analyze(s))
    wait([s/f'independent-native-intervals/RESULT-{i}.json' for i in range(4)])
    if not (out/'PHYSICAL-BRIDGE.json').exists():
        with localcontext() as c:
            c.prec=85;go(s,out/'RESULT.json',out/'PHYSICAL-BRIDGE.partial');(out/'PHYSICAL-BRIDGE.partial').replace(out/'PHYSICAL-BRIDGE.json')
    files=[s/f for f in ('PLAN.json','absolute_science.py','runner.py','analyze.py','bridge.py','collect_fixed.py')]
    files.extend(out/f for f in ('RESULT.json','PHYSICAL-BRIDGE.json'))
    for i in range(4):
        files.extend([s/f'shard-{i}/RESULT.json',s/f'independent-native-intervals/RESULT-{i}.json'])
        files.extend(sorted((s/f'shard-{i}').glob('group-*.json')))
    assert len(set(files))==len(files)==576
    src=s/'independent-native-intervals/verify-0.py';files.append(src)
    arc=out/'ALL-560-ABSOLUTE-RISK-CLUSTERS.tar.xz'
    with tarfile.open(arc,'w:xz') as tf:
        for p in files:
            data=p.read_bytes();info=tarfile.TarInfo(p.relative_to(s).as_posix());info.size=len(data);tf.addfile(info,io.BytesIO(data))
    with tarfile.open(arc,'r:xz') as tf:
        assert len(tf.getmembers())==len(files)
        for f in files:assert tf.extractfile(f.relative_to(s).as_posix()).read()==f.read_bytes()
    data=arc.read_bytes();git=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    publish(out/'ARCHIVE.json',{'bytes':len(data),'sha256':digest(arc),'git_blob':git,'file':arc.name,'members':len(files)})
    print(digest(out/'RESULT.json'),digest(out/'PHYSICAL-BRIDGE.json'),digest(arc),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]))
