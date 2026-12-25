"""Run the CJ06 test with the separately registered optimized HIA library."""
import ctypes as ct
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading

from pair_peer import Kernels, LOCK, check, image, pin, serve

HERE=Path(__file__).resolve().parent
VARIANTS="1c4232874fe5fb308cde6420247a63e32b8e5eadad2967fdc50998f9ffa13ada"


class Edited(Kernels):
    def __init__(self,register,temporal):
        self.fds=[]
        baseline=(HERE/"pair_lock.json").read_bytes()
        variants=(HERE/"register_variants.json").read_bytes()
        check(pin(baseline)==LOCK and pin(variants)==VARIANTS,"two manifests")
        live=json.loads(variants)["variants"]["live"]
        trace=json.loads(baseline)["temporal"]
        self.register=image(register,live,"f0",self.fds)
        self.register.argtypes=[ct.c_void_p,ct.c_uint64]*3
        self.temporal=image(temporal,trace,"temporal_q24",self.fds)
        self.temporal.argtypes=[ct.c_uint64]*4
        self.text=live["text_bytes"]+trace["text_bytes"]


def test(crate,register,temporal):
    api=Edited(register,temporal)
    try:
        with tempfile.TemporaryDirectory(prefix="hf-") as td, socket.socket(socket.AF_UNIX) as sock:
            channel=str(Path(td)/"pair")
            sock.bind(channel)
            sock.listen(1)
            sock.settimeout(300)
            rows,errors=[],[]
            def process():
                try:
                    serve(sock,api,rows)
                except Exception as exc:
                    errors.append(exc)
            t=threading.Thread(target=process,daemon=True)
            t.start()
            env=dict(os.environ,HEPTA_TEST_PAIR_SOCKET=channel,HEPTA_TEST_PAIR_EDIT="live")
            env.pop("HEPTA_TEST_PAIR_PHASE",None)
            result=subprocess.run(["just","test","-p","codex-hepta-neuron","--locked"],cwd=crate,
                                  env=env,stdout=sys.stderr,stderr=sys.stderr)
            if errors:
                raise errors[0]
            result.check_returncode()
            t.join(10)
            check(not t.is_alive() and not errors and len(rows)==4,"all stages required")
            return dict(manifest=VARIANTS,pair=LOCK,program=pin(Path(__file__).read_bytes()),runs=rows,
                        mapped_text=api.text,sealed=2,live_model=False)
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(test(*(Path(x).resolve() for x in sys.argv[1:])),sort_keys=True))
