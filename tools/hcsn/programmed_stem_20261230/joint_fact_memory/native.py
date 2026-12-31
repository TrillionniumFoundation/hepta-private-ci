import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from data import *
from asm import program
import ctypes as ct, tempfile, struct, os
class Engine:
    def __init__(self,weights,folder):
        compiler=E/"action_native"
        for file,pin in (("probe.py","368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a"),
                         ("DEPENDENCIES.json","d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad")):
            need(sha((compiler/file).read_bytes())==pin)
        path=Path(folder)
        os.environ["TMPDIR"]=tempfile.tempdir=str(path)
        sys.path.insert(0,str(compiler))
        from probe import prepare
        _,native=prepare((W/"deps").resolve())
        from hepta import hia_agent_assembly
        s=program()
        core=hia_agent_assembly.assemble_program(s)
        obj=native.emit_program_machine(core,foreign_buffer_exports=(("story",1<<20),))
        outputs=[path/(name+".so") for name in ("first","second")]
        for p in outputs:native.compile_program_machine(obj,program=core,output=p,linker="ld")
        elf=outputs[0].read_bytes()
        need(elf==outputs[1].read_bytes())
        self.id=dict(source=sha(s.encode()),source_bytes=len(s.encode()),core=core.sha256,
                 object=sha(obj.object_bytes),object_bytes=len(obj.object_bytes),elf=sha(elf),elf_bytes=len(elf))
        self.lib=ct.CDLL(str(outputs[0]))
        self.fn=self.lib.story
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*3
        self.fn.restype=ct.c_uint64
        need(len(weights)==8280)
        self.w=weights
    def raw(self,instructions):
        target=ct.create_string_buffer(560+len(instructions))
        code=self.fn(self.w,len(self.w),instructions,len(instructions),target,len(target))
        if code:
            need(code==1 and not any(target.raw),"unexpected native failure")
            raise ValueError("command")
        return target.raw
    def run(self,events):
        out=self.raw(pack(events))
        return out[:560],list(struct.unpack("<"+"Q"*len(events),out[560:]))
def pack(events):
    need(0<len(events)<=4096)
    return b"".join(struct.pack("<BBB5x",o,a,b) for o,a,b in events)
