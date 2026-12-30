"""Build a temporary, private source replica. No imports from unverified model files."""
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = 'd1c1202f8a9f1a230733c7fdfa6b2d26c956b3b9aa0d6dfe2821f2613c8f7156'


class Refused(Exception):
    def __init__(self,code,**detail):
        self.code = code
        self.detail = detail
        super().__init__(code)


def need(test,code):
    if not test:
        raise Refused(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pack(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,
                      allow_nan=False).encode('utf8')


def stamp(obj):
    return sha(pack(obj))


def pins():
    raw = (HERE/'DEPENDENCIES.json').read_bytes()
    need(sha(raw)==TREE,'manifest_drift')
    return json.loads(raw)


def stage(root):
    top = root/'engine'
    need(root.resolve().parent==HERE and not top.exists(),'stage')
    top.mkdir()
    for name,pin in pins().items():
        data = (HERE.parent/name).read_bytes()
        need(sha(data)==pin,'source_drift')
        dest = top/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open('xb') as f:
            f.write(data)


def load(root):
    need(root.resolve().parent==HERE and root.name.startswith('private-'),'stage')
    top = root/'engine'
    expected = pins()
    for name,pin in expected.items():
        need(sha((top/name).read_bytes())==pin,'dependency_drift')
    # hia_feedback is an upstream namespace package. Do not inject an __init__.
    actual = set()
    for parent,dirs,names in os.walk(top):
        # Concurrent builds have a private directory created by the pinned driver.
        if Path(parent)==top/'hia_loop_batch':
            dirs[:] = [d for d in dirs if not d.startswith('build-')]
        actual.update(str((Path(parent)/name).relative_to(top)) for name in names)
    need(actual==set(expected),'unexpected_dependency')
    sys.path.insert(0,str(top))
    from hia_loop_batch import engine
    from loop_action.model import candidates
    from loop_field.bridge import as_spans
    for name,module in tuple(sys.modules.items()):
        if name.split('.')[0] in {s.split('/')[0] for s in expected}:
            file = getattr(module,'__file__',None)
            if file is not None:
                need(Path(file).resolve().is_relative_to(top),'module_path')
    return engine,candidates,as_spans
