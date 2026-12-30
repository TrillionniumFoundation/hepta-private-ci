"""Check the fixed public action set by inspecting upstream declarations, without loading the simulator."""
import ast,subprocess,sys
from model import *
pin='d92229001ad574251e4696545abcae1e74c3edaf'
names=set()
for domain,oid in [('airline','c7726b561aeab186c4c2a5386604230c4a92542f'),('retail','4f862f0325bb2b8e9b7b795bbb8485e154a77327')]:
    body=subprocess.check_output(['git','-C',sys.argv[1],'show',pin+':src/tau2/domains/'+domain+'/tools.py'])
    assert hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()==oid
    names.update(v.name for v in ast.walk(ast.parse(body)) if isinstance(v,ast.FunctionDef))
assert set(TOOLS[1:])<=names
missing={}
for f,groups,te in w.splits(True):
    extra=set(range(1,27))-{t for r in np.concatenate(groups) for t in seq[r]}
    if extra:missing[f]=sorted(extra)
assert missing=={3:[13],8:[13],11:[17],13:[13],18:[13]}
