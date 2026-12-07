import base64,builtins,hashlib,importlib.metadata,json,os,platform,sys
from pathlib import Path
root=Path(__file__).resolve().parent
libdir=root/'venv/lib/python3.12/site-packages/z3/lib'
builtins.Z3_LIB_DIRS=[str(libdir)]
import z3
from hepta import hia_safe_core as sc
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert importlib.metadata.version('z3-solver')=='4.15.4.0'
assert digest(z3.z3.__file__)=='928428b680721433616cd2ca6662c1ada979f4f322ccdd3825b09b5237dc7f26'
assert digest(z3.z3core.__file__)=='801867d32d0eb6525c00a3dfeff2a877590c74fc0cb776d6cde1d4e7b8aa6d7f'
function=z3.z3core.Z3_get_version.__defaults__[0].f
libraries=[item for item in function._objects.values() if hasattr(item,'_name')]
assert len(libraries)==1
lib=Path(libraries[0]._name).resolve(strict=True)
assert lib.parent==libdir.resolve()
expected=base64.urlsafe_b64decode('VtmXe5J2vLjNqZc6FAWPyqnzv-4U7VdAi5-qzXbU2PM'+'=').hex()
assert digest(lib)==expected and lib.stat().st_size==22597712
assert digest(sc.__file__)=='e5b5bc6d495a42b9373270c28b6969e0223c622091220780aa14a2fa5a0e6ba5'
manifest=json.loads((root/'INPUT_MANIFEST.json').read_text())
for row in manifest['files']:assert digest(root/row['path'])==row['sha256']
for row in manifest['source_files']:assert digest(root/'source/hepta'/row['path'])==row['sha256']
zdir=Path(z3.__file__).parent
record={'schema':'hepta.research.isolated-proof-dependencies.v1',
 'scope':'Separate direct-validator attempt; not a HIA MCP proof receipt',
 'python':{'executable':sys.executable,'version':sys.version,'implementation':platform.python_implementation()},
 'explicit_environment':{k:os.environ.get(k) for k in ('PYTHONPATH','PYTHONDONTWRITEBYTECODE','Z3_LIBRARY_PATH')},
 'library_selection':{'method':'documented z3core builtins.Z3_LIB_DIRS hook in this isolated process','directories':builtins.Z3_LIB_DIRS},
 'z3_package_version':importlib.metadata.version('z3-solver'),'z3_runtime_version':z3.get_version_string(),'z3_full_version':z3.get_full_version(),
 'loaded_library':{'path':str(lib),'bytes':lib.stat().st_size,'sha256':digest(lib)},
 'z3_python_files':[{'path':str(p.relative_to(root)),'sha256':digest(p),'bytes':p.stat().st_size} for p in sorted(zdir.glob('*.py'))],
 'validator_source_identity':sc._checker_source_identity(),
 'input_manifest_sha256':digest(root/'INPUT_MANIFEST.json'),
 'runner_sha256':digest(root/'run_proof_v2.py'),'protocol_sha256':digest(root/'PROOF_PROTOCOL_V2.json')}
with (root/'DEPENDENCY_MANIFEST_V2.json').open('x') as f:json.dump(record,f,indent=2);f.write('\n')
print(json.dumps(record,indent=2))
