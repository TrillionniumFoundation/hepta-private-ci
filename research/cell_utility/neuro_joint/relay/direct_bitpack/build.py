"""Generate the same interval arithmetic for both direct HIA v9 exports."""
from hashlib import sha256
from pathlib import Path
import subprocess

from ..direct_moments.replay import delta,tick
from ..model import check
from .codec import Native


HERE = Path(__file__).resolve().parent
EXPORTS = (("pack_counts",8192),("unpack_counts",8192))


def routine(pack):
    text = (HERE/"counts.hia.in").read_text()
    values = {"NAME":"pack_counts" if pack else "unpack_counts",
              "INPUT":1360 if pack else 183,"OUTPUT":183 if pack else 1360,
              "STATE":"inbuf" if pack else "dst"}
    if pack:
        values["SETUP"] = """  count:u64 = buffer.load.u64.le(sd,nil)
  equals:bool = compare.eq(count,rows)
  proceed:bool = bool.and(valid,equals)"""
        values["FIELD"] = """  first:u64 = buffer.load.u64.le(inbuf,at)
  second:u64 = buffer.load.u64.le(inbuf,alias)
  same:bool = compare.eq(first,second)
  digit:u64 = int.sub.wrap(first,low)
  within:bool = compare.le(digit,span)
  accept:bool = bool.and(same,within)
  prior:u64 = buffer.load.u64.le(dst,pos)
  moved:u64 = int.shl.checked(digit,shift)
  combined:u64 = bit.or(prior,moved)
  _ = buffer.store.u64.le(dst,pos,combined)"""
    else:
        values["SETUP"] = """  _ = buffer.store.u64.le(so,nil,rows)
  proceed:bool = bool.and(valid,valid)"""
        values["FIELD"] = """  prior:u64 = buffer.load.u64.le(inbuf,pos)
  moved:u64 = int.shr.checked(prior,shift)
  one:u64 = const() {"value":1}
  full:u64 = int.shl.checked(one,width)
  mask:u64 = int.sub.wrap(full,one)
  digit:u64 = bit.and(moved,mask)
  accept:bool = compare.le(digit,span)
  value:u64 = int.add.wrap(digit,low)
  _ = buffer.store.u64.le(dst,at,value)
  _ = buffer.store.u64.le(dst,alias,value)"""
    for k,v in values.items():
        text = text.replace("@"+k+"@",str(v))
    check("@" not in text,"unexpanded field")
    return text


def source():
    return "\n".join(("hia-asm.v1 hepta.hia.program.v9 binary_moments_v1",routine(True),routine(False)))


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
    subprocess.run(["cc",*flags,"counts.c","-o",str(path)],cwd=HERE,check=True)
    done = tick()
    raw = path.read_bytes()
    f = Native(path)
    info = dict(compiler=compiler,flags=flags,size=len(raw),image=sha256(raw).hexdigest())
    return f,info,dict(setup=delta(start,built),machine=delta(built,done),load=delta(done,tick()))
