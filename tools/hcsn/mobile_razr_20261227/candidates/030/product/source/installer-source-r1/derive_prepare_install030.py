import ast,hashlib,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(raw):return hashlib.sha256(raw).hexdigest()
old=HERE.parent/'product029/prepare_install_binding029.py';raw=old.read_bytes()
assert len(raw)==4028 and sha(raw)=='efe806c739072e4b0ecd2042818ae82688e20dc917853bd131b05647d5c21866'
s=''.join(x if re.fullmatch('[0-9a-f]{64}',x) else x.replace('029','030') for x in re.split('([0-9a-f]{64})',raw.decode()))
s=s.replace('product030-flight-async-r1','product030-monitor-completion-r1')
candidate=(HERE/'install_hcsn_candidate030_functional_r1.py').read_bytes()
s=s.replace('68d9eb4c0b8d088e7b07cc0ca487384ce6b00c33766f799dd0de6e684752b847',sha(candidate)).replace('len(raw)!=39642','len(raw)!='+str(len(candidate)))
s=s.replace("'bytes':9880,'sha256':'e72c7d2341dd366b17d9c8ebe5c82ff2eff2bd64d9a7ac56ad73d176c1612d6e'","'bytes':10045,'sha256':'fc8015741ec9296d040788e3444e77a0361915693db2e8ecd4e1f8a3540a6df2'")
s=s.replace("'bytes':4157,'sha256':'9d936c7c117039d8afac5fe1053121e34f0154725de4452aea6b66ad76e0d7f8'","'bytes':4169,'sha256':'b66fe9a547fc51b7033285825748aff71a164588ac24363695ac57064421e487'")
a="current_release_state=i.RELEASE_STATE,current_release_quiescence=i.RELEASE_QUIESCENCE)";b="current_release_state=i.RELEASE_STATE,current_release_quiescence=i.RELEASE_QUIESCENCE,\n  accessibility_binding_gate=i.ACCESSIBILITY_MODULE,accessibility_restoration=i.ACCESSIBILITY_RESTORATION)"
assert s.count(a)==1;s=s.replace(a,b)
a="'state':i.decode(i.pinned(i.RELEASE_STATE)),'quiet':i.decode(i.pinned(i.RELEASE_QUIESCENCE))}"
b="'state':i.decode(i.pinned(i.RELEASE_STATE)),'quiet':i.decode(i.pinned(i.RELEASE_QUIESCENCE)),\n  'restore':i.decode(i.pinned(i.ACCESSIBILITY_RESTORATION))}"
assert s.count(a)==1;s=s.replace(a,b)
ast.parse(s);dest=HERE/'prepare_install_binding030.py';dest.write_text(s)
print(json.dumps({'bytes':len(s.encode()),'sha256':sha(s.encode()),'installer_bytes':len(candidate),'installer_sha':sha(candidate)}))
