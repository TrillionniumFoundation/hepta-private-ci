"""Produce a reproducible static transport package from the pre-run manifest."""
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
DOC = HERE.parents[2]/'research/hcsn_cell_u32_hia_20261229'
def digest(b):
    return hashlib.sha256(b).hexdigest()


def material(main,research):
    sources=json.loads((DOC/'SOURCES.json').read_bytes())['inputs']
    table={'interval.py':HERE/'interval.py','SOURCES.json':DOC/'SOURCES.json','PRE_RUN.json':DOC/'PRE_RUN.json'}
    for k,item in sources.items():
        source=main if item['snapshot']=='main' else research
        table[k]=source/item['path']
    return {k:p.read_bytes() for k,p in sorted(table.items())}


def prepare(main,research):
    files = material(main,research)
    science = (HERE/'science.py').read_bytes()
    launcher = (HERE/'launch.py').read_bytes()
    lock = (DOC/'FREEZE.json').read_bytes()
    spec = json.loads(lock)
    if (spec['science_sha256'] != digest(science) or spec['launch_sha256'] != digest(launcher)
            or spec['builder_sha256'] != digest(Path(__file__).read_bytes())
            or spec['files'] != {k:{'bytes':len(v),'sha256':digest(v)} for k,v in files.items()}):
        raise ValueError('changed frozen package')
    files.update({'science.py':science,'FREEZE.json':lock})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for k,b in sorted(files.items()):
            zi = zipfile.ZipInfo(k,(2026,12,29,0,0,0))
            zi.create_system = 3
            zi.external_attr = 0o100600 << 16
            z.writestr(zi,b,compress_type=zipfile.ZIP_STORED)
    blob = buf.getvalue()
    data = base64.b85encode(blob)
    return launcher+b'\nsys.exit(launch('+repr(data).encode()+b',"'+digest(blob).encode()+b'"))\n'


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('build.py MAIN_ROOT RESEARCH_ROOT > job.py')
    sys.stdout.buffer.write(prepare(*map(Path,sys.argv[1:])))
