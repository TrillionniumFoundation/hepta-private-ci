"""Offline mini-workspace. The original native covariance implementation is linked unchanged."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(source,out,report):
    out.mkdir(mode=0o700)
    (out/'src').mkdir()
    main=Path(__file__).with_name('downside.rs')
    shutil.copyfile(main,out/'src/main.rs')
    parts={'main':digest(main)}
    for name in ['conditional_moments','covariance','covariance_profile']:
        p=source/'hepta-ndu/src'/(name+'.rs')
        shutil.copyfile(p,out/'src'/p.name)
        parts[name]=digest(p)
    deps=source/'hepta-types'
    for p in sorted(deps.rglob('*')):
        if p.is_file() and (p.name=='Cargo.toml' or p.suffix=='.rs'):
            name=p.relative_to(source)
            t=out/name
            t.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(p,t)
            parts[str(name)]=digest(t)
    manifest="""[workspace]
resolver="3"
members=["hepta-types"]
[workspace.package]
version="0.0.0"
edition="2024"
license="Apache-2.0"
[workspace.lints.rust]
unsafe_code="forbid"
[workspace.dependencies]
sha2="=0.10.9"
pretty_assertions="1.4.1"
[package]
name="ndu-downside"
version.workspace=true
edition.workspace=true
[dependencies]
codex-hepta-types={path="hepta-types"}
"""
    (out/'Cargo.toml').write_text(manifest)
    subprocess.run(['cargo','build','--offline','--release','-j','2'],cwd=out,check=True)
    exe=(out/'target/release/ndu-downside').resolve()
    data='2 0 0.2 0.1 0.5 0.5 0.2 0.8\n'
    result=subprocess.run([str(exe)],text=True,input=data,check=True,capture_output=True)
    actual=[float(x) for x in result.stdout.split()]
    if abs(actual[0]-(.5-.2*((.01+.045)**.5-.1)))>1e-13 or abs(actual[-1]+.6)>1e-13:
        raise ValueError('binary check')
    with report.open('x') as f:
        print(json.dumps(dict(source=parts,executable=digest(exe),check=actual,
            rustc=subprocess.check_output(['rustc','--version'],text=True).strip(),
            lock=digest(out/'Cargo.lock')),sort_keys=True,indent=2),file=f)


if __name__=='__main__':
    build(*(Path(x) for x in sys.argv[1:]))
