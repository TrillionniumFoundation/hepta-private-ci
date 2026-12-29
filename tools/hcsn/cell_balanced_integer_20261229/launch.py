"""Read a sealed source ZIP, run offline on one CPU and emit a bounded ASCII receipt."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile


def launch(pack,expected):
    raw = base64.b85decode(pack)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('bundle')
    with tempfile.TemporaryDirectory(prefix='cell-') as temp:
        root = Path(temp).resolve()
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for k in z.namelist():
                path = root / k
                if root not in path.resolve().parents or path.exists():
                    raise ValueError('member')
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(z.read(k))
        env = dict(HOME=str(root),TMPDIR=str(root),PATH='/usr/bin:/bin',
                   PYTHONPATH=os.environ.get('PYTHONPATH',''),PYTHONNOUSERSITE='1',
                   PYTHONDONTWRITEBYTECODE='1',CUDA_VISIBLE_DEVICES='',OMP_NUM_THREADS='1',
                   MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
        start = time.perf_counter()
        try:
            p = subprocess.run([sys.executable,'-B','-s','science.py'],input=b'',capture_output=True,
                               cwd=root,env=env,timeout=180)
        except subprocess.TimeoutExpired:
            print(json.dumps({'timeout':True}))
            return 1
        try:
            data = json.loads(p.stdout)
        except Exception:
            data = {'malformed':True}
        data['run'] = dict(exit_code=p.returncode,seconds=time.perf_counter()-start,pack_sha256=expected,
                           stderr_bytes=len(p.stderr),stderr_sha256=hashlib.sha256(p.stderr).hexdigest())
        line = json.dumps(data,separators=(',',':'),allow_nan=False)
        path = Path('BALANCED_RECEIPT.json')
        with path.open('x') as out:
            out.write(line+'\n')
            out.flush()
            os.fsync(out.fileno())
        metadata = {k:v for k,v in data.get('report',{}).items() if k not in ('statuses','seal')}
        print(json.dumps(dict(result=path.name,bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                              run=data['run'],report=metadata,frames=data.get('frames'),error=data.get('error')),
                         allow_nan=False,sort_keys=True))
        return int(p.returncode!=0 or not data.get('report',{}).get('ok'))
