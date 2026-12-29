"""Read the two selected regular lockfiles from isolated source copies. Never export paths or the environment."""
from pathlib import Path
import sys,json,hashlib,lzma,re,base64,os,tomllib,time
D=Path(__file__).resolve().parent
def need(test,why):
    if not test:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def run(k):
    name={'module':'MODULE.bazel.lock','cargo':'codex-rs/Cargo.lock'}[k]
    need(D.name=='research-pass'and os.nice(0)>=12,'scope')
    info={};known=None
    for v in ('562','883'):
        root=D.parent/('strict'+v)
        src=root/'src'/name
        need(src.is_file()and not src.is_symlink(),'regular lock')
        raw=src.read_bytes()
        inputs=(root/'inputs.json').read_bytes()
        meta=json.loads(inputs);sig=sha(raw)
        need(sig==meta['locks'][name]and meta['lock_format']==28,'pinned raw bytes')
        if known is not None:need(raw==known,'same lock')
        known=raw
        info[v]=dict(indexed_tree=meta['source_tree'],commit=meta['reference_commit'],input_digest=sha(inputs))
    need(not re.search(rb'/(?:home|Users)/|(?i:authorization:|[?&](?:token|key|access_token)=|https?://[^/\s"]+@)',known),'bounded private input')
    version=json.loads(known)['lockFileVersion']if k=='module'else tomllib.loads(known.decode())['version']
    packet=dict(version=version,lock=name,source=info,bytes=len(known),sha256=sha(known),
        script=sha(Path(__file__).read_bytes()),time=time.strftime('%FT%TZ',time.gmtime()),
        data=base64.b64encode(lzma.compress(known,preset=2)).decode())
    raw=(json.dumps(packet,separators=(',',':'),sort_keys=True)+'\n').encode()
    with (D/('lock-'+k+'.json')).open('xb')as f:f.write(raw)
    print(raw.decode(),end='')
if __name__=='__main__':run(sys.argv[1])
