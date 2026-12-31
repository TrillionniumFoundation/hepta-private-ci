import hashlib,json,os,runpy,sys,zipfile,traceback
from pathlib import Path
archive=Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])/'source_bundle.zip'
expected='92fc5a324bce7275c6bf282216659601bc54c29ab2e501094d1f5bcf5757df08'
if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected: raise RuntimeError('frozen bundle mismatch')
root=Path.cwd()
source=root/'causal_source'
source.mkdir(exist_ok=False)
with zipfile.ZipFile(archive) as z:
 for info in z.infolist():
  p=Path(info.filename)
  if p.is_absolute() or '..' in p.parts or not info.filename.startswith('tools/hcsn/'): raise RuntimeError('invalid source path')
 z.extractall(source)
sys.dont_write_bytecode=True
sys.path.insert(0,str(source))
output=root/'causal_output'
(root/'causal_progress.json').write_text(json.dumps({'phase':'source_verified','source_bundle_sha256':expected}))
sys.argv=['causal','--output',str(output),'--progress-artifact',str(root/'causal_progress.json')]
try:
 runpy.run_module('tools.hcsn.leased_stem_causal_20261230.run',run_name='__main__')
except BaseException:
 (root/'ENTRY_FAILURE.json').write_text(json.dumps({'execution_complete':False,'traceback':traceback.format_exc()}))
 raise
finally:
 with zipfile.ZipFile(root/'RESULTS.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  if output.exists():
   for p in sorted(output.rglob('*')):
    if p.is_file() and not p.is_symlink(): z.write(p,str(p.relative_to(output)))
 for name in ('RESULT.json','FAILURE.json'):
  if (output/name).exists():
   (root/'RESULT.json').write_bytes((output/name).read_bytes())
   break
