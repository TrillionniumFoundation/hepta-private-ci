"""Emit the two typed HIA exports. Binary images stay local."""
from hashlib import sha256
from pathlib import Path
import subprocess

from ..direct_moments.replay import delta,tick
from ..model import check
from .codec import EXPORTS,Native


HERE = Path(__file__).resolve().parent


def nibble(p):
    return f"""  {p}one:u64 = const() {{"value":1}}
  {p}two:u64 = const() {{"value":2}}
  {p}three:u64 = const() {{"value":3}}
  {p}mask:u64 = const() {{"value":15}}
  {p}half:u64 = int.shr.checked({p}i,{p}one)
  {p}low:u64 = bit.and({p}i,{p}one)
  {p}shift:u64 = int.shl.checked({p}low,{p}two)
  {p}pos:usize = int.cast({p}half) {{"mode":"wrap"}}
  {p}byte:u8 = buffer.load({p}d,{p}pos)
  {p}word:u64 = int.cast({p}byte) {{"mode":"wrap"}}
  {p}down:u64 = int.shr.checked({p}word,{p}shift)
  {p}digit:u64 = bit.and({p}down,{p}mask)
  {p}size:u64 = int.shl.checked({p}digit,{p}three)
  {p}offset:usize = int.cast({p}size) {{"mode":"wrap"}}"""


def candidate(k):
    return f"""  shift{k}:u64 = const() {{"value":{16*k}}}
  index{k}:u64 = const() {{"value":{k}}}
  bits{k}:u64 = int.shr.checked(widths,shift{k})
  score{k}:u64 = bit.and(bits{k},lane)
  better{k}:bool = compare.lt(score{k},min{k-1})
  k{k}:u64 = select(better{k},index{k},k{k-1})
  min{k}:u64 = select(better{k},score{k},min{k-1})"""


def zeros(p,v):
    return f"""  {p}word:u64 = bit.and({v},byte)
  {p}index:usize = int.cast({p}word) {{"mode":"wrap"}}
  {p}pos:usize = int.add.wrap(lookup,{p}index)
  {p}byte:u8 = buffer.load(rt,{p}pos)
  {p}count:u64 = int.cast({p}byte) {{"mode":"wrap"}}"""


def routine(pack):
    text = (HERE/"lex.hia.in").read_text()
    values = {"NAME":"pack_lex" if pack else "unpack_lex",
              "INPUT":128 if pack else 138,"OUTPUT":138 if pack else 128}
    if pack:
        values["BEGIN"] = "count(table,data,out,zero,zero,start,zero)"
        values["BODY"] = (HERE/"pack.hia.in").read_text()
        values["NIBBLE_C"] = nibble("c")
        values["NIBBLE_E"] = nibble("e")
        values["CHOICE"] = "\n".join(candidate(k) for k in range(1,4))
    else:
        values["BEGIN"] = "init(table,data,out,zero,start)"
        values["BODY"] = (HERE/"unpack.hia.in").read_text()
        values["ZEROES"] = zeros("low","word")+"\n"+zeros("high","hi")
    for k,v in values.items():
        text = text.replace("@"+k+"@",str(v))
    check("@" not in text,"unexpanded field")
    return text


def source():
    return "\n".join(("hia-asm.v1 hepta.hia.program.v9 absolute_lexical",routine(True),routine(False)))


def compile_hia(path):
    start = tick()
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_agent_contract import installation_manifest
    from hepta.hia_program_native import build_program_machine
    from hia_online.rn64.ldl.check import EXPECTED
    check(installation_manifest()==EXPECTED,"toolchain")
    text = source()
    prep = tick()
    program = assemble_program(text)
    assembled = tick()
    result = build_program_machine(program,path,linker="ld",foreign_buffer_exports=EXPORTS)
    generated = tick()
    raw = path.read_bytes()
    check(result["artifact_sha256"]==sha256(raw).hexdigest(),"image")
    f = Native(path)
    info = dict(toolchain=EXPECTED,text=sha256(text.encode()).hexdigest(),core=program.sha256,
                size=len(raw),image=result["artifact_sha256"])
    times = dict(setup=delta(start,prep),assembly=delta(prep,assembled),machine=delta(assembled,generated),
                 load=delta(generated,tick()))
    return f,program,info,times


def compile_c(path):
    start = tick()
    flags = ["-std=c11","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror","-Wl,--build-id=none"]
    compiler = subprocess.check_output(["cc","--version"],text=True).splitlines()[0]
    built = tick()
    subprocess.run(["cc",*flags,"lex.c","-o",str(path)],cwd=HERE,check=True)
    done = tick()
    raw = path.read_bytes()
    f = Native(path)
    info = dict(compiler=compiler,flags=flags,size=len(raw),image=sha256(raw).hexdigest())
    return f,info,dict(setup=delta(start,built),machine=delta(built,done),load=delta(done,tick()))
