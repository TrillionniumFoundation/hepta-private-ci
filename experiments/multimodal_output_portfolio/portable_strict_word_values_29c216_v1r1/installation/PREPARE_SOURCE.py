"""Create-only bounded source installation, full readback and AST; no imports."""
from pathlib import Path,PurePosixPath
import argparse
import ast
import hashlib
import json
import os
import re
import resource
import signal
import stat
import sys
import traceback
import zipfile

def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def write(path,data):
    with path.open('xb') as f:
        if f.write(data)!=len(data):raise OSError('Short create-only write')
        f.flush();os.fsync(f.fileno())
    sync(path.parent)
    if path.read_bytes()!=data:raise OSError('Original byte readback differs')

def main():
    ap=argparse.ArgumentParser()
    for name in ('archive','sha256','manifest-sha256','destination','report'):
        ap.add_argument('--'+name,required=True)
    a=ap.parse_args();dst=Path(a.destination);report=Path(a.report)
    signal.signal(signal.SIGALRM,lambda *_:os._exit(124));signal.alarm(55)
    resource.setrlimit(resource.RLIMIT_CPU,(50,55))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if (not dst.is_absolute() or dst.exists() or dst.is_symlink() or not dst.parent.is_dir()
        or dst.parent.is_symlink() or report.parent!=dst.parent or report.exists()
        or not re.fullmatch(r'[A-Za-z0-9_.-]{1,96}',report.name)):
        raise ValueError('Independent new destination and owned report paths required')
    request=(json.dumps(vars(a),sort_keys=True)+'\n').encode()
    write(report.with_name(report.stem+'.REQUEST.json'),request)
    installed=[];asts=[]
    try:
        archive=Path(a.archive)
        if archive.is_symlink() or not archive.is_file() or archive.stat().st_size>6*1024**2:
            raise ValueError('Bounded complete source ZIP')
        raw=archive.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=a.sha256:raise ValueError('Complete source ZIP SHA')
        with zipfile.ZipFile(archive) as z:
            infos=z.infolist()
            if len(infos)>128 or len({x.filename for x in infos})!=len(infos):raise ValueError('Source member count/uniqueness')
            data={};total=0
            for info in infos:
                name=info.filename;pp=PurePosixPath(name)
                if (info.is_dir() or pp.is_absolute() or '..' in pp.parts or '\\' in name
                    or pp.as_posix()!=name or info.flag_bits&1 or len(name.encode())>192
                    or info.file_size>4*1024**2
                    or stat.S_IFMT(info.external_attr>>16) not in (0,stat.S_IFREG)):
                    raise ValueError('Regular source namespace')
                b=z.read(info);total+=len(b)
                if len(b)!=info.file_size or total>5*1024**2:raise ValueError('Complete source CRC/EOF and byte budget')
                data[name]=b
        mfraw=data['SOURCE_MANIFEST.json']
        if hashlib.sha256(mfraw).hexdigest()!=a.manifest_sha256:raise ValueError('Frozen manifest original SHA')
        mf=json.loads(mfraw);members=mf['files']
        if {x['name'] for x in members}|{'SOURCE_MANIFEST.json'}!=set(data):raise ValueError('Exact full source ZIP membership')
        for x in members:
            b=data[x['name']]
            if len(b)!=x['bytes'] or hashlib.sha256(b).hexdigest()!=x['sha256']:raise ValueError('Full source member SHA')
        dst.mkdir(mode=0o700);sync(dst);sync(dst.parent)
        for name,b in sorted(data.items()):
            target=dst/name;cursor=dst
            for part in PurePosixPath(name).parts[:-1]:
                cursor=cursor/part
                if not cursor.exists():cursor.mkdir();sync(cursor);sync(cursor.parent)
                elif cursor.is_symlink() or not cursor.is_dir():raise ValueError('Owned installation parent')
            write(target,b)
            installed.append({'name':name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
            if name.endswith('.py'):
                tree=ast.parse(b,filename=name);compile(tree,name,'exec');asts.append(name)
        result={'passed':True,'schema':'ndu.strict-values.source-preparation.v1',
                'manifest_sha256':a.manifest_sha256,'archive_sha256':a.sha256,
                'destination':str(dst),'files':installed,'AST_compile_only':asts,
                'candidate_import_forward_gradient_FD_calls':0}
        write(report,(json.dumps(result,sort_keys=True)+'\n').encode())
        print(json.dumps({'passed':True,'members':len(installed),'AST':len(asts),'science_calls':0}),flush=True)
        os._exit(0)
    except BaseException as exc:
        failure={'passed':False,'type':type(exc).__name__,'message':str(exc),
                 'traceback':traceback.format_exc(),'installed_prefix':installed,'AST_prefix':asts}
        try:write(report.with_name(report.stem+'.FAILED.json'),(json.dumps(failure,sort_keys=True)+'\n').encode())
        except BaseException:pass
        print(json.dumps({'passed':False,'installed_prefix':len(installed),'error':type(exc).__name__}),flush=True)
        os._exit(1)

if __name__=='__main__':main()
