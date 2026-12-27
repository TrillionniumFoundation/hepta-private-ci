from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded
from ..direct_repeated.study import check,serialize
from ..direct_compose_patch.run import prerequisites as patch_lock,env
from .study import inputs,analyze
import zlib,msgpack,zstandard


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_schema.py","codec.py","study.py","timing.py",
         "../../../inputs.json","../../../prefix.py","../direct_compose_patch/run.py",
         "../direct_compose_patch/results.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def prerequisites():
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    patch,docs = patch_lock()
    control = json.loads((HERE.parent/"direct_compose_patch/results.json").read_bytes())
    check(control["source"]==patch,"patch version")
    return source,docs,control["domains"]


def run(stage,archive,order):
    check(stage=="score" and order in ("0","1"),"arguments")
    source,docs,control = prerequisites()
    reverse = order=="1"
    out = dict(source=source,domains={},libraries=dict(zstd=zstandard.__version__,msgpack=msgpack.__version__,zlib=zlib.ZLIB_RUNTIME_VERSION))
    for d in (DOMAINS[::-1] if reverse else DOMAINS):
        engine = env(archive,d)
        initial = engine.initial()
        frames = inputs(archive,d,engine,docs[0][d],docs[1][d],docs[2][d],reverse)
        out["domains"][d] = analyze(frames,control[d])
        check(initial==engine.initial(),"base")
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
