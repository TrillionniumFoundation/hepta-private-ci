"""Load only verified owner helpers before any model/package import."""
import hashlib
from pathlib import Path
import sys
import types

SOURCE = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/science_owner_review_v2")
HELPERS = SOURCE.parent/"qualification_owner_review_v2"
IO_PIN = dict(bytes=5778,sha256="656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3")
GATE_PIN = dict(bytes=7354,sha256="b85a7183ac0cbbceb077430c455c66fd8837fa7855f1c66fe61a0853ef7cc566")


def load(name,path,raw):
    if name in sys.modules:
        raise ValueError("first_science_bootstrap_module:"+name)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw,str(path),"exec"),vars(module))
    return module


def setup(checkpoint,byte_cap,call_cap,auth_path,auth_sha):
    if not (__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
            and sys.flags.dont_write_bytecode == 1 and sys.byteorder == "little"
            and Path(__file__).resolve(strict=True).parent == SOURCE):
        raise ValueError("fixed_science_bootstrap_environment")
    path = HELPERS/"e96_qual_owner_io.py"
    with path.open("rb") as stream:
        raw = stream.read(IO_PIN["bytes"]+1)
    if len(raw) != IO_PIN["bytes"] or hashlib.sha256(raw).hexdigest() != IO_PIN["sha256"]:
        raise ValueError("fixed_IO_before_import")
    io = load("e96_qual_owner_io",path,raw)
    book = io.Book(checkpoint)
    book.byte_cap,book.call_cap = byte_cap,call_cap
    book.bootstrap_bytes = len(raw)
    auth,auth_pin = book.json(auth_path,limit=65536)
    io.need(auth_pin["sha256"] == auth_sha,"fixed_actual_authorization_bytes")
    own_pin = auth["owner_manifest"]
    manifest,_ = book.json(SOURCE/"SOURCE_MANIFEST.json",own_pin)
    path = HELPERS/"e96_qual_owner_gate.py"
    raw,_ = book.read(path,GATE_PIN,body=True)
    load("e96_qual_owner_gate",path,raw)
    path = SOURCE/"e96_science_gate.py"
    raw,_ = book.read(path,manifest["files"][path.name],body=True)
    gate = load("e96_science_gate",path,raw)
    checked,closure,retained,extra = gate.initial(book,own_pin)
    io.need(checked == manifest,"same_science_source_manifest")
    return dict(io=io,book=book,gate=gate,auth=auth,authorization=auth_pin,manifest=manifest,
        own_pin=own_pin,closure=closure,retained=retained,extra=extra)
