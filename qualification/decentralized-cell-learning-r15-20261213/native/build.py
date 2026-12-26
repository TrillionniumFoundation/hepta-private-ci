"""Compile the 14 learned operators via immutable upstream HIA sources."""
import ctypes
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent
COMMIT='15bcef428334d8af90779463bf1aab84e7480193'
PIN='research/cell-r10/hia/input/'
def sha(b):
    return hashlib.sha256(b).hexdigest()

def compiler(repo,tmp):
    def get(name,digest):
        data=subprocess.check_output(['git','-C',repo,'show',COMMIT+':'+PIN+name])
        if sha(data)!=digest:
            raise ValueError('compiler source checksum')
        return data
    manifest=json.loads(get('upstream.json','76047893e34e1f7fb1f1240d6fefee2b9d1b23d6410da4a6e0c5f2ea828ec529'))
    src=get('hia_sources.zip','3f5d78a3210af662ee8bb63bea6c6305aab8f6fd5e7831deee024f126ab017cb')
    with zipfile.ZipFile(io.BytesIO(src)) as z:
        for name,oid in manifest.items():
            b=z.read(name)
            if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!=oid:
                raise ValueError('compiler object checksum')
            path=tmp/name
            assert path.resolve().is_relative_to(tmp)
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_bytes(b)
    sys.path.insert(0,str(tmp))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    def compile_one(path,source):
        result=build_program_machine(assemble_program(source),path,linker='ld')
        assert result['claims']['direct_machine_code'] and not result['claims']['fallback_used']
        digest=sha(path.read_bytes())
        assert digest==result['artifact_sha256'] and result['exports']==['propose']
        f=ctypes.CDLL(str(path)).propose
        f.argtypes=[ctypes.c_uint32]
        f.restype=ctypes.c_uint32
        return f,digest
    return compile_one

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        comp=compiler(sys.argv[1],tmp)
        rules=json.loads((HERE.parent/'compose/operators.json').read_bytes())
        for j,(k,row) in enumerate(rules.items()):
            fn,d=comp(tmp/f'op{j}.so',('\n'.join(row['source'])+'\n').encode())
            print(k,fn(0),fn(65535),d[:10])
