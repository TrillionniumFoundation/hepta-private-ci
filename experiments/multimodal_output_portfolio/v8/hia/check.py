"""Verify the exact Q32 Bellman step and its composition using a pinned HIA toolchain."""
import ctypes
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import numpy as np
from generate import source, WEIGHTS, ROW, TAIL

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'control'))
from recourse import TILES, late_actions


def build(backend,tmp,record):
    pins=json.loads((HERE.parents[1]/'v7/runtime/hia_blobs.json').read_bytes())
    for file,digest in pins.items():
        assert '..' not in Path(file).parts and not Path(file).is_absolute()
        raw=(backend/file).read_bytes()
        assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==digest
        (tmp/file).parent.mkdir(exist_ok=True,parents=True)
        (tmp/file).write_bytes(raw)
    sys.path.insert(0,str(tmp))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import execute_program
    from hepta.hia_program_native import build_program_machine
    assert source==(HERE/'revise.hia').read_bytes()
    program=assemble_program(source)
    path=tmp/'revise.so'
    res=build_program_machine(program,path,linker='ld')
    flags=res['claims']
    assert flags['direct_machine_code'] and not flags['fallback_used'] and flags['standalone_core_reverified']
    assert res['exports']==['revise'] and hashlib.sha256(path.read_bytes()).hexdigest()==res['artifact_sha256']
    record['compiler']={k:res[k] for k in ('target','machine_text_bytes','core_sha256',
                                           'artifact_sha256','implementation_sha256')}
    record['compiler'].update(blobs=len(pins),source_sha256=hashlib.sha256(source).hexdigest())
    raw=ctypes.CDLL(str(path)).revise
    raw.argtypes=[ctypes.c_int64]*17
    raw.restype=ctypes.c_int64
    def call(args,check=False):
        assert len(args)==17 and all(type(x)==int and -(1<<63)<=x<(1<<63) for x in args)
        y=raw(*args)
        record['machine']+=1
        if check:
            result=execute_program(program,'revise',args)
            assert result['status']=='returned' and result['values']==[y]
            record['vm']+=1
        return y
    return call


def audit(backend):
    with tempfile.TemporaryDirectory() as tmp:
        record=dict(vm=0,machine=0)
        call=build(backend,Path(tmp),record)
        assert call([0]+[0]*9+[-1]*7,True)==0
        print(json.dumps(record))


if __name__=='__main__':
    audit(Path(sys.argv[1]))
