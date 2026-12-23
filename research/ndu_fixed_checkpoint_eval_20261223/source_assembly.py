"""Assemble the pinned 35-file eval runtime closure; never import science."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import stat

NEW_FILES = {
    "adapter/cloud_contract.py": {
        "bytes": 11793,
        "sha256": "0384576ef536f1ca32d40564942bf5129fa619cf6e17144437dc8b6604e34a2b"
    },
    "adapter/cloud_runner.py": {
        "bytes": 15140,
        "sha256": "efcfe8d91103fbe681d3dc45c5f9f57dad8c834bc17bb6e60ce5d54f261229c1"
    },
    "adapter/eval_binding.py": {
        "bytes": 5151,
        "sha256": "e04123ed806666fd1de2d1bda024af407f59230fb9f8a15a9d46604ca1d90323"
    },
    "adapter/eval_identity.py": {
        "bytes": 7909,
        "sha256": "2dcbdb1e6d2402752e6d632c8feaca63ceb9f25f0f689fdd316064b7dea8bb94"
    },
    "adapter/heldout_checkpoints.py": {
        "bytes": 8338,
        "sha256": "3d3134ff556e40b4df0bbef23432ec1f1e8ae991997912ab45afc4163eacc4cc"
    },
    "heldout/heldout_worker.py": {
        "bytes": 6046,
        "sha256": "f1461185a5859211d3456e3406c91fe9f09e4224885447f005acfbeee1bd55ea"
    },
    "heldout/heldout_summary.py": {
        "bytes": 11064,
        "sha256": "292279de3b9edf31d92df2dac54f7445acb171ef8723c70b7dc965b9c9c5d16e"
    },
    "heldout/heldout_store.py": {
        "bytes": 1236,
        "sha256": "a05d533da7990f2c554db8f705a799bbc340eb110fe1e6d13ecaf5c92a53e84d"
    },
    "heldout/HELDOUT_EVAL_PROTOCOL.json": {
        "bytes": 13021,
        "sha256": "e2f97a3828790577a0582b01dd86794a4ffcadc3ad99e41c5ec70c4ff1ffd75f"
    }
}
OLD_ADAPTER = {
    'bank_archive.py': {'bytes':9221,'sha256':'1a57f9e92748132f3cd0a934d4e05cdcdc8bf44b30a0aa96e2da1231a0e92363'},
    'zip_volumes.py': {'bytes':9144,'sha256':'0e4f2d9ed88ebe7882de0ace51929a3152ed50fb21c0cc4ff9b25f94aa71adad'},
    'CORE_SOURCE_SNAPSHOT.json': {'bytes':3442,'sha256':'cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64'}}
CORE_MANIFEST = {'bytes':2704,'sha256':'2e738f3ed27cb6dc3b4cf260b426dc8675ff5bf46fd65b3f562581d97d85f937'}
CHECKPOINTS = {
    'initial':{'bytes':3308588,'sha256':'a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d'},
    'head8':{'bytes':3308588,'sha256':'90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654'}}
MANIFEST = 'heldout/HELDOUT_SOURCE_MANIFEST.json'


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def read(path, cap=262144):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Canonical regular source path required')
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        before = os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 < before.st_size <= cap:
            raise ValueError('Bounded single-link regular source required')
        raw = f.read(cap+1)
        after = os.fstat(f.fileno())
    fields = ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
    now = path.lstat()
    if len(raw) != before.st_size or any(getattr(before,k) != getattr(after,k)
            or getattr(before,k) != getattr(now,k) for k in fields):
        raise ValueError('Source changed during bounded read')
    return raw


def put(path, raw):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open('xb') as f:
        os.chmod(f.fileno(),0o600)
        f.write(raw);f.flush();os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise OSError('Create-only source readback differs')


def assemble(candidate_root, reference_root):
    candidate_root, reference_root = Path(candidate_root),Path(reference_root)
    bodies, origins = {},{}
    def take(name,path,pin):
        raw = read(path)
        if identity(raw) != pin:
            raise ValueError('Externally pinned complete source differs: '+name)
        bodies[name],origins[name] = raw,dict(path=str(path),**identity(raw))
        return raw
    for name,pin in OLD_ADAPTER.items():
        take('adapter/'+name,reference_root/'adapter'/name,pin)
    snapshot = json.loads(bodies['adapter/CORE_SOURCE_SNAPSHOT.json'])
    if (snapshot.get('schema') != 'natural-phase-source-only-snapshot-v1'
            or snapshot.get('files_count') != 21 or snapshot.get('bytes') != 182756
            or len(snapshot.get('files',{})) != 21):
        raise ValueError('Original 21-source snapshot required')
    raw = take('core/SOURCE_MANIFEST.json',reference_root/'core/SOURCE_MANIFEST.json',CORE_MANIFEST)
    core = json.loads(raw)
    if core.get('schema') != 'natural-phase-source-closure-v1' or core.get('files') != snapshot['files']:
        raise ValueError('Original core closure differs')
    for name,pin in snapshot['files'].items():
        take('core/'+name,reference_root/'core'/name,pin)
    for name,pin in NEW_FILES.items():
        take(name,candidate_root/Path(name).name,pin)
    for name,raw in bodies.items():
        if name.endswith('.py'):
            ast.parse(raw.decode('utf-8'),filename=name)
    for name,origin in origins.items():
        if identity(read(Path(origin['path']))) != {k:origin[k] for k in ('bytes','sha256')}:
            raise ValueError('Source changed during complete assembly: '+name)
    producer = dict(schema='fixed-pair-eval-source-closure-v1',
        files={name:identity(raw) for name,raw in sorted(bodies.items())},
        core_snapshot_sha256=OLD_ADAPTER['CORE_SOURCE_SNAPSHOT.json']['sha256'],
        core_manifest_sha256=CORE_MANIFEST['sha256'],
        protocol_sha256=NEW_FILES['heldout/HELDOUT_EVAL_PROTOCOL.json']['sha256'],
        checkpoint_identities=CHECKPOINTS)
    bodies[MANIFEST] = canonical(producer)
    if len(bodies) != 35 or sum(map(len,bodies.values())) > 524288:
        raise ValueError('Complete bounded 35-file runtime closure')
    return bodies,origins


def load_runtime(root):
    """Read an already assembled exact closure without importing any member."""
    root = Path(root)
    raw = read(root/MANIFEST,65536)
    producer = json.loads(raw)
    core_raw = read(root/'core/SOURCE_MANIFEST.json',65536)
    if identity(core_raw) != CORE_MANIFEST:
        raise ValueError('Original qualified core manifest differs')
    core = json.loads(core_raw)
    names = {'core/'+name for name in core['files']} | {'core/SOURCE_MANIFEST.json'}
    names |= {'adapter/'+name for name in OLD_ADAPTER} | set(NEW_FILES)
    if (set(producer) != {'schema','files','core_snapshot_sha256','core_manifest_sha256',
                         'protocol_sha256','checkpoint_identities'}
            or producer['schema'] != 'fixed-pair-eval-source-closure-v1'
            or set(producer.get('files',{})) != names
            or producer['core_snapshot_sha256'] != OLD_ADAPTER['CORE_SOURCE_SNAPSHOT.json']['sha256']
            or producer['core_manifest_sha256'] != CORE_MANIFEST['sha256']
            or producer['protocol_sha256'] != NEW_FILES['heldout/HELDOUT_EVAL_PROTOCOL.json']['sha256']
            or producer['checkpoint_identities'] != CHECKPOINTS):
        raise ValueError('Exact assembled source schema/pins required')
    actual = set()
    for parent,children,files in os.walk(root,followlinks=False,onerror=lambda e:(_ for _ in ()).throw(e)):
        if any(not stat.S_ISDIR((Path(parent)/name).lstat().st_mode) for name in children):
            raise ValueError('Source symlink directory forbidden')
        actual.update((Path(parent)/name).relative_to(root).as_posix() for name in files)
        if len(actual)>35:
            raise ValueError('Unexpected source file count')
    if actual != names|{MANIFEST}:
        raise ValueError('No additional runtime source files admitted')
    expected = {'core/'+n:r for n,r in core['files'].items()}
    expected['core/SOURCE_MANIFEST.json'] = CORE_MANIFEST
    expected.update({'adapter/'+n:r for n,r in OLD_ADAPTER.items()})
    expected.update(NEW_FILES)
    if producer['files'] != expected:
        raise ValueError('Pinned 34-source descriptor mapping differs')
    bodies = {name:read(root/name) for name in sorted(names)}
    if any(identity(bodies[name]) != item for name,item in expected.items()):
        raise ValueError('Assembled source byte identity differs')
    bodies[MANIFEST] = raw
    if sum(map(len,bodies.values()))>524288:
        raise ValueError('Expanded runtime source bound')
    return bodies


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for flag in ('candidate-root','reference-root','output'):
        ap.add_argument('--'+flag,required=True)
    args = ap.parse_args()
    output = Path(args.output)
    roots = [Path(args.candidate_root),Path(args.reference_root)]
    if (not output.is_absolute() or output.parent.resolve() != output.parent
            or output.exists() or output.is_symlink()
            or any(output == r or r in output.parents or output in r.parents for r in roots)):
        raise ValueError('Fresh isolated source-only output')
    bodies,origins = assemble(*roots)
    os.umask(0o077)
    output.mkdir(mode=0o700)
    for name,raw in sorted(bodies.items()):
        put(output/'source'/name,raw)
    recovered = load_runtime(output/'source')
    if recovered != bodies:
        raise ValueError('Full source readback differs')
    result = dict(schema='fixed-pair-eval-source-only-assembly-v1',completed=True,
        source_files=len(bodies),source_bytes=sum(map(len,bodies.values())),
        source_manifest=identity(bodies[MANIFEST]),
        sources={name:identity(raw) for name,raw in sorted(bodies.items())},
        original_source_origins=origins,candidate_imported=False,
        model_or_qualification_or_packer_executed=False,private_inputs_read=False)
    put(output/'SOURCE_ASSEMBLY_RECEIPT.private.json',canonical(result))
    print(json.dumps({k:v for k,v in result.items() if k not in ('sources','original_source_origins')},sort_keys=True))
