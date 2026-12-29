"""Post-run read of Cargo dep-info for three selected libraries and the three historical harness names."""
from pathlib import Path
import hashlib,time,os,json,re,base64,zlib
D=Path(__file__).resolve().parent
NAMES={
    'agentd':['2195a5436e72b067','2f4868a66b77acdf','fec25b63bd9e050c'],
    'bellman_operator':['ba789037535c416c','a1b552e10e46d316','f8fe32eb72da15f7'],
    'ndu':['ce1b703d94e1615c','54b330b7b48308e4','cd4dbdfe9a25f1fa']}
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,k):
    if not ok:raise ValueError(k)
def stamp(t):return time.strftime('%FT%TZ',time.gmtime(t))
def pack(raw):return base64.b64encode(zlib.compress(raw,9)).decode()
def observe():
    need(D.name=='research-pass'and os.nice(0)>=12,'isolated inspection')
    root=D.parents[1]/'step151-main/artifacts/debug/deps'
    begin=stamp(time.time());records={};alias=b'$DEPS'
    for name,tags in NAMES.items():
        for index,tag in enumerate(tags):
            stem='codex_hepta_'+name+'-'+tag
            path=root/(stem+'.d')
            need(path.is_file()and not path.is_symlink(),'named dep-info')
            before=path.stat();raw=path.read_bytes();lines=raw.splitlines(keepends=True)
            safe=[];skipped=[]
            for line in lines:
                if line.startswith(b'# env-dep:'):
                    skipped.append(dict(sha256=sha(line),bytes=len(line)));continue
                clean=line.replace(os.fsencode(root),alias)
                need(not re.search(rb'/(?:home|Users)/|(?i:authorization:|[?&]token=)',clean)and not clean.startswith(b'#'),'bounded dep-info')
                safe.append(clean)
            data=b''.join(safe)
            need(path.read_bytes()==raw and before.st_mtime_ns==path.stat().st_mtime_ns,'same read-only file')
            binaries=[stem]if not index else ['lib'+stem+'.rlib','lib'+stem+'.rmeta']
            records[stem]=dict(sha256=sha(raw),bytes=len(raw),time=stamp(before.st_mtime),mode=before.st_mode&0o777,
                observations={k:(root/k).is_file()for k in binaries},side=index,env_omitted=skipped,
                normalized=pack(data),normalized_sha256=sha(data),source_set='post-run only')
    report=dict(begin=begin,end=stamp(time.time()),records=records,program=sha(Path(__file__).read_bytes()),
        earlier_tree='15075b208bc4e39fe034aced83775f62954987c5',restarted_test_programs=False)
    raw=(json.dumps(report,sort_keys=True,separators=(',',':'))+'\n').encode()
    with (D/'cargo-sets.json').open('xb')as f:f.write(raw)
    print('CARGOSETS',sha(raw),pack(raw))
if __name__=='__main__':observe()
