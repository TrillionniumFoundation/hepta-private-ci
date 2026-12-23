"""CLI bootstrap: hash the declared source before importing the new audit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import traceback
import types

ROOT=Path(__file__).resolve().parent


def stamp(info):
    return tuple(getattr(info,k) for k in ('st_dev','st_ino','st_mode','st_nlink',
        'st_size','st_mtime_ns','st_ctime_ns'))


def read_boot(path,cap):
    if path.resolve()!=path:raise ValueError('Canonical source path required')
    before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<before.st_size<=cap:
        raise ValueError('Bounded single-link bootstrap source')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        if stamp(os.fstat(fd))!=stamp(before):raise ValueError('Opened bootstrap source identity differs')
        raw=f.read(cap+1)
        if len(raw)!=before.st_size or stamp(os.fstat(fd))!=stamp(before):
            raise ValueError('Bootstrap source changed')
    if stamp(path.lstat())!=stamp(before):raise ValueError('Bootstrap source path changed')
    return raw


def bootstrap(wanted):
    if (sys.implementation.name!='cpython' or sys.version_info<(3,12)
            or not sys.flags.isolated or not sys.dont_write_bytecode or sys.flags.optimize):
        raise ValueError('CPython>=3.12 with -I -B and without -O is required')
    raw=read_boot(ROOT/'SOURCE_MANIFEST.json',65536)
    if hashlib.sha256(raw).hexdigest()!=wanted:raise ValueError('External reader manifest pin differs')
    manifest=json.loads(raw)
    bodies={}
    for name in ('audit_eval.py','eval_source.py'):
        body=read_boot(ROOT/name,262144)
        row=manifest['files'][name]
        if row!=dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest()):
            raise ValueError('Exact frozen bootstrap source required')
        bodies[name]=body
    source_raw=bodies['eval_source.py']
    if 'eval_source' in sys.modules:raise ValueError('No earlier alternate loader')
    module=types.ModuleType('eval_source');module.__file__=str(ROOT/'eval_source.py')
    module.__frozen_source_sha256__=hashlib.sha256(source_raw).hexdigest()
    sys.modules['eval_source']=module
    exec(compile(source_raw,module.__file__,'exec'),module.__dict__)
    admission=module.admit(wanted)
    return module,admission,module.activate(admission)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-manifest-sha256',required=True)
    sub=parser.add_subparsers(dest='command',required=True)
    a=sub.add_parser('audit')
    a.add_argument('--request',required=True);a.add_argument('--request-sha256',required=True)
    g=sub.add_parser('gate')
    g.add_argument('--output',required=True);g.add_argument('--request-sha256',required=True)
    g.add_argument('--archive-sha256',required=True)
    args=parser.parse_args()
    try:
        source,admission,modules=bootstrap(args.source_manifest_sha256)
        if args.command=='audit':
            result,code=modules['eval_audit'].run(args.request,args.request_sha256,admission,modules)
        else:
            result=modules['eval_gate'].verify(args.output,admission,args.request_sha256,args.archive_sha256)
            source.postcheck(admission);code=0
        print(json.dumps(result,sort_keys=True),flush=True)
        return code
    except BaseException as error:
        traceback.print_exception(type(error),error,error.__traceback__)
        return 1


if __name__=='__main__':
    raise SystemExit(main())
