"""Load just the five reviewed M23 modules in dependency order with the original bytes."""
from contextlib import contextmanager
import json
from pathlib import Path
import sys
from types import ModuleType

from recheck.milestone23 import HEAD,pin
from ...reproduce import require

LOCK = Path(__file__).resolve().parents[3]/"recheck"/"milestone23.json"
ORDER = ("source_graph","antichain_exact","adapter_io","verify_distribution","test_wire")


@contextmanager
def reader(folder):
    lock = json.loads(LOCK.read_bytes())
    sources = lock["parser_sources"]
    require(lock["head"]==HEAD and set(sources)=={n+".py" for n in ORDER},"M23 scope")
    files = {n:(folder/(n+".py")).read_bytes() for n in ORDER}
    require(all(pin(v)==sources[n+".py"] for n,v in files.items()),"M23 source")
    require(not any(n in sys.modules for n in ORDER),"fresh process")
    try:
        for n in ORDER:
            module = ModuleType(n)
            module.__file__ = str(folder/(n+".py"))
            sys.modules[n] = module
            exec(compile(files[n],module.__file__,"exec"),module.__dict__)
        fixture = sys.modules["test_wire"].run()
        require(fixture["passed"] and fixture["returns"]==4 and fixture["expected_refusals"]==8,"fixture")
        yield sys.modules["verify_distribution"],fixture
    finally:
        for n in reversed(ORDER):
            sys.modules.pop(n,None)
