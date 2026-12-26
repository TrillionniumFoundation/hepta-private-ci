"""Emit the two typed HIA exports. Binary images stay local."""
from hashlib import sha256
from pathlib import Path
import subprocess

from ..direct_absolute.build import candidate,zeros
from ..direct_moments.replay import delta,tick
from ..model import check
from .codec import EXPORTS,Native


HERE = Path(__file__).resolve().parent


def routine(pack):
    text = (HERE/"lex.hia.in").read_text()
    values = {"NAME":"pack_lex" if pack else "unpack_lex",
              "INPUT":128 if pack else 138,"OUTPUT":138 if pack else 128}
    if pack:
        values["BEGIN"] = "count(table,data,out,zero,zero,start,zero)"
        values["BODY"] = (HERE/"pack.hia.in").read_text()
    else:
        values["BEGIN"] = "init(table,data,out,zero,start)"
        values["BODY"] = (HERE/"unpack.hia.in").read_text()
        values["ZEROES"] = zeros("low","word")+"\n"+zeros("high","hi")
    values["CHOICE"] = "\n".join(candidate(k) for k in range(1,4))
    for k,v in values.items():
        text = text.replace("@"+k+"@",str(v))
    check("@" not in text,"unexpanded field")
    return text


def source():
    return "\n".join(("hia-asm.v1 hepta.hia.program.v9 single_pass_lexical",routine(True),routine(False)))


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
