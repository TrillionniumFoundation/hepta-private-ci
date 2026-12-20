"""Normal GHA preparation: saved bytes and pinned CPU wheels, never a model query.

This process does not claim a 1GiB cgroup. The later scientific transient service
must observe its own actual memory.max/cpu.max before importing scientific code.
"""
import argparse
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import zipfile

START = time.monotonic()
TASK = Path('/tmp/hepta-audio-exact-realization-v1')
REL = 'experiments/multimodal_output_portfolio/control/continuation_20261217/shared_audio_exact_f32_v1/'
DEADLINE = START+480
READS = {}
PREP = {'schema':'hepta.shared-audio-exact-ci-preparation.v1', 'complete':False,
        'model_imports_or_queries':0, 'cgroup_memory_claimed_for_preparation':False}


def need(ok, text):
    if not ok:
        raise ValueError(text)


def clock():
    need(time.monotonic() < DEADLINE, 'fixed eight-minute preparation process')


def sha(body):
    return hashlib.sha256(body).hexdigest()


def parse(body):
    def unique(rows):
        value = {}
        for key, item in rows:
            need(key not in value, 'duplicate JSON key')
            value[key] = item
        return value
    return json.loads(body, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def safe(path):
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts, 'absolute canonical path')
    for item in [path]+list(path.parents):
        need(not item.is_symlink(), 'no symlink in fixed input/output path')
    return path


def stamp(info):
    return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns,info.st_mode,info.st_nlink)


def read(path, pin, cap=4 << 20):
    clock();path=safe(path)
    need(type(pin['bytes']) is int and 0 <= pin['bytes'] <= cap, 'bounded fixed file')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        before=os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size==pin['bytes'], 'regular exact size')
        body=stream.read(pin['bytes']+1);after=os.fstat(stream.fileno())
    need(stamp(before)==stamp(after)==stamp(path.lstat()) and len(body)==pin['bytes']
         and sha(body)==pin['sha256'], 'fixed complete file hash and same-fd version')
    READS[str(path)]={'bytes':len(body),'sha256':sha(body),'version':list(map(str,stamp(after)))}
    return body


def write(path, body, cap):
    clock();path=safe(path)
    need(type(body) is bytes and len(body)<=cap and TASK in path.parents, 'bounded own output')
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(body);stream.flush();os.fsync(stream.fileno())
    pin={'bytes':len(body),'sha256':sha(body)}
    need(read(path,pin,cap)==body, 'complete staged readback')
    return pin


def metadata(path, value, cap=1 << 20):
    return write(path,encoded(value),cap)


def fetch_wheel(item):
    hosts={'files.pythonhosted.org','download-r2.pytorch.org','download.pytorch.org'}
    def allowed(url):
        value=urllib.parse.urlsplit(url)
        need(value.scheme=='https' and value.hostname in hosts and not value.username
             and not value.password and not value.fragment, 'fixed public HTTPS wheel source')
    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            allowed(newurl)
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    allowed(item['url'])
    need(Path(item['filename']).name==item['filename'] and item['filename'].endswith('.whl')
         and 0<item['bytes']<=200 << 20, 'bounded wheel name and original length')
    path=safe(TASK/'wheels'/item['filename'])
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    total=0;digest=hashlib.sha256()
    # No credentials, auth header, hidden retries or installation fallback.
    with os.fdopen(fd,'wb') as stream:
        with urllib.request.build_opener(Redirect).open(item['url'],timeout=45) as response:
            allowed(response.geturl());need(response.status==200,'single normal wheel GET')
            while True:
                clock();chunk=response.read(1 << 20)
                if not chunk:break
                total+=len(chunk);need(total<=item['bytes'],'wheel body cannot exceed fixed pin')
                digest.update(chunk);stream.write(chunk)
        stream.flush();os.fsync(stream.fileno())
    need(total==item['bytes'] and digest.hexdigest()==item['sha256'],'whole original wheel SHA')
    # A second streaming pass verifies the saved wheel; it never imports it.
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        before=os.fstat(stream.fileno());digest=hashlib.sha256();length=0
        while True:
            clock();chunk=stream.read(1 << 20)
            if not chunk:break
            length+=len(chunk);digest.update(chunk)
        after=os.fstat(stream.fileno())
    need(stamp(before)==stamp(after)==stamp(path.lstat()) and length==total
         and digest.hexdigest()==item['sha256'],'wheel complete stable readback')
    return str(path)


def command(argv, logfile):
    clock();path=safe(TASK/logfile)
    env=dict(os.environ, PIP_DISABLE_PIP_VERSION_CHECK='1',PIP_NO_CACHE_DIR='1',
             PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(TASK/'tmp'))
    with path.open('xb') as stream:
        result=subprocess.run(argv,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
                              env=env,timeout=max(0.001,DEADLINE-time.monotonic()),check=False)
    need(path.stat().st_size<=2 << 20,'bounded preparation log')
    need(result.returncode==0,'normal pinned preparation command failed; no retry')


def extract_failed(spec, data):
    item=spec['archives']['failed59']
    compressed=read(data/item['relative'],item,8 << 20)
    write(Path(item['path']),compressed,8 << 20)
    decoder=lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=64 << 20)
    raw=decoder.decompress(compressed,max_length=item['zip_bytes']+1)
    need(decoder.eof and not decoder.unused_data and len(raw)==item['zip_bytes']
         and sha(raw)==item['zip_sha256'],'complete fixed failed59 single stream')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos=archive.infolist()
        need(len(infos)==len({i.filename for i in infos})==59
             and {i.filename for i in infos}==set(item['files']) and not archive.comment,
             'exact59 original namespace')
        for info in infos:
            clock();name=info.filename;pin=item['files'][name]
            need(not info.is_dir() and not name.startswith('/') and '..' not in Path(name).parts
                 and '\\' not in name and not info.flag_bits&1 and not info.extra and not info.comment
                 and not stat.S_ISLNK(info.external_attr>>16) and info.compress_type==zipfile.ZIP_STORED
                 and info.file_size==pin['bytes']<=4 << 20,'bounded regular original ZIP member')
            body=archive.read(info)
            need(len(body)==pin['bytes'] and sha(body)==pin['sha256'],'saved59 full CRC/SHA')
            write(TASK/'failed59'/name,body,4 << 20)
    need(sum(x['bytes'] for x in item['files'].values())==item['business_bytes'], 'all59 total')


def prepare(args):
    need(sys.platform=='linux' and sys.version_info[:3]==(3,12,3),'prepared CPython3.12.3 carrier')
    engineering=safe(Path(args.engineering).resolve());data=safe(Path(args.data_source).resolve())
    input_path=engineering/REL/'runner/INPUT.json'
    raw=read(input_path,{'bytes':args.input_bytes,'sha256':args.input_sha256},65536);spec=parse(raw)
    need(spec['task_root']==str(TASK) and spec['data_commit']=='fe66932432d7967e2e50e3b19487f3f2a215a502',
         'fixed isolated staging root and data source')
    TASK.mkdir(mode=0o700,exist_ok=False)
    for name in ('wheels','tmp','home','archives','sources','evidence'):(TASK/name).mkdir(mode=0o700)
    source=read(engineering/REL/'runner/runner.py',{'bytes':args.runner_bytes,'sha256':args.runner_sha256},98304)
    write(TASK/'runner.py',source,98304);write(TASK/'INPUT.json',raw,65536)
    extract_failed(spec,data)
    recovery=spec['archives']['recovery44']
    write(Path(recovery['path']),read(data/recovery['relative'],recovery,8 << 20),8 << 20)
    # The44 development archive remains compressed until the scientific decision.
    for item in list(spec['roles'].values())+list(spec['sources'].values()):
        if item['carrier']=='engineering':write(Path(item['path']),read(engineering/item['relative'],item),4 << 20)
    bankraw=read(engineering/REL/'runner/BANK_FILES.json',
                 {'bytes':args.bank_files_bytes,'sha256':args.bank_files_sha256},65536)
    bank=parse(bankraw)
    need(len(bank)==145 and sum(i['bytes'] for i in bank.values())==1789527,'frozen145 bank source paths')
    for name,pin in bank.items():
        need(not name.startswith('/') and '..' not in Path(name).parts and '\\' not in name,'bank relative path')
        write(TASK/'bank'/name,read(data/spec['bank_repository_prefix']/name,pin),4 << 20)
    wheels_raw=read(engineering/REL/'runner/WHEELS.json',
                    {'bytes':args.wheels_bytes,'sha256':args.wheels_sha256},16384)
    wheels=parse(wheels_raw)
    need(len(wheels)==11 and sum(x['bytes'] for x in wheels)==223389108,'eleven pinned CPU wheels')
    paths=[fetch_wheel(x) for x in wheels]
    command([sys.executable,'-m','venv','--copies',str(TASK/'venv')],'venv.log')
    python=TASK/'venv/bin/python'
    command([str(python),'-m','pip','install','--no-index','--no-deps','--no-compile','--no-cache-dir',*paths],
            'install.log')
    command([str(python),'-m','pip','check'],'pip_check.log')
    # Only distribution metadata is queried here, never torch/model/codec imports.
    query='import importlib.metadata as m,json; print(json.dumps({x:m.version(x) for x in '+repr([x['name'] for x in wheels])+'},sort_keys=True))'
    command([str(python),'-c',query],'versions.json')
    versions=parse((TASK/'versions.json').read_bytes())
    need(versions=={x['name']:x['version'] for x in wheels},'all eleven exact installed versions')
    resolved=python.resolve();size=resolved.stat().st_size
    need(size<=16 << 20,'bounded resolved CPython')
    with resolved.open('rb') as stream:body=stream.read((16 << 20)+1)
    py={'path':str(resolved),'bytes':len(body),'sha256':sha(body)}
    read(resolved,py,16 << 20)
    total=0
    for base,dirs,files in os.walk(TASK,followlinks=False):
        for name in files:
            info=(Path(base)/name).lstat()
            if stat.S_ISREG(info.st_mode):total+=info.st_size
    need(total<=3 << 30,'bounded prepared disk footprint')
    installation={'schema':'hepta.shared-audio-exact-new-runtime.v1','complete':True,
        'python_resolved':py,'carrier_python':sys.version,'wheels_manifest_sha256':sha(wheels_raw),
        'wheels':wheels,'installed_versions':versions,'pip_check_exit_zero':True,
        'runner_sha256':sha(source),'input_sha256':sha(raw),'torch_imported_during_install':False,
        'old_desktop_runtime_lock_reused':False,'library_versions_not_a_float_equivalence_proof':True,
        'prepared_regular_file_bytes':total,'preparation_wall_seconds':time.monotonic()-START}
    metadata(TASK/'installation.json',installation,65536)
    PREP.update(complete=True,runner_sha256=sha(source),input_sha256=sha(raw),
                staged_originals=READS,development_archive_decompressed=False,
                scientific_entry_still_not_started=True,prepared_regular_file_bytes=total)


def main():
    parser=argparse.ArgumentParser()
    for key in ('engineering','data-source','input-sha256','runner-sha256','wheels-sha256','bank-files-sha256'):
        parser.add_argument('--'+key,required=True)
    for key in ('input-bytes','runner-bytes','wheels-bytes','bank-files-bytes'):
        parser.add_argument('--'+key,required=True,type=int)
    args=parser.parse_args();status=1
    try:
        prepare(args);status=0
    except BaseException as exc:
        PREP.update(complete=False,exception_type=type(exc).__name__,exception=str(exc)[:2048])
    finally:
        PREP['wall_seconds']=time.monotonic()-START
        own=resource.getrusage(resource.RUSAGE_SELF);children=resource.getrusage(resource.RUSAGE_CHILDREN)
        PREP.update(self_cpu_seconds=own.ru_utime+own.ru_stime,
                    child_cpu_seconds=children.ru_utime+children.ru_stime,
                    self_peak_rss_bytes=own.ru_maxrss*1024,
                    child_peak_rss_bytes=children.ru_maxrss*1024,
                    these_are_not_aggregate_group_memory_measurements=True)
        if TASK.is_dir() and not (TASK/'PREPARATION.json').exists():
            body=encoded(PREP)
            need(len(body)<=1 << 20,'bounded preparation receipt')
            with (TASK/'PREPARATION.json').open('xb') as stream:stream.write(body)
        print(json.dumps({'schema':PREP['schema'],'complete':PREP['complete'],'exit_code':status,
                          'failure_type':PREP.get('exception_type'),'failure':PREP.get('exception')},sort_keys=True))
    raise SystemExit(status)


if __name__=='__main__':
    main()
