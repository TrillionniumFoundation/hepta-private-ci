import hashlib,os,runpy,sys
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
worker=root/"worker.py"
if hashlib.sha256(worker.read_bytes()).hexdigest()!="9a3956a3a5f3f43327ff88d85d7c8964797eed8df02e8ff3f2f2cef773e1a778":
    raise RuntimeError("frozen worker identity mismatch")
sys.argv=[str(worker),"8d5eca2894f7166c4ac20080f1f575ac0d37b4e74d4aedba44ebd20ce82b324d"]
runpy.run_path(str(worker),run_name="__main__")
