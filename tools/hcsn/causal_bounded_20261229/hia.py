"""Build and call the local, pinned HIA v9 mixture. No prebuilt artifact loading."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
HIA_PIN = "bb777aa528419b48f3f835806683a3a8967fa97aaf4f4217c0f1f66d849bf818"


class Native:
    def __init__(self):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        raw = (HERE/"bounded.hepta").read_bytes()
        if sha256(raw).hexdigest() != HIA_PIN:
            raise ValueError("source changed")
        self.program = assemble_program(raw)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"bounded.so"
            built = build_core(self.program, path, kind="shared", backend="native",
                               foreign_buffer_exports=(("emit",4104),("update",24)))
            if not built["ok"] or sha256(path.read_bytes()).hexdigest()!=built["artifact_sha256"]:
                raise ValueError("build failed")
            self.identity={k:built[k] for k in ("artifact_sha256","core_sha256","target",
                         "machine_text_bytes","artifact_bytes","implementation_sha256",
                         "foreign_buffer_exports")}
            self.identity["source_sha256"] = HIA_PIN
            self.lib = ct.CDLL(str(path.resolve()))
        self.functions = {"emit":self.lib.emit, "update":self.lib.update}
        for fn in self.functions.values():
            fn.argtypes=(ct.c_void_p,ct.c_uint64)*2
            fn.restype=ct.c_uint64

    def raw(self, entry, data, n):
        if type(data) is not bytes or not 0<len(data)<=4112 or not 0<n<=2056:
            raise ValueError("non-canonical buffer")
        output=ct.create_string_buffer(b"\x6d"*n,n)
        rc=self.functions[entry](data,len(data),output,n)
        return rc,output.raw

    def emit(self, data):
        rc,result=self.raw("emit",data,2048)
        if rc:
            raise ValueError("emit rejected")
        return result

    def update(self, data):
        rc,result=self.raw("update",data,8)
        if rc:
            raise ValueError("update rejected")
        return result
