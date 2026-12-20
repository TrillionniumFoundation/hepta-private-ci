"""Pure byte staging for one fixed index3 Torch diagnostic; no science executes."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import zlib

TASK = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v5')
WIRE_PATH = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v5.STAGE_INPUT.json')
WIRE_PIN = {'bytes': 1046422, 'sha256': '65ef760a300a9faf3f4f4583f7d5b12847f33a657e7532428e07a483e6fc2988'}
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python'
PY_SHA = '665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a'
CHECKPOINT_SOURCE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-f32-desktop-20261218-v1/run_01/checkpoints/incumbent.f32le')
CHECKPOINT_PIN = {'bytes':3308492,'sha256':'677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8'}
START = time.monotonic()
READS, WRITES = {}, {}
OWNED = False
REPORT = {'schema':'hepta.two-stage-index3.torch-staging.v1','complete':False,
          'scientific_imports_or_execution':0,'subprocesses':0,'installation_performed':False}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def clock():
    need(time.monotonic()-START < 90 and time.process_time() < 18, 'bounded_byte_staging')

def sha(b):
    return hashlib.sha256(b).hexdigest()

def encoded(v):
    return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def parse(b):
    def unique(rows):
        out={}
        for k,v in rows:
            need(k not in out,'duplicate_json_key')
            out[k]=v
        return out
    return json.loads(b,object_pairs_hook=unique,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError('nonfinite_json')))

def safe(p):
    p=Path(p)
    need(p.is_absolute() and '..' not in p.parts,'absolute_path')
    need(not any(q.is_symlink() for q in [p,*p.parents]),'nofollow_path')
    return p

def stamp(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)

def read(p,pin,cap=4<<20):
    clock();p=safe(p)
    need(type(pin['bytes']) is int and 0<=pin['bytes']<=cap,'bounded_pin')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==pin['bytes'],'regular_input')
        b=f.read(pin['bytes']+1);z=os.fstat(f.fileno())
    need(stamp(a)==stamp(z)==stamp(p.lstat()) and len(b)==pin['bytes'] and sha(b)==pin['sha256'],'complete_stable_input')
    row={'bytes':len(b),'sha256':sha(b),'version':list(map(str,stamp(z)))}
    need(READS.setdefault(str(p),row)==row,'same_input_since_first_read')
    return b

def write(name,b,cap=4<<20,final=False):
    if not final:
        clock()
    rel=Path(name)
    need(type(b) is bytes and not rel.is_absolute() and rel.as_posix()==name and '..' not in rel.parts
         and name not in WRITES and len(b)<=cap,'bounded_new_output')
    need(sum(r['bytes'] for r in WRITES.values())+len(b)<=12<<20,'total_staged_file_cap')
    p=safe(TASK/rel)
    need(TASK in p.parents,'own_task_output')
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:
        need(f.write(b)==len(b),'complete_write');f.flush();os.fsync(f.fileno())
    pin={'bytes':len(b),'sha256':sha(b)}
    if not final:
        need(read(p,pin,cap)==b,'full_staged_readback')
    WRITES[name]=pin

def tool_pin(name):
    p=safe('/usr/bin/'+name);n=p.lstat().st_size
    need(0<n<=4<<20,'bounded_systemd_tool')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        b=f.read(n+1)
    pin={'path':str(p),'bytes':len(b),'sha256':sha(b)}
    read(p,pin)
    return pin

def main():
    global OWNED
    code=1
    try:
        for kind,lo,hi in [(resource.RLIMIT_AS,128<<20,128<<20),(resource.RLIMIT_CPU,20,21),
                           (resource.RLIMIT_FSIZE,4<<20,4<<20),(resource.RLIMIT_NOFILE,64,64),
                           (resource.RLIMIT_CORE,0,0)]:
            old=resource.getrlimit(kind)
            nh=hi if old[1]==resource.RLIM_INFINITY else min(hi,old[1])
            ns=min(lo,nh) if old[0]==resource.RLIM_INFINITY else min(lo,nh,old[0])
            resource.setrlimit(kind,(ns,nh))
        os.umask(0o077)
        if os.nice(0)<15:
            os.nice(15-os.nice(0))
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(100)
        p=argparse.ArgumentParser()
        p.add_argument('--source-sha256',required=True)
        p.add_argument('--input-sha256',required=True)
        args=p.parse_args()
        need(sys.platform=='linux' and sys.version_info[:3]==(3,12,3)
             and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
             and str(Path(sys.executable).resolve())==PYTHON,'fixed_copied_venv_interpreter')
        need(sys.orig_argv[1:6]==['-I','-S','-B','-u','-c'],'fixed_inline_stage_argv')
        source=sys.orig_argv[6].encode()
        need(len(source)<=32768 and sha(source)==args.source_sha256,'actual_stage_source_from_original_argv')
        need(args.input_sha256==WIRE_PIN['sha256'],'fixed_wire_argument_identity')
        raw=read(WIRE_PATH,WIRE_PIN,1<<20)
        need(len(raw)<=1<<20 and sha(raw)==args.input_sha256,'full_wire_input')
        wire=parse(raw)
        need(set(wire)=={'schema','compression','compressed','expanded','payload_base64'}
             and wire['schema']=='hepta.two-stage-index3.torch-stage-wire.v1'
             and wire['compression']=='zlib-single-stream','wire_schema')
        zipped=base64.b64decode(wire['payload_base64'],validate=True)
        need(len(zipped)==wire['compressed']['bytes']<=1<<20
             and sha(zipped)==wire['compressed']['sha256'],'compressed_identity')
        dec=zlib.decompressobj()
        body=dec.decompress(zipped,(2<<20)+1)
        need(dec.eof and not dec.unused_data and not dec.unconsumed_tail
             and len(body)==wire['expanded']['bytes']<=2<<20
             and sha(body)==wire['expanded']['sha256'],'single_bounded_expansion')
        conf=parse(body)
        need(set(conf)=={'schema','task_root','payloads','runner','science_input','checkpoint_source','checkpoint_pin'}
             and conf['schema']=='hepta.two-stage-index3.torch-stage-input.v1'
             and conf['task_root']==str(TASK) and conf['checkpoint_source']==str(CHECKPOINT_SOURCE)
             and conf['checkpoint_pin']==CHECKPOINT_PIN,'closed_stage_contract')
        read(PYTHON,{'bytes':8014048,'sha256':PY_SHA},16<<20)
        checkpoint=read(CHECKPOINT_SOURCE,CHECKPOINT_PIN)
        safe(TASK).mkdir(mode=0o700,exist_ok=False);OWNED=True
        write('STAGING_SOURCE.original.py',source,32768)
        write('STAGING_INPUT.original.json',body,2<<20)
        for name in ['inputs','provenance','tmp']:
            (TASK/name).mkdir(mode=0o700)
        rows=conf['payloads']
        need(len(rows)==len({x['name'] for x in rows})==21,'fixed21_payloads')
        for row in rows:
            need(row['encoding'] in ('utf-8','base64') and type(row['content']) is str,'payload_encoding')
            b=(row['content'].encode() if row['encoding']=='utf-8' else
               base64.b64decode(row['content'],validate=True))
            need(len(b)==row['bytes']<=1<<20 and sha(b)==row['sha256'],'inline_payload_identity')
            write(row['name'],b,1<<20)
        spec=parse(read(TASK/'INPUT.json',conf['science_input'],65536))
        read(TASK/'validate_index3.py',conf['runner'],65536)
        need(spec['state']=='FROZEN_FOR_ONE_REVIEWED_RUN'
             and spec['source_sha256']==conf['runner']['sha256']
             and len(spec['inputs'])==16,'frozen_scientific_inputs')
        expected={'INPUT.json','RUN.json','launch.py','validate_index3.py',
                  'provenance/constructor.RECEIPT.json','provenance/constructor.ROOT_NORMAL.json'}
        expected|={str(Path(r['path']).relative_to(TASK)) for k,r in spec['inputs'].items() if k!='checkpoint'}
        need({r['name'] for r in rows}==expected,'closed_staging_namespace')
        need(spec['inputs']['checkpoint']=={'path':str(TASK/'inputs/checkpoint_677d.f32le'),**CHECKPOINT_PIN},
             'same_full_checkpoint_destination')
        write('inputs/checkpoint_677d.f32le',checkpoint)
        for role,row in spec['inputs'].items():
            need(TASK in safe(row['path']).parents,'input_stays_in_task')
            read(row['path'],row,4<<20)
        tools={n:tool_pin(n) for n in ('systemd-run','systemctl')}
        py={'path':PYTHON,'bytes':8014048,'sha256':PY_SHA}
        read(PYTHON,py,16<<20)
        need(read(CHECKPOINT_SOURCE,CHECKPOINT_PIN)==checkpoint,'whole_original_checkpoint_postimage')
        env={'schema':'hepta.two-stage-index3.torch-staging-environment.v1','complete':True,
             'python_resolved':py,'carrier_python':sys.version,'tools':tools,
             'runner_sha256':conf['runner']['sha256'],'input_sha256':conf['science_input']['sha256'],
             'installation_performed':False,'scientific_imports_or_queries':0}
        write('environment.json',encoded(env),65536)
        for base,dirs,names in os.walk(TASK,followlinks=False):
            need(not any((Path(base)/n).is_symlink() for n in dirs),'no_directory_symlinks')
            for n in names:
                q=Path(base)/n;rel=q.relative_to(TASK).as_posix()
                need(rel in WRITES,'all_staged_files_recorded')
                read(q,WRITES[rel],4<<20)
        need(len(WRITES)==25,'exact_staging_count_before_report')
        need(read(WIRE_PATH,WIRE_PIN,1<<20)==raw,'whole_uploaded_wire_postimage')
        REPORT.update(complete=True,runner=conf['runner'],science_input=conf['science_input'],
                      originals=READS,staged_files=dict(WRITES),staged_count_before_report=len(WRITES),
                      staged_bytes_before_report=sum(v['bytes'] for v in WRITES.values()),
                      original_checkpoint_unchanged=True,wire_bytes=len(raw),wire_sha256=sha(raw),
                      wire_path=str(WIRE_PATH),wire_postimage_unchanged=True)
        code=0
    except BaseException as e:
        REPORT.update(exception_type=type(e).__name__,exception=str(e)[:1024])
    finally:
        REPORT.update(exit_code=code,cpu_seconds=time.process_time(),wall_seconds=time.monotonic()-START,
                      existing_prefix_never_reused=True,scientific_unit_not_started=True)
        try:
            if OWNED:
                write('STAGING.json',encoded(REPORT),262144,final=True)
        except BaseException as e:
            code=2
            print(json.dumps({'complete':False,'publication_error':type(e).__name__}))
        signal.alarm(0)
        print(json.dumps({'complete':REPORT['complete'] and code==0,'exit_code':code,
                          'failure':REPORT.get('exception'),'scientific_unit_started':False},sort_keys=True))
    raise SystemExit(code)

if __name__=='__main__':
    main()
