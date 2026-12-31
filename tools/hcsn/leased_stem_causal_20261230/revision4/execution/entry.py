"""Run the full frozen V4 study and collect outputs without replacing files."""
from pathlib import Path
import hashlib
import json
import platform
import resource
import runpy
import sys
import time
import zipfile

BASE=Path('/home/qian-qi/hepta-cell-audit-fa4e20ba-causal-v4')
ROOT=BASE/'checkout'
OUTPUT=BASE/'science_v4_run_v1'
BUNDLE='7cb771b80d4cc314ca3edae0aae04eb4748f3b652c28fbb804b24dfb626bec6a'
wall,cpu=time.perf_counter(),time.process_time()
archive=(BASE/'source_bundle.zip').read_bytes()
assert hashlib.sha256(archive).hexdigest()==BUNDLE
with zipfile.ZipFile(__import__('io').BytesIO(archive)) as z:
    expected={name:hashlib.sha256(z.read(name)).hexdigest() for name in z.namelist()}
assert all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest for name,digest in expected.items())
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT))
sys.argv=['tools.hcsn.leased_stem_causal_20261230.revision4.run','--output',str(OUTPUT),
          '--progress-artifact',str(BASE/'progress_v4.json')]
success=False
try:
    runpy.run_module('tools.hcsn.leased_stem_causal_20261230.revision4.run',run_name='__main__')
    success=True
finally:
    after=all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest for name,digest in expected.items())
    if OUTPUT.exists():
        with zipfile.ZipFile(BASE/'RESULTS.zip','x',compression=zipfile.ZIP_DEFLATED) as z:
            for path in sorted(OUTPUT.iterdir()):
                if path.is_file():z.writestr(path.name,path.read_bytes())
        if (OUTPUT/'RESULT.json').exists():
            with open(BASE/'RESULT.json','xb') as stream:stream.write((OUTPUT/'RESULT.json').read_bytes())
    result=dict(schema='hepta.leased-physical-readout.rog-execution.v1',execution_complete=success,
        source_bundle_sha256=BUNDLE,source_bytes_verified_before=True,source_bytes_verified_after=after,
        source_files_including_theory=len(expected),wall_seconds=time.perf_counter()-wall,
        cpu_seconds=time.process_time()-cpu,peak_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        platform=platform.platform(),python=sys.version,
        scope='Actual one-process ROG launcher accounting;not Colab/provider attestation or whole-system cost proof')
    with open(BASE/'EXECUTION.json','x',encoding='utf-8') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    if not after:raise AssertionError('source bytes changed during execution')
