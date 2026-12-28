"""Rebuild B0 -> B1 -> B2 -> B3 and check the HIA compiler pinned by the joint manifest."""
from hashlib import sha1,sha256
import json
from pathlib import Path
import subprocess
import sys

REVISION="dc7c2d68440cc030426054e19665b6f20a85290a"
JOINT="4d3be07f7b4241dbcc3347780c021406c9c520c5"
INPUTS="4b98aaf20063fc9cdd2980c5708b6d2074758f3b5712d455048d1a982db1753f"
SUPPORT="c0ed691aaa902eb50b49d36d1126e513e9faa1fb1e2f91866c1aefb80cee477c"
BOOT="515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a"
LOCK="a21b845d58daabf608412a6f605c355fa9904da470a3f3e3a962f817e8c6dd65"


def check(value):
    if not value:
        raise ValueError("compiler or module evidence")


def digest(data):
    return sha256(data).hexdigest()


def wire(data):
    return (json.dumps(data,ensure_ascii=True,sort_keys=True,indent=2)+"\n").encode()


def blob(repo,rev,path):
    def git(*argv):
        return subprocess.check_output(["git","-C",repo,"--no-lazy-fetch",*argv])
    oid=git("rev-parse",rev+":"+path).strip()
    data=git("cat-file","blob",oid.decode())
    check(sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest().encode()==oid)
    return data


def validate(src,repo):
    lock=blob(repo,JOINT,"hia/toolchain.json")
    check(digest(lock)==LOCK)
    spec=json.loads(lock)
    check(spec["revision"]==REVISION and spec["bootstrap_sha256"]==BOOT)
    check(spec["borrowed_buffer_capacity"]==1048576)
    check(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    files=sorted([*src.glob("hepta/**/*"),*src.glob("tools/**/*.py"),
                  src/"examples/hia_bootstrap/selfhost.hepta"],
                 key=lambda p:p.relative_to(src).as_posix())
    h=sha256()
    count=0
    for path in files:
        check(not path.is_symlink())
        if path.is_file():
            h.update(path.relative_to(src).as_posix().encode()+b"\0"+sha256(path.read_bytes()).digest())
            count+=1
    check(count==692 and h.hexdigest()==INPUTS)
    check(digest((src/"docs/HIA_SELFHOST_CORE_SUPPORT.json").read_bytes())==SUPPORT)
    documentation={
        "docs/HIA_AGENT_NATIVE_TOOL_CATALOG.json": "96718468897a64b9518bb886ce846f23319c9f446d4f87f97e67d57607abe771",
        "docs/HIA_BYTE_WRAPPER_ABI.json": "2c190f967a740b7c72b0ebf854a06361886e407fb1c8cbcb83ea7a5ddfe89d51",
        "docs/HIA_CORE_EMITTER_ABI.json": "431aa7a5f6566f912bcc33302853e4f5952c1e54f19c3a601ee54122954fb1d6",
        "docs/HIA_CORE_LOWERING_ABI.json": "b48300cf999218a0a33c2f6abacff2d950fce12686893b2d105b4512435fb57c",
        "docs/HIA_EXECUTION_OBSERVATION_ABI.json": "c204c6ac7a20a569ac59392b6b8e7451987e5e3ae01dcaa5bf0bdf422fc2f19b",
        "docs/HIA_MACHINE_OBJECT_ABI.json": "1cf2884ca1b5da7fd43d0e29ca8a575e4240e0a55548e0ca6d1fa430d75714c3",
        "docs/HIA_NATIVE_CONTINUATION_ABI.json": "8a40d54ce0294f129794d03b8fefd0f60dbb526d524dbcef08bcc041ec43556a"
    }
    for name,h in documentation.items():
        check(digest((src/name).read_bytes())==h)
    check(digest((src/"pyproject.toml").read_bytes())=="97b48ef4d10f96bab48f1149d8f4093e4080c4bfb9cb361a9e4951bbbf54eb0e")
    sys.path.insert(0,str(src))
    return spec


def build(src,repo,out):
    validate(src,repo)
    from tools.qualify_hia_selfhost import build_seed,compile_stage
    out.mkdir(mode=0o700)
    own=(src/"examples/hia_bootstrap/selfhost.hepta").read_bytes()
    image,b0=build_seed(out,own)
    first=digest(image.read_bytes())
    stages=[]
    for name in ("B1","B2","B3"):
        prior=digest(image.read_bytes())
        fill=90 if name=="B3" else 0
        image,r=compile_stage(out,name,image,own,
                              image_format="seed-shared" if name=="B1" else "flat-x86-64",
                              workspace_fill=fill)
        check(r["produced_sha256"]==digest(image.read_bytes())==BOOT)
        check(r["artifact_sha256"]==prior and r["input_sha256"]==digest(own))
        check(r["forbidden_compiler_modules_loaded"]==[] and r["source_unchanged"] is True)
        stages.append(dict(stage=name,fill=fill,compiler=prior,bytes=r["produced_bytes"],result=BOOT))
    return dict(compiler=REVISION,source=digest(Path(__file__).read_bytes()),joint=JOINT,
                inputs=INPUTS,support=SUPPORT,lock=LOCK,selfhost=digest(own),b0=first,
                seed_modules=digest(wire(b0["loaded_seed_modules"])),stages=stages)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(build(*(Path(p).resolve() for p in sys.argv[1:]))))
