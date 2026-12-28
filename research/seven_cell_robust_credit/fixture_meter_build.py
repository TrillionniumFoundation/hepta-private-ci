"""Compile the standalone fixture meter against the already built Agentd artifacts."""
from pathlib import Path
from hashlib import sha256
import json
import os
import shutil
import subprocess
import sys

NAMES=("codex_hepta_contracts","codex_hepta_memory","codex_hepta_evidence","codex_hepta_paths",
       "codex_hepta_cognitive_store","codex_utils_absolute_path","codex_state","tokio","tempfile","sqlx")


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def main(rs,t,d,source,ident,rustix):
    finger=t/".fingerprint"
    manifest=finger/("codex-hepta-agentd-"+ident)/"test-lib-codex_hepta_agentd.json"
    deps={r[1]:r[-1] for r in json.loads(manifest.read_bytes())["deps"]}
    picks={}
    for name in NAMES:
        for p in finger.glob("*-*/lib-"+name):
            if int.from_bytes(bytes.fromhex(p.read_text()),"little")==deps.get(name):
                fp=p.parent.name.rsplit("-",1)[1]
                lib=t/"deps"/("lib"+name+"-"+fp+".rlib")
                if not lib.is_file() or name in picks:
                    raise ValueError("dependency")
                picks[name]=lib
    if set(picks)!=set(NAMES):
        raise ValueError("build pin")
    template=rs/"hepta-agentd/src/objective_empty_schema_tests.rs"
    picks["rustix"]=t/"deps"/("librustix-"+rustix+".rlib")
    d.mkdir()
    shutil.copyfile(template,d/template.name)
    src=d/"fixture_meter.rs"
    shutil.copyfile(source,src)
    env=dict(os.environ,CARGO_MANIFEST_DIR=str(rs/"hepta-agentd"))
    binary=d/"meter"
    flags=["rustc","--edition=2024","-C","opt-level=2","-C","debuginfo=0","-L","dependency="+str(t/"deps"),"-o",str(binary)]
    for k,v in sorted(picks.items()):
        flags.extend(["--extern",k+"="+str(v)])
    flags.append(str(src))
    with (d/"build.txt").open("xb") as f:
        subprocess.run(flags,env=env,cwd=rs,stdout=f,stderr=subprocess.STDOUT,timeout=440,check=True)
    env.update(TMPDIR="/dev/shm")
    with (d/"meter.txt").open("xb") as f:
        subprocess.run([binary],env=env,cwd=d,stdout=f,timeout=270,check=True)
    paths=[(p.name,digest(p)) for p in (src,template,binary,d/"meter.txt",d/"build.txt")]
    print(json.dumps(dict(paths=paths,libraries={k:v.name for k,v in picks.items()}),sort_keys=True))


if __name__=="__main__":
    main(*[Path(p).resolve() for p in sys.argv[1:5]],*sys.argv[5:])
