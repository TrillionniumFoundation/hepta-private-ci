"""Run selected unmodified V6 unit and integration suites in a disposable copy."""
from pathlib import Path
import hashlib,json,unittest,sys,importlib
from lineage_source import check,wire
from reg93_memory import ROOT


def run():
    pins=json.loads(Path("reg104_sources.json").read_bytes())
    names=[]
    for name,pin in pins.items():
        path=ROOT/name
        if name.startswith("tests/"):
            names.append(path.stem)
        check(hashlib.sha256(path.read_bytes()).hexdigest()==pin)
    sys.path.insert(0,str(ROOT/"tests"))
    suites={}
    for name in sorted(names):
        tests=unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name))
        result=unittest.TestResult()
        tests.run(result)
        if not result.wasSuccessful():
            for case,log in (result.failures+result.errors)[:2]:
                print(case.id(),log[-450:],file=sys.stderr)
        check(result.wasSuccessful() and not result.skipped and result.testsRun>0)
        suites[name]=result.testsRun
    return suites


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
