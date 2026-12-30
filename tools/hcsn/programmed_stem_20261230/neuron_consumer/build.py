"""Fixed source retrieval and offline CPU compilation. No edits to upstream modules."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from urllib.request import Request,build_opener,HTTPRedirectHandler
from http.client import IncompleteRead
from hashlib import sha1,sha256
import sys,subprocess,tempfile,gzip,time,json,os,re

ROOT=Path(__file__).resolve().parent
BASE='https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/'
PIN='6b1c5f943748344b708a6752b5294dde3cdde307'
CARGO='''[package]
name = "neuron-consumer"
edition = "2024"
version = "0.0.1"
[dependencies]
codex-hepta-types = { path = "hepta-types" }
codex-hepta-neuron = { path = "hepta-neuron" }
serde_json = "1"
[profile.dev]
debug = 0
opt-level = 1
'''
CRATES={'hepta-types':'sha2 = "0.10"\n',
        'hepta-infer-core':'codex-hepta-types = { path = "../hepta-types" }\n',
        'hepta-neuron':'codex-hepta-types = { path = "../hepta-types" }\ncodex-hepta-infer-core = { path = "../hepta-infer-core" }\n'}
SERDE='serde = { version = "1", features = ["rc","derive"] }\nserde_json = "1"\n'


def need(ok):
    if not ok:
        raise RuntimeError('offline consumer invariant')


def digest(data):
    return sha256(data).hexdigest()


class Static(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('redirect refused')


def entries():
    m=json.loads((ROOT/'SOURCE.json').read_bytes())
    need(m['commit']==PIN and m['repository']=='TrillionniumFoundation/hepta-private-ci'
         and m['prefix']=='codex-rs/' and len(m['entries'])==97)
    need(len({n for n,_,_ in m['entries']})==97)
    for path,n,blob in m['entries']:
        need(0<n<50000 and path.split('/')[0] in CRATES and re.fullmatch(
            r'hepta-[a-z-]+/src/(?:[a-z0-9_]+/)*[a-z0-9_]+\.rs',path))
    return m['entries']


def load(entry,src):
    path,n,blob=entry
    def checked(raw):
        need(len(raw)==n and sha1(b'blob %d\0'%n+raw).hexdigest()==blob)
        return path,raw
    if src:
        base=Path(src).resolve()/'codex-rs'
        p=base/path
        need(p.resolve()==p)
        return checked(p.read_bytes())
    url=BASE+PIN+'/codex-rs/'+path
    for attempt in range(4):
        try:
            req=Request(url,headers={'Accept-Encoding':'gzip'})
            with build_opener(Static).open(req,timeout=45) as resp:
                need(resp.status==200 and resp.geturl()==url)
                enc=resp.headers.get('Content-Encoding','identity')
                if enc=='gzip':
                    with gzip.GzipFile(fileobj=resp) as f:
                        raw=f.read(n+1)
                else:
                    need(enc=='identity')
                    raw=resp.read(n+1)
            if n!=len(raw):
                raise IncompleteRead(raw,n)
            return checked(raw)
        except (OSError,IncompleteRead,EOFError):
            if attempt==3:
                raise
            time.sleep(1+attempt)


def cargo(path,*args):
    env=dict(os.environ)
    env.update(CARGO_NET_OFFLINE='true',CARGO_TARGET_DIR=str(path/'target'),CARGO_BUILD_JOBS='2',
               CARGO_INCREMENTAL='0',TMPDIR=str(path))
    return subprocess.check_output(['cargo',*args,'--offline'],cwd=path,env=env)


def prepare(path,src=None):
    need(path.parent==ROOT and path.resolve()==path)
    with ThreadPoolExecutor(max_workers=4) as pool:
        files=dict(pool.map(lambda row:load(row,src),entries()))
    for name,raw in files.items():
        dest=path/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(raw)
    (path/'Cargo.toml').write_text(CARGO)
    if (ROOT/'Cargo.lock').is_file():
        (path/'Cargo.lock').write_bytes((ROOT/'Cargo.lock').read_bytes())
    for package,deps in CRATES.items():
        raw='[package]\nname = "codex-'+package+'"\nedition = "2024"\nversion = "0.0.1"\n[dependencies]\n'
        (path/package/'Cargo.toml').write_text(raw+deps+('' if package=='hepta-types' else SERDE))
    (path/'src').mkdir()
    (path/'src/main.rs').write_text('fn main() {}\n')
    cargo(path,'build','--quiet')
    print('compiled',len(files),digest((path/'Cargo.lock').read_bytes()),flush=True)
    return {k:digest(v) for k,v in files.items()}
