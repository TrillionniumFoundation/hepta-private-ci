"""Derive proof hooks without changing the pinned instruction semantics."""
import difflib,hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
raw=(root/'model_x64.py').read_bytes()
expected='6944922a449bb9bc2409638118896b7b1613c0c0b1f6e75dae0cd78f24345701'
if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('base model identity')
original=source=raw.decode()
def replace(old,new,count=1):
 global source
 if source.count(old)!=count:raise ValueError('patch count: '+old[:60])
 source=source.replace(old,new)
replace('    def memory(self, state, address, size, value=None):\n','    def caller_region_allowed(self, offset, size, write):\n        return False\n\n    def summarize_call(self, state, target, nextpc):\n        return False\n\n    def memory(self, state, address, size, value=None):\n')
replace('            allowed = low <= offset and offset + size <= (0 if write else 8)\n','            allowed = (low <= offset and offset + size <= (0 if write else 8)) or self.caller_region_allowed(offset, size, write)\n')
replace('    def run(self):\n','    def run(self, initial_state=None):\n')
replace('        pending = [initial]\n','        pending = [initial if initial_state is None else initial_state]\n')
replace('memory=state.memory))','memory=state.memory, state=state.fork(state.pc, state.path)))',2)
replace('                        break\n                    if self.acyclic_scalar_calls:\n','                        break\n                    if self.summarize_call(state, target, nextpc):\n                        state.pc = nextpc\n                        continue\n                    if self.acyclic_scalar_calls:\n')
output=root/'model_x64_composed.py'
if output.exists():raise ValueError('refuse to replace frozen model')
output.write_text(source)
(root/'MODEL_COMPOSITION_HOOKS.patch').write_text(''.join(difflib.unified_diff(original.splitlines(True),source.splitlines(True),fromfile='model_x64.py',tofile='model_x64_composed.py')))
manifest={'base_model_sha256':expected,'derived_model_sha256':hashlib.sha256(source.encode()).hexdigest(),'generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'changes':['optional initial state','caller-region hook default false','call-summary hook default false','terminal state snapshots'],'instruction_semantics_changed':False,'qualification_scope':'Each non-default hook requires separate frame and call-precondition proofs.'}
(root/'MODEL_COMPOSITION_PROVENANCE.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
print(json.dumps(manifest))
