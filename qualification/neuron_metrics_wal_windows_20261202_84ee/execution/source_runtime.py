import json, hashlib, subprocess
import validate as v
import complete_inputs as q

candidate=json.loads((v.EV/'candidate-metadata.json').read_text())
receipt=json.loads((v.EV/'focused-original-test-after-fixtures.json').read_text())
if receipt['exit_code']!=0: raise SystemExit('Focused original test has not passed; retain its flaky history')
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=v.ROOT,text=True).strip()
if head!=candidate['tested_source_head']: raise SystemExit('Candidate head changed')
_,changes=q.snapshot('complete-inputs-before-runtime-build')
if changes: raise SystemExit('Qualified inputs changed '+repr(changes))
v.run('source-runtime-build',['cargo','build','--locked','-p','codex-cli','--bin','codex','-p','codex-code-mode-host','--bin','codex-code-mode-host'],v.ROOT/'codex-rs')
binaries={}
for name in ['codex','codex-code-mode-host']:
    binary=v.TARGET/'debug'/name
    if not binary.is_file(): raise SystemExit('Missing source-built fixture '+name)
    binaries[name]={'path':str(binary),'sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'bytes':binary.stat().st_size,'source_head':head}
(v.EV/'source-runtime-binaries.json').write_text(json.dumps(binaries,indent=2)+'\n')
print(json.dumps({'source_runtime_binaries':binaries}),flush=True)
_,changes=q.snapshot('complete-inputs-after-runtime-build')
if changes: raise SystemExit('Source changed during runtime build '+repr(changes))
v.run('source-runtime-version',[str(v.TARGET/'debug/codex'),'--version'],v.ROOT/'codex-rs')
