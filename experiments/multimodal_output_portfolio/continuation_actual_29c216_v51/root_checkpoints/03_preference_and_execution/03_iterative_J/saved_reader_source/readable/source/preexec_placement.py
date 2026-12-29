"""One exact CPU23 pre-exec ABI; no general wrapper or output filtering."""
import json
from inert_json import parse_json
from reader_io import require, same, pin

CPU = 23
OUTER_PYTHON = '/usr/bin/python3'
WRAPPER_PIN = {'bytes':508,'sha256':'c7f9bbf4a84bb1eab6c2dd856b5eb3457a4c639696cb0549a7af4dc15f7e9c67'}
WRAPPER = '''import os, sys, json
core = int(sys.argv[1])
available = os.sched_getaffinity(0)
if core not in available:
    raise RuntimeError("Requested independent reader CPU unavailable")
os.sched_setaffinity(0, {core})
if os.sched_getaffinity(0) != {core}:
    raise RuntimeError("Reader CPU placement did not persist")
print(json.dumps({"schema": "ndu.reader.preexec-placement.v1", "cpu": core, "pid": os.getpid(), "available_count": len(available)}, sort_keys=True), flush=True)
os.execv(sys.argv[2], sys.argv[2:])
'''


def exact_request(direct):
    require(pin(WRAPPER.encode('utf8'))==WRAPPER_PIN, 'Exact historical pre-exec source bytes')
    wrapped=dict(direct)
    wrapped['executable']=OUTER_PYTHON
    wrapped['args']=['-I','-B','-S','-c',WRAPPER,str(CPU),direct['executable'],*direct['args']]
    require({k:v for k,v in wrapped.items() if k not in ('executable','args')}==
            {k:v for k,v in direct.items() if k not in ('executable','args')},
            'No changed cwd/key/environment/resource field in the exact wrapper')
    return wrapped


def stdout(raw, receipt):
    require(type(raw) is bytes and len(raw)<=2<<20, 'Complete bounded original producer stdout')
    lines=raw.split(b'\n')
    require(len(lines)==3 and lines[-1]==b'' and all(lines[:2]),
            'Exactly one placement line and one receipt line, each newline terminated')
    placement=parse_json(lines[0])
    require(type(placement) is dict and set(placement)=={'schema','cpu','pid','available_count'}
            and placement['schema']=='ndu.reader.preexec-placement.v1'
            and type(placement['cpu']) is int and placement['cpu']==CPU
            and type(placement['pid']) is int and placement['pid']>0
            and type(placement['available_count']) is int and placement['available_count']>=1,
            'The fixed CPU23 placement schema and actual positive integer observations')
    require(lines[0]==json.dumps(placement,sort_keys=True,allow_nan=False).encode('utf8'),
            'Exact wrapper stdout serialization, with no suppressed text')
    require(same(parse_json(lines[1]),receipt)
            and lines[1]==json.dumps(receipt,sort_keys=True,allow_nan=False).encode('utf8'),
            'Exact original producer receipt serialization and complete value')
    return {'cpu':CPU,'wrapper':WRAPPER_PIN,'placement':placement,
            'placement_line':pin(lines[0]+b'\n'),'receipt_line':pin(lines[1]+b'\n'),
            'complete_stdout':pin(raw),'additional_stdout_bytes':0,
            'pid_compared_to_unavailable_START_pid_field':False}
