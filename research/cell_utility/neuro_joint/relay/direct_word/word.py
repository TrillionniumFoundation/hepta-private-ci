"""Build two v9 programs from the bound v8 text while preserving its ABI and validation."""
from hashlib import sha256
import re
from time import perf_counter_ns

from ..direct_native.build import EXPORTS,HERE,entry,read
from ..model import check


def change(text,needle,replacement):
    check(text.count(needle)==1,"source pattern")
    return text.replace(needle,replacement)


def source(inline):
    code = (HERE/"sparse.hia").read_text()
    for target,a,b in (("index","cd","ci"),("rawcol","md","mp")):
        code = change(code,f'{target}:u64 = call({a},{b}) {{"function":"read2"}}',
                      f'{target}_whole:u64 = buffer.load.u64.le({a},{b})\n'
                      f'  {target}_mask:u64 = const() {{"value":65535}}\n'
                      f'  {target}:u64 = bit.and({target}_whole,{target}_mask)')
    for a,b in (("md","value_at"),("mv","low_at"),("mv","high_at")):
        code = change(code,f'call({a},{b}) {{"function":"read8"}}',f'buffer.load.u64.le({a},{b})')
    for k,b,c in (("1","pos","tl"),("2","last","th")):
        code = change(code,f'result{k}:u32 = call(to,{b},{c}) {{"function":"write8"}}',
                      f'_ = buffer.store.u64.le(to,{b},{c})')
    if inline:
        body = code.split("  ret(result)",1)[0].splitlines()[2:]
        tmp = "\n".join(body)
        names = re.findall(r"^  (\w+):u64",tmp,re.MULTILINE)
        check(len(names)==18 and names[-1]=="result","multiply block")
        mapping = {n:"inline_"+n for n in names}
        mapping.update(a="v",b="lower",result="unsigned_top")
        tmp = re.sub(r"\b\w+\b",lambda v:mapping.get(v[0],v[0]),tmp)
        code = code[code.index("fn sparse("):]
        code = change(code,'  unsigned_top:u64 = call(v,lower) {"function":"highword"}',tmp)
        code = change(code,'  overflow:u64 = call(ml,sum_lo) {"function":"carry"}',
                      '  overflowed:bool = compare.lt(sum_lo,ml)\n'
                      '  yes_carry:u64 = const() {"value":1}\n'
                      '  no_carry:u64 = const() {"value":0}\n'
                      '  overflow:u64 = select(overflowed,yes_carry,no_carry)')
    name = "inline" if inline else "word"
    return "\n".join([f"hia-asm.v1 hepta.hia.program.v9 sparse_gradient_128_{name}",read(4),code])


def assemble(path,inline):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    start = perf_counter_ns()
    text = source(inline)
    program = assemble_program(text)
    midpoint = perf_counter_ns()
    built = build_program_machine(program,path,linker="ld",foreign_buffer_exports=EXPORTS)
    end = perf_counter_ns()
    raw = path.read_bytes()
    check(sha256(raw).hexdigest()==built["artifact_sha256"],"machine")
    info = dict(source=sha256(text.encode()).hexdigest(),core=program.sha256,
                image=built["artifact_sha256"],size=len(raw))
    fn = entry(path)
    return fn,program,info,dict(assembly=midpoint-start,machine=end-midpoint,
                                load_and_check=perf_counter_ns()-end)
