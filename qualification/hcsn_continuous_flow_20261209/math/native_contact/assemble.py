from pathlib import Path
import sys,hashlib
root,out=map(Path,sys.argv[1:])
here=Path(__file__).parent
pen=(root/'codex-rs/hepta-neuron/src/hcsn_pen_phase.rs').read_bytes()
assert hashlib.sha256(pen).hexdigest()=='3cefcb09577644c478134de35900db6a9030b2da1b0513a17fa40a4674d14c69'
s=(here/'main.rs').read_bytes()
for name,block in [(b'pen',pen),(b'edit',(here/'edit.rs').read_bytes())]:
    key=b'mod '+name+b';'
    assert s.count(key)==1
    s=s.replace(key,b'mod '+name+b' {\n'+block+b'\n}')
out.write_bytes(s)
print(hashlib.sha256(s).hexdigest())
