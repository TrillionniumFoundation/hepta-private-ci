import hashlib,os,runpy,sys
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
worker=root/"worker.py"
if hashlib.sha256(worker.read_bytes()).hexdigest()!="df66813541a256461c1ae57ba7ada00038ca735460750ef5eab75e6bc1941ddf":
    raise RuntimeError("frozen worker identity mismatch")
sys.argv=[str(worker),"f94051d2d85b0fa5e847c2f473653e6f24367e58e3f3c9bbeb9fd33438abf8cd"]
runpy.run_path(str(worker),run_name="__main__")
