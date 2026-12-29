"""Pinned root-level Rust dependencies. Preserve C sources, old logs and target."""
import argparse
from hashlib import sha256
import json
import base64
import lzma
from pathlib import Path
import upgrade
import port
HERE=Path(__file__).resolve().parent

SCAN=r'''
def scan(dst):
    # Only literal references. Neither macros nor source text are executed.
    from posixpath import normpath,join,dirname
    inventory=git(dst,"ls-files","-z","--","codex-rs").decode().strip("\0").split("\0")
    hits=set()
    for p in inventory:
        f=dst/safe(p)
        if not p.endswith('.rs') or f.is_symlink() or not f.is_file(): continue
        for m in re.finditer(rb'"((?:\.\./)+[^"\n\\\x00]{1,180})"', f.read_bytes()):
            q=normpath(join(dirname(p),m[1].decode()))
            if not q.startswith(('codex-rs/','../')) and re.fullmatch(r'[a-zA-Z0-9_./-]{1,180}',q):
                hits.add((p,q))
    return sorted(hits)

def add_root(dst):
    require(identity(dst)==CANDIDATE,"wrong predecessor")
    b=json.loads(lzma.decompress(base64.b64decode(PAYLOAD,validate=True)))
    data={k:base64.b64decode(v,validate=True) for k,v in b.items()}
    require({p:hashlib.sha256(s).hexdigest() for p,s in data.items()}==EXTRA,"wrong extra")
    extra(dst,data)
    require(identity(dst)==CANDIDATE,"source changed")
    return dict(source=CANDIDATE,extra=EXTRA,literal_refs=scan(dst),qualified=False)

if __name__=="__main__":
    os.umask(0o077)
    dst=Path(sys.argv[2]).resolve()
    if sys.argv[1]=="apply":
        record=add_root(dst)
    elif sys.argv[1]=="check":
        require(identity(dst)==CANDIDATE,"wrong source")
        extra(dst)
        record=check(dst)
        extra(dst)
    else:
        raise SystemExit("apply NEW or check NEW")
    print(json.dumps(record,sort_keys=True),flush=True)
    sys.exit(record.get("exit",0))
'''

def build(latest):
    manifest=json.loads((HERE/'roots.json').read_bytes())
    content={}
    for p,meta in manifest.items():
        raw=(latest/p).read_bytes()
        if meta!=dict(git=port.blob(raw),sha256=sha256(raw).hexdigest(),bytes=len(raw)):
            raise ValueError("invalid "+p)
        content[p]=base64.b64encode(raw).decode()
    payload=base64.b64encode(lzma.compress(json.dumps(content,sort_keys=True).encode())).decode()
    src=upgrade.driver(payload).decode()
    src=src[:src.index('def scan(dst):')]+SCAN
    src=src[:src.index('EXTRA={')]+'EXTRA='+repr({p:v['sha256'] for p,v in manifest.items()})+'\n\n'+src[src.index('def identity(dst):'):]
    src=port.once(src,"log=dst/'check_c.log'","log=dst/'check_c2.log'")
    compile(src,'recheck','exec')
    return src.encode()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('latest',type=Path)
    parser.add_argument('output',type=Path)
    a=parser.parse_args()
    script=build(a.latest)
    with a.output.open('xb') as f:f.write(script)
    print(len(script),sha256(script).hexdigest())
