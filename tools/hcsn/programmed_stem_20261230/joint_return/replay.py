"""Compare another fresh desktop session to the saved aggregate evidence."""
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent


def compare(proof):
    import importlib.util
    spec=importlib.util.spec_from_file_location('return_audit',HERE/'audit.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    verification=module.audit(*proof)
    summary={'audit_equal':verification==json.loads((HERE/'AUDIT.json').read_text())}
    for name,current in zip(['REPORT.json','MEDIA.json'],proof,strict=True):
        previous=(HERE/name).read_bytes()
        raw=(json.dumps(current,sort_keys=True,indent=1)+'\n').encode()
        summary[name]=dict(identical=raw==previous,sha256=hashlib.sha256(raw).hexdigest())
    return summary


def check_sources():
    for name,expected in json.loads((HERE/'INPUTS.json').read_text())['source'].items():
        if hashlib.sha256((HERE.parent/name).read_bytes()).hexdigest()!=expected:
            raise ValueError('changed dependency '+name)


if __name__=='__main__':
    sys.path.insert(0,str(HERE))
    check_sources()
    import exercise
    print(json.dumps(compare(exercise.run(Path(sys.argv[1]))),sort_keys=True,indent=1))
