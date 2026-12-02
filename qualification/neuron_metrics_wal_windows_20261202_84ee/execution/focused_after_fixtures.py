import json, subprocess, shutil
from pathlib import Path
import validate as v
import qualified_inputs as q

previous=json.loads((v.EV/'focused-original-test.json').read_text())
if previous['exit_code']!=101: raise SystemExit('Expected preserved first compile/setup failure')
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=v.ROOT,text=True).strip()
candidate=json.loads((v.EV/'candidate-metadata.json').read_text())
if head!=candidate['tested_source_head']: raise SystemExit('Candidate source changed')
_,changes=q.snapshot('qualified-inputs-before-focused-retry')
if changes: raise SystemExit('Qualified inputs changed '+repr(changes))
v.run('io-before-focused-after-fixtures',['vmstat','1','3'])
(v.EV/'io-pressure-before-focused-after-fixtures.txt').write_text(Path('/proc/pressure/io').read_text())
code=v.run('focused-original-test-after-fixtures',['just','test','--locked','-p','codex-hepta-infer-worker-host','-E','test(full_metrics_wal_rejects_batch_before_backend)','--test-threads','2'],v.ROOT/'codex-rs',required=False)
junit=v.TARGET/'nextest/local/junit.xml'
if junit.is_file(): shutil.copy2(junit,v.EV/'focused-original-test-after-fixtures.junit.xml')
_,changes=q.snapshot('qualified-inputs-after-focused-retry')
if changes: raise SystemExit('Qualified inputs changed '+repr(changes))
raise SystemExit(code)
