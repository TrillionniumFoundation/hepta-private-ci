"""Reuse the tested memory library, text fixture and dependency set in a single executable."""
from pathlib import Path
import json,os,subprocess,sys
from lineage_source import check,wire
from reg86_build import digest,HERE


def build(rs,target,lib):
    pin=json.loads((HERE/"reg86_build.json").read_bytes())["one"]
    prior=json.loads((HERE/"reg76_build.json").read_bytes())
    check(digest(lib)==pin["library"])
    agent=rs/"hepta-agentd"
    orig=agent/"src/objective_empty_schema_tests.rs"
    check(digest(orig)==prior["paths"][1][1])
    local=HERE/"objective_empty_schema_tests.rs"
    with local.open("xb") as f:
        f.write(orig.read_bytes()+b"\n"+(HERE/"reg91_scope.rs").read_bytes())
    source=HERE/"reg91_meter.rs"
    pins={k:target/"deps"/file for k,file in prior["libraries"].items()}
    pins["codex_hepta_memory"]=lib
    flags=["rustc","--edition=2024","-C","opt-level=2","-C","debuginfo=0",
           "-L","dependency="+str(target/"deps")]
    for key,path in sorted(pins.items()):
        flags.extend(["--extern",key+"="+str(path)])
    dest=HERE/"meter"
    check(not dest.exists())
    flags.extend([str(source),"-o",str(dest)])
    subprocess.run(flags,cwd=rs,check=True,timeout=300,env=dict(os.environ,CARGO_MANIFEST_DIR=str(agent)))
    return dict(source=digest(source),program=digest(dest),library=digest(lib),fixture=digest(local),
                original=digest(orig),extension=digest(HERE/"reg91_scope.rs"))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(build(*(Path(x).resolve() for x in sys.argv[1:]))))
