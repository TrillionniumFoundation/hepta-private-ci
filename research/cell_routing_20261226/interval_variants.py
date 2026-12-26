"""Change only the fixed-width byte conversion helpers in the pinned HIA programs."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from time import monotonic_ns as clock

from interval_build import HERE,PROGRAMS,COMPILER,PROBE,build,digest
from interval_runtime import check

ARMS = ("original","read","write","both","c")
C_DIGEST = "85632275e9ce0f30b46592df30ce18c2c46948c53d1883f70cd213436320f54c"


def word_reader(buf):
    method = "read_word" if buf=="readbuf" else "read_work"
    params = f"buf:{buf}, at:usize"
    s = [f"fn {method}({params}) -> (u64) effects(read,trap) entry(entry)",f"block entry({params})"]
    for j in range(8):
        where = "at"
        if j:
            where = f"p{j}"
            s += [f'  o{j}:usize = const() {{"value":{j}}}',f"  {where}:usize = int.add.wrap(at,o{j})"]
        s += [f"  r{j}:u8 = buffer.load(buf,{where})",
              f'  z{j}:u64 = int.cast(r{j}) {{"mode":"wrap"}}']
        if j:
            prev = "z0" if j==1 else f"v{j-1}"
            s += [f'  k{j}:u64 = const() {{"value":{8*j}}}',
                  f"  w{j}:u64 = int.shl.checked(z{j},k{j})",
                  f"  v{j}:u64 = bit.or({prev},w{j})"]
    return "\n".join(s+["  ret(v7)","end",""])


def word_writer():
    params = "buf:mutbuf, at:usize, value:u64"
    s = [f"fn write_word({params}) -> (u32) effects(write,trap) entry(entry)",f"block entry({params})"]
    for j in range(8):
        where,x = "at","value"
        if j:
            where,x = f"p{j}",f"x{j}"
            s += [f'  o{j}:usize = const() {{"value":{j}}}',f"  {where}:usize = int.add.wrap(at,o{j})",
                  f'  k{j}:u64 = const() {{"value":{8*j}}}',f"  {x}:u64 = int.shr.checked(value,k{j})"]
        s += [f'  d{j}:u8 = int.cast({x}) {{"mode":"wrap"}}',f"  _ = buffer.store(buf,{where},d{j})"]
    return "\n".join(s+['  z:u32 = const() {"value":0}',"  ret(z)","end",""])


def variant(name,mode):
    s = (HERE/(name+".hepta")).read_text()
    check(sha256(s.encode()).hexdigest()==PROGRAMS[name] and mode in ARMS[:4],"source")
    entry = s[:s.index("fn read_word(")]
    replacements = {}
    if mode in ("read","both"):
        replacements["read_word"] = word_reader("readbuf")
        if name=="join_interval":
            replacements["read_work"] = word_reader("mutbuf")
    if mode in ("write","both"):
        replacements["write_word"] = word_writer()
    for target,text in replacements.items():
        begin = s.index("fn "+target+"(")
        end = s.index("\nend\n",begin)+len("\nend\n")
        s = s[:begin]+text+s[end:]
    check(s.startswith(entry) and s.count("\nfn ")==(4 if name=="join_interval" else 3),"same entry")
    return s.encode()


def build_all(tool,executable,probe,dest):
    dest.mkdir(mode=0o700)
    original = build(tool,executable,probe,dest/"original")
    check(digest(probe)==PROBE and digest(executable)==COMPILER,"tools")
    compiler = executable.read_bytes()
    emit = runpy.run_path(str(probe))["build_kernel"]
    for mode in ARMS[1:4]:
        start = clock()
        folder = dest/mode
        folder.mkdir(mode=0o700)
        records,programs = {},{}
        for name in PROGRAMS:
            data = variant(name,mode)
            programs[name] = sha256(data).hexdigest()
            (folder/(name+".hepta")).write_bytes(data)
            for j in (0,1):
                build_at = folder/(name+str(j))
                build_at.mkdir(mode=0o700)
                lib,receipt = emit(data,compiler,build_at)
                check(digest(lib)==receipt["artifact_sha256"] and records.setdefault(name,receipt)==receipt,
                      "repeat")
                check(not receipt["fallback_used"] and not receipt["python_emitter_used"],"native")
            (folder/(name+".so")).write_bytes(lib.read_bytes())
        stamp = dict(original,programs=programs,results=records,build_wall_ns=clock()-start)
        (folder/"build.json").write_text(json.dumps(stamp,sort_keys=True,separators=(",",":"))+"\n")
    c_path = HERE/"interval_scalar.c"
    check(digest(c_path)==C_DIGEST,"reference source")
    cc = shutil.which("cc")
    check(cc is not None,"C compiler")
    flags = ["-std=c11","-O3","-Wall","-Wextra","-Werror","-pedantic","-fPIC","-shared",
             "-Wl,--build-id=none,-z,defs,-z,relro,-z,now,-z,noexecstack"]
    folder = dest/"c"
    folder.mkdir(mode=0o700)
    records = {}
    for name,option in (("join_interval","INTERSECTION"),("select_interval","SELECTION")):
        out = folder/(name+".so")
        for _ in (0,1):
            subprocess.run([cc,*flags,"-D"+option,str(c_path),"-o",str(out)],check=True)
            record = dict(artifact_sha256=digest(out),artifact_bytes=out.stat().st_size)
            check(records.setdefault(name,record)==record,"same reference")
    stamp = dict(version=subprocess.check_output([cc,"--version"]).decode().splitlines()[0],
                 flags=flags,results=records,source=C_DIGEST)
    (folder/"build.json").write_text(json.dumps(stamp,sort_keys=True,separators=(",",":"))+"\n")


if __name__=="__main__":
    build_all(*(Path(x).resolve() for x in sys.argv[1:]))
