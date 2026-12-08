"""Restore an absent reader from pinned existing source; no model evaluation."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

plan=json.load(sys.stdin)
root=Path(plan['output_root']);out=root/'reader-rebuild';out.mkdir(mode=0o700,exist_ok=False)
(out/'PLAN.json').write_text(json.dumps(plan,sort_keys=True,indent=2)+'\n')
start=time.perf_counter();result={'schema':'hepta.absent-reader-pinned-rebuild.v1','model_evaluations':0,
    'source_modified':False,'failed_primary_preserved':True,'status':'running'}
try:
    for pin in plan['inputs']:
        p=Path(pin['path']);assert p.stat().st_size==pin['bytes'] and digest(p)==pin['sha256'],str(p)
    compiler=subprocess.run([plan['rustc'],'+1.95.0','-Vv'],capture_output=True,check=True,text=True,timeout=10)
    assert compiler.stdout==plan['compiler'],compiler.stdout
    target=out/'target'
    cmd=[plan['cargo'],'+1.95.0','build','--manifest-path',plan['manifest'],'--target-dir',str(target),
         '--locked','--offline','--release','--jobs','1']
    env=dict(os.environ,CARGO_NET_OFFLINE='true',CARGO_BUILD_JOBS='1')
    completed=subprocess.run(cmd,capture_output=True,env=env,timeout=120)
    (out/'build.stdout').write_bytes(completed.stdout);(out/'build.stderr').write_bytes(completed.stderr)
    result.update(exit_code=completed.returncode,compiler=compiler.stdout,argv=cmd)
    assert completed.returncode==0,'locked offline build failed'
    binary=target/'release/fit53-b49-native-reader'
    result.update(binary_path=str(binary),binary_bytes=binary.stat().st_size,binary_sha256=digest(binary),
                  original_binary_identity_recovered=digest(binary)==plan['original_binary_sha256'])
    for pin in plan['inputs']:assert digest(pin['path'])==pin['sha256']
    result['status']='succeeded'
except BaseException as e:
    result.update(status='failed',error=repr(e))
finally:
    result['wall_seconds']=time.perf_counter()-start
    (out/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps(result,sort_keys=True))
if result['status']!='succeeded':raise SystemExit(2)
