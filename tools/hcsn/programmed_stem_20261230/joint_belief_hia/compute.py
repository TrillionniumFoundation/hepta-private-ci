"""In-memory trusted numeric runner. Each physical row is independent and starts at the fixed prior."""
from pathlib import Path
import sys,ctypes as ct,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from emit import *

class Native:
    def __init__(self,path,weights,modes=TYPES):
        need(digest(weights)=="ce84512424e2064b29ceca90d0b39f6aa7edbc9babb0b63cde5e33938da06188")
        self.weights=weights
        os.environ["TMPDIR"]=tempfile.tempdir=str(path)
        sys.path.insert(0,str(E/"action_native"))
        from probe import prepare
        _,machine=prepare((W/"deps").resolve())
        from hepta import hia_agent_assembly as asm
        source=program(modes)
        ir=asm.assemble_program(source)
        obj=machine.emit_program_machine(ir,foreign_buffer_exports=(("bank",4096),))
        dst=Path(path)/("bank"+str(modes[-1])+"_"+str(len(modes))+".so")
        machine.compile_program_machine(obj,program=ir,output=dst,linker="ld")
        self.receipt=dict(source=digest(source.encode()),ir=ir.sha256,obj=digest(obj.object_bytes),
                          object_bytes=len(obj.object_bytes),elf=digest(dst.read_bytes()))
        self.lib=ct.CDLL(str(dst))
        self.entry=self.lib.bank
        self.entry.argtypes=[ct.c_void_p,ct.c_size_t]*3
        self.entry.restype=ct.c_uint64
    def run(self,packed):
        need(packed.dtype==np.dtype("<u8") and packed.flags.c_contiguous and packed.shape[1] in (70,102,134))
        width=packed.shape[1]*8
        output=np.zeros((len(packed),52),dtype="<u8")
        source,target=packed.ctypes.data,output.ctypes.data
        call=self.entry
        for i in range(len(packed)):
            need(call(self.weights,256,source+i*width,width,target+i*416,416)==0,"ABI")
        return output
if __name__=="__main__":
    w,mag,ph,raw=collect()
    B.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=B) as path:
        unit=Native(path,raw)
        print(unit.receipt)
        print("invalid lengths",unit.entry(raw,256,b"",0,None,0))
