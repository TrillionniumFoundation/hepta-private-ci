"""Specialize the pinned generator. Keep word arithmetic, offsets in work, and staged output."""
from hashlib import sha256
from pathlib import Path
from ..ldl.check import PINS,require

HERE = Path(__file__).parent
ENTRY = "ldl_common_three"
EXPORTS = ((ENTRY,23752),)
GENERATOR = "ba385115f51cdedd0b3b96d1aeb6a91b0513bf124a17d38435efbe385472b160"


def emit(root):
    path = root/"native_lsq159_kernel_v1/BUILD_LDL159.py"
    raw = path.read_bytes()
    require(sha256(raw).hexdigest()==GENERATOR,"upstream generator")
    def program(text):
        namespace = dict(__file__=str(path),__name__="generate_common_ldl")
        exec(compile(text,str(path),"exec"),namespace)
        return namespace["build"]()
    text = raw.decode()
    original = program(text)
    require(sha256(original.encode()).hexdigest()==PINS["native_lsq159_kernel_v1/LDL159.hia"],
            "original emission")
    for old,new,count in (
        ('index = a.binary("int.add.checked", mulc(a, block, 2809), mulc(a, row, 53))',
         'index = mulc(a, row, 53)',1),
        ('8427)', '2809)',1),('8587)', '2969)',1),('8586)', '2968)',2),('68696)', '23752)',1),
        ('block, a.c("usize", 3)), "row_loop"', 'block, a.c("usize", 1)), "row_loop"',1),
        ('a.jump("factor_column", [data, work, block, lam, a.c("usize", 0)])',
         '''zero = a.c("usize", 0)
    inputs = [data, work, block, lam, zero]
    a.branch(a.cmp("eq", block, zero), "factor_column", inputs, "forward_outer", inputs)''',1),
        ('"ldl159_rne"', '"'+ENTRY+'"',1),
        ('fixed_lambda_ldl159_rne_v1','common_three_ldl_rne_v1',1)):
        require(text.count(old)==count,"generator shape "+old)
        text = text.replace(old,new)
    return program(text)


def compile_program(source,tmp):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_agent_service import _signatures
    from hepta.hia_program_native import build_program_machine
    p = assemble_program(source)
    dst = tmp/"common.so"
    m = build_program_machine(p,dst,linker="ld",foreign_buffer_exports=EXPORTS)
    raw = dst.read_bytes()
    require(sha256(raw).hexdigest()==m["artifact_sha256"],"native image")
    keys = dict(source=sha256(source.encode()).hexdigest(),core=p.sha256,image=m["artifact_sha256"],
                image_bytes=len(raw))
    return (p,raw,_signatures(p,EXPORTS)),keys
