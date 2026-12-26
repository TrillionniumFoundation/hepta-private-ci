"""Emit one provider script. A physical source file lets Triton read JIT lines."""
from pathlib import Path
import base64, zlib, sys
root=Path(__file__).resolve().parents[1]
sources=[]
for f,stop in [('theory/hx.py','    def channels('),('theory/contact.py','def indexed('),
               ('flow/kernel.py','def lag('),('sequence/fused.py',None),('sequence/byte.py',None)]:
    s=(root/f).read_text()
    if stop:s=s[:s.index(stop)]
    sources.append('\n'.join(l for l in s.splitlines() if not l.startswith(
        ('from .hx import','from theory.contact import','from flow.kernel import','from .fused import'))))
body='\n\n'.join(sources)
compile(body,'hcsn_byte.py','exec')
b=base64.b64encode(zlib.compress(body.encode(),9)).decode()
Path(sys.argv[1]).write_text('import base64,zlib,subprocess,sys,tempfile,pathlib\n'
    'with tempfile.TemporaryDirectory() as tmp:\n'
    '    path=pathlib.Path(tmp)/"hcsn_byte.py"\n'
    f'    path.write_bytes(zlib.decompress(base64.b64decode("{b}")))\n'
    '    subprocess.run([sys.executable,str(path)],check=True)\n')
