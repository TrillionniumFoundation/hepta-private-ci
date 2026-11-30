"""Load the two redistribution-pinned native pricing primitives without importing torch."""
import hashlib
import importlib.util
from pathlib import Path
import sys

PINS={"pricing":"fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35",
      "put_pricing":"f95f801fb0f80933bd3058ced4f40f1aafe9c8f9e5a0b0daabd843d53960c7ac"}


def load(root):
    modules=[]
    for name,sha in PINS.items():
        path=root/(name+".py")
        assert hashlib.sha256(path.read_bytes()).hexdigest()==sha
        spec=importlib.util.spec_from_file_location("verified_"+name,path)
        module=importlib.util.module_from_spec(spec)
        sys.modules[spec.name]=module
        spec.loader.exec_module(module)
        modules.append(module)
    return modules
