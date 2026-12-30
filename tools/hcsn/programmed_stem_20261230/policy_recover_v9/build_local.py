"""Compile the 97 unmodified pinned sources from a supplied directory, with no network."""
import json,sys,hashlib,re,shutil,os
from pathlib import Path
D=Path(__file__).resolve().parent
OLD=D.parent/'neuron_consumer'
def sha(b):return hashlib.sha256(b).hexdigest()
PINS={'build.py':'443a447731e84f9b724fcba70318e9e6876bf09f9e458a1165cdd6b3044dab73',
      'SOURCE.json':'dfb4f92907b4940aeea43c6c4d1da8f74e06bcf95ab61adaebd94821a953bf13',
      'Cargo.lock':'7143b09b89458faee9f7d71280bd94a7925b4a1b8834c12484b01630ea209adc'}
for k,v in PINS.items():assert sha((OLD/k).read_bytes())==v
sys.path.insert(0,str(OLD))
import build as B
sys.path.pop(0)
def prepare(dest,source):
    assert dest.parent.parent==D and not dest.exists()
    dest.mkdir()
    src=source.resolve()
    if (src/'codex-rs').is_dir():src=src/'codex-rs'
    scan={}
    for name,size,oid in B.entries():
        path=src/name
        assert path.resolve()==path
        b=path.read_bytes()
        assert len(b)==size and hashlib.sha1(b'blob %d\0'%size+b).hexdigest()==oid
        target=dest/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(b)
        # This index guides manual interface review. Symbol matches are not a proof of availability.
        lines=b.decode().splitlines()
        scan[name]=dict(bytes=size,lines=len(lines),public=[(i+1,m.group(1)) for i,line in enumerate(lines)
          if (m:=re.search(r'^\s*pub (?:fn|struct|enum|trait) (\w*(?:anchor|recover|snapshot|update|project|memory|weight|tick|binding|bootstrap|compare_and_swap|execute|predict|feature|journal|lock|commit)\w*)',line,re.I))])
    for package,deps in B.CRATES.items():
        raw=f'[package]\nname = "codex-{package}"\nedition = "2024"\nversion = "0.0.1"\n[dependencies]\n'
        (dest/package/'Cargo.toml').write_text(raw+deps+('' if package=='hepta-types' else B.SERDE))
    (dest/'Cargo.toml').write_text(B.CARGO)
    shutil.copyfile(OLD/'Cargo.lock',dest/'Cargo.lock')
    (dest/'src').mkdir()
    return dict(source=B.PIN,dependencies=PINS,entries=scan)
def build(dest):
    (dest/'src/main.rs').write_bytes((D/'consumer.rs').read_bytes())
    B.cargo(dest,'build','--locked','--quiet')
    return dest/'target/debug/neuron-consumer'
