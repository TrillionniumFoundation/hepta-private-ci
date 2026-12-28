"""Build an isolated pair of memory libraries against the same signedcheck dependencies."""
from pathlib import Path
from hashlib import sha256
import json,os,shutil,subprocess,sys
from reg87_inject import prepare
from lineage_source import check,wire

HERE=Path(__file__).resolve().parent


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def dependencies(target,source):
    finger=target/".fingerprint"
    info=json.loads((finger/"codex-hepta-memory-9db46a292564168c/lib-codex_hepta_memory.json").read_bytes())
    check(info["features"]=="[]" or info["features"]==[])
    results={}
    for _,name,_,expected in info["deps"]:
        files=[]
        for item in finger.glob("*-*/lib-"+name):
            if int.from_bytes(bytes.fromhex(item.read_text()),"little")!=expected:
                continue
            stem=item.parent.name.rsplit("-",1)[1]
            files.extend(p for p in (target/"deps").glob("lib"+name+"-"+stem+".*")
                         if p.suffix in (".so",".rlib"))
        check(len(files)==1)
        results[name]=files[0]
    check(len(results)==22)
    return results


def build(rs,target,version,source):
    home=HERE/version
    home.mkdir()
    lib=home/"libcodex_hepta_memory.rlib"
    agent=rs/"hepta-agentd"
    memory=rs/"hepta-memory"
    tree=home/"memory"
    shutil.copytree(memory/"src",tree/"src")
    shutil.copytree(memory/"migrations",tree/"migrations")
    local=tree/"src/cognitive_store.rs"
    if source:
        local.write_bytes(source.read_bytes())
    check(digest(local)==digest(source or memory/"src/cognitive_store.rs"))
    deps=dependencies(target,tree)
    prepare(tree,HERE)
    deps['rustix']=target/'deps/librustix-d9d49ffc39194832.rlib'
    libargs=["--crate-type","rlib","--crate-name","codex_hepta_memory","-C","metadata=ab86"]
    def compile(name,d,src,output,extra,extern):
        flags=["rustc","--edition=2024","-C","opt-level=2","-C","debuginfo=0",
               "-L","dependency="+str(target/"deps"),*extra]
        for key,path in sorted(extern.items()):
            flags.extend(["--extern",key+"="+str(path)])
        flags.extend([str(src),"-o",str(output)])
        log=home/(name+".txt")
        with log.open("xb") as f:
            p=subprocess.run(flags,cwd=rs,stdout=f,stderr=subprocess.STDOUT,timeout=550,
                             env=dict(os.environ,CARGO_MANIFEST_DIR=str(d)))
        if p.returncode:
            print(log.read_text(errors="replace").replace(str(HERE),"HERE")[:1450],file=sys.stderr)
            raise ValueError(name+" compilation")
    compile("library",tree,tree/"src/lib.rs",lib,libargs,deps)
    fixture=home/"objective_empty_schema_tests.rs"
    shutil.copyfile(agent/"src"/fixture.name,fixture)
    with fixture.open("a") as f:
        f.write("\n"+(HERE/"reg76_scope.rs").read_text())
    meter=home/"fixture_meter.rs"
    shutil.copyfile(HERE/"reg76_meter.rs",meter)
    prior=json.loads((HERE/"reg76_build.json").read_bytes())
    pins={k:target/"deps"/name for k,name in prior["libraries"].items()}
    pins["codex_hepta_memory"]=lib
    check(digest(fixture)==prior["paths"][3][1] and digest(meter)==prior["paths"][0][1])
    old=meter.read_text()
    check(old.count('println!("{stats:?}");')==1)
    meter.write_text(old.replace('println!("{stats:?}");','println!("[{stats:?},{:?}]", codex_hepta_memory::probe::stats());'))
    compile("link",agent,meter,home/"meter",[],pins)
    return dict(source=digest(local),meter=digest(meter),probe=digest(tree/'src/probe.rs'),deps={k:v.name for k,v in deps.items()},
                library=digest(lib),program=digest(home/"meter"),fixture=digest(fixture),
                lib_log=digest(home/"library.txt"),link_log=digest(home/"link.txt"))


if __name__=="__main__":
    rs,target=[Path(t).resolve() for t in sys.argv[1:3]]
    pairs={k:build(rs,target,k,source) for k,source in
           (("one",HERE/"candidate.rs"),("pool",None))}
    check(pairs["one"]["deps"]==pairs["pool"]["deps"] and pairs["one"]["source"]!=pairs["pool"]["source"])
    sys.stdout.buffer.write(wire(pairs))
