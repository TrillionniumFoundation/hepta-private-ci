"""Run the test-only static binding fixture without editing the measured example."""
from pathlib import Path
import hashlib,json,os,subprocess,tempfile
root=Path(__file__).resolve().parent
source=root/'hepta-neuron/examples/av_bridge.rs'
probe=source.with_name('av_bridge_binding_probe.rs')
append=root/'av_bridge_binding.inc'
data=source.read_bytes()+append.read_bytes()
with probe.open('xb') as out:out.write(data)
try:
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        cmd=['cargo','test','-j','1','--offline','--locked','--release','-p','codex-hepta-neuron','--example','av_bridge_binding_probe']
        p=subprocess.run(cmd,text=True,capture_output=True,cwd=root,env=dict(os.environ,TMPDIR=tmp,CARGO_NET_OFFLINE='true'),timeout=600)
    if p.returncode:raise RuntimeError(p.stdout[-600:]+p.stderr[-800:])
    print(json.dumps(dict(command=cmd,code=p.returncode,tests=p.stdout.strip().splitlines(),
          source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
          combined_sha256=hashlib.sha256(data).hexdigest()),indent=2))
finally:
    if probe.read_bytes()==data:probe.unlink()
