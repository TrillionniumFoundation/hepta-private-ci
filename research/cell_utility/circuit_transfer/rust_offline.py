"""Populate an ephemeral Cargo directory source from the locked, public crate archives only."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
import tarfile


REDUCED = "34ab09926ec9727da0d5f93da3ede6e151abe9168c48497d140c34ef4515330d"


def registry_members(text,strict=True):
    rows=[]
    for part in text.split("[[package]]")[1:]:
        v=dict(re.findall(r'^(name|version|checksum|source) = "([^"]+)"',part,re.M))
        if "source" in v:
            if v["source"]!="registry+https://github.com/rust-lang/crates.io-index":
                if strict:
                    raise ValueError("registry")
                continue
            rows.append((v["name"],v["version"],v["checksum"]))
    return rows


def unpack(root,name,raw,digest):
    # Accept a single checked public release root and only ordinary files.
    if sha256(raw).hexdigest()!=digest:
        raise ValueError("crate integrity")
    path=root/name
    path.mkdir()
    files={}
    total=0
    with tarfile.open(fileobj=BytesIO(raw),mode="r:gz") as tar:
        for item in tar:
            parts=PurePosixPath(item.name).parts
            if not parts or parts[0]!=name or ".." in parts or "\\" in item.name:
                raise ValueError("archive path")
            if item.isdir():
                continue
            if not item.isfile() or len(parts)<2 or not 0<=item.size<16000000:
                raise ValueError("archive entry")
            total+=item.size
            if total>64000000:
                raise ValueError("release size")
            rel="/".join(parts[1:])
            dest=path/rel
            dest.parent.mkdir(exist_ok=True,parents=True)
            with tar.extractfile(item) as src,dest.open("xb") as f:
                data=src.read()
                if len(data)!=item.size:
                    raise ValueError("incomplete archive")
                f.write(data)
            files[rel]=sha256(data).hexdigest()
    if "Cargo.toml" not in files:
        raise ValueError("manifest")
    with (path/".cargo-checksum.json").open("x") as f:
        json.dump(dict(files=files,package=digest),f,sort_keys=True)


def vendored(root,env,original,reduced,extra):
    if sha256(reduced.encode()).hexdigest()!=REDUCED:
        raise ValueError("reduced lock")
    rows=registry_members(reduced)
    if len(set(rows))!=24 or len(rows)!=24 or set(rows)-set(registry_members(original,strict=False)):
        raise ValueError("source pins")
    home=Path(os.environ.get("CARGO_HOME",Path.home()/".cargo"))
    registry=home/"registry"/"cache"
    vendor=root/"vendor"
    vendor.mkdir()
    missing=[]
    staged=[]
    for name,version,digest in rows:
        base=name+"-"+version
        filename=base+".crate"
        paths=[extra/filename,*sorted(registry.glob("index.crates.io-*/"+filename))]
        for source in paths:
            if source.is_symlink() or not source.is_file() or source.stat().st_size>8000000:
                continue
            raw=source.read_bytes()
            if sha256(raw).hexdigest()!=digest:
                continue
            unpack(vendor,base,raw,digest)
            if source.parent==extra:
                staged.append(filename)
            break
        else:
            missing.append(filename)
    if not missing:
        env["CARGO_HOME"]=str(root/"offline-home")
        cargo=Path(env["CARGO_HOME"])
        cargo.mkdir()
        (cargo/"config.toml").write_text('[source.crates-io]\nreplace-with="public-local"\n'
            '[source.public-local]\ndirectory='+json.dumps(str(vendor))+'\n')
        (root/"Cargo.lock").write_text(reduced)
    return dict(vendored=24-len(missing),staged=staged,missing=missing,lock_manifest=REDUCED)
