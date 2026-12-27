"""Reconstruct an isolated, pinned indexed peer harness without altering old provenance."""
from hashlib import sha256
import json
from pathlib import Path
import sys

PINS = {
    "settle_observed_check.py": "7d3b84d02ca0705c57f987efce5f00ddaa7b6994087e1423a9cdd2da611f9236",
    "selector_fremont.py": "87722d18c60c8074c17ad8a01ef74bbbd729aacb3e0b69762fb8a914d44d08fe",
    "fremont_series.py": "48656d1a855bd5736c334d6d6d56ea7176942afb2ca3ad38f7cb749b676122d6",
    "fremont_evidence.py": "34ebee02520e43220de9bd70b619fb76a01a326c27406c11b0c9fb0374149cc2",
    "peer_report.py": "8f42d46eac1c619e56ba2b3726cd3b5c6da073987c805ff87e9587ca5370fe2e",
    "peer_fremont.py": "f64999fee58830c40e7cad8b50edabc0c5a67702e50331b07e993519fc1d47a9",
    "peer_controller.py": "4ed5b3cdb5e6e1266334269cfe7c3349a8d4bb41fd33bf87306af3a3f0730c84"
}
BUILD = "33617b56ca5ba8ce7e2a89b39811c5b40f9c7ad0a9706526bdae34f21a662c85"
INDEX = "752dd03f5f492252f0d3a30dd3cf610ff487f86b85286449216723771616cafa"


def check(value):
    if not value:
        raise ValueError("index suite identity")


def sha(raw):
    return sha256(raw).hexdigest()


def write(path,data):
    with path.open("xb") as f:
        f.write(data)


def overlay(here,dest):
    dest.mkdir(mode=0o700)
    book = (here/"indexed_build.json").read_bytes()
    check(sha(book)==BUILD and json.loads(book)["change"]["sha"]==INDEX)
    changes = {}
    for name,digest in PINS.items():
        data = (here/name).read_bytes()
        check(sha(data)==digest)
        changes[name] = data.decode()
    def patch(name,old,new,n=1):
        key = name+".py"
        check(changes[key].count(old)==n)
        changes[key] = changes[key].replace(old,new)
    patch("settle_observed_check","    if probe is None:",'''    if probe=="indexed":
        raw = (HERE/"indexed_build.json").read_bytes()
        check(digest(raw)=="'''+BUILD+'''")
        meta = json.loads(raw)
        earlier = json.loads((HERE/"selector_build.json").read_bytes())
        check(meta["reference"]==earlier["change"] and meta["previous"]==earlier["source"])
        check(meta["change"]["sha"]=="'''+INDEX+'''")
        return meta["change"]["sha"]
    if probe is None:''')
    patch("fremont_series",'(None,"reference","selector")','(None,"reference","selector","indexed")')
    patch("fremont_evidence",'("reference","selector")','("reference","selector","indexed")')
    patch("selector_fremont",'check(role in ("B","AC") and build in BUILDS)',
          'check(role in ("B","AC") and build=="indexed")')
    patch("peer_fremont",'"selector"','"indexed"',2)
    peer = sha(changes["peer_fremont.py"].encode())
    patch("peer_report",PINS["peer_fremont.py"],peer)
    patch("peer_report",'build="selector"','build="indexed"',2)
    for p in here.iterdir():
        if p.suffix in (".py",".json") and p.name not in changes and p.is_file() and not p.is_symlink():
            write(dest/p.name,p.read_bytes())
    for name,text in changes.items():
        write(dest/name,text.encode())
    return peer


def controller(here,peer):
    script = (here/"peer_controller.py").read_bytes()
    check(sha(script)==PINS["peer_controller.py"] and len(peer)==64)
    text = script.decode()
    text = text.replace('run = base/"selectorRemote1"', 'run = base/("pairedIndex" if variant=="indexed" else "pairedBase")')
    text = text.replace('    exe = base/', '    if variant=="indexed":\n        lab = base/"indexedHarness"\n    exe = base/')
    text = text.replace('"ngram1.verified"', '("index1.verified" if variant=="indexed" else "ngram1.verified")')
    text = text.replace('str(run),role,PEER,PUBLIC', 'str(run),role,"'+peer+'" if variant=="indexed" else PEER,PUBLIC')
    text = text.replace("result = dict(year=y", "result = dict(build=variant,year=y")
    text = text.replace("def main():", "def main():\n    global variant")
    text = text.replace('        for role in ROLES:\n            trial','        for variant in ("selector","indexed"):\n          for role in ROLES:\n            trial')
    text = text.replace("        execute(routes,y)",'''        pair = ("selector","indexed")
        for variant in (pair if y%2 else pair[::-1]):
            execute(routes,y)''')
    compile(text,"paired_controller.py","exec")
    return text


if __name__=="__main__":
    root = Path(__file__).resolve().parent
    suite = Path(sys.argv[1])
    pin = overlay(root,suite)
    body = controller(root,pin)
    write(suite/"paired_controller.py",body.encode())
    print(json.dumps(dict(peer=pin,controller=sha(body.encode())),sort_keys=True))
