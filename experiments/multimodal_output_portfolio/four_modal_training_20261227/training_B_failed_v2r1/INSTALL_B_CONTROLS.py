from pathlib import Path
import base64, hashlib, json, os, resource
resource.setrlimit(resource.RLIMIT_AS, (134217728,134217728))
resource.setrlimit(resource.RLIMIT_CPU, (20,25))
ROOT = Path('/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r1')
PACKET = ROOT/'normal_target_release/B_CONTROL_INSTALL_PACKET.json'
raw = PACKET.read_bytes()
assert len(raw) == 609293 and hashlib.sha256(raw).hexdigest() == '69c8a6d5c86b1071c4c09ec9601d4c2df69df2110ac4a9f4eaac150db50b8de3'
obj = json.loads(raw)
assert obj['schema'] == 'ndu.modal4.private-operator-original-install-packet.v1'
assert len(obj['files']) == 24
assert ROOT.is_dir() and not ROOT.is_symlink()
(ROOT/'normal_B').mkdir(exist_ok=False)
rows=[]
for row in obj['files']:
    p=Path(row['path'])
    assert p.parent in (ROOT,ROOT/'normal_target_release',ROOT/'normal_B')
    assert not any(x.is_symlink() for x in (p,*p.parents)) and not p.exists()
    b=base64.b64decode(row['data_base64'],validate=True)
    assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b
    rows.append({k:row[k] for k in ('path','bytes','sha256')})
result={'schema':'ndu.modal4.B-controls-installed.v1','passed':True,'files':rows,
 'scientific_calls':0,'source_target_file_reads':0,'private_raw_tool_originals_installed':20,
 'raw_tool_originals_byte_copies_only':True}
p=ROOT/'ROOT_B_CONTROLS_INSTALL.original.json'
with p.open('xb') as f:f.write((json.dumps(result,sort_keys=True)+'\n').encode());f.flush();os.fsync(f.fileno())
print(json.dumps(result,sort_keys=True))
