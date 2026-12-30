"""Restore CP39 complete directory archives from contiguous unchanged parts."""
from pathlib import Path
import hashlib,json,io,zipfile
root=Path(__file__).resolve().parent.parent
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
for index_path in sorted(root.glob('*/DIRECTORY.json')):
    index=json.loads(index_path.read_bytes());parts=[];offset=0
    for part in index['parts']:
        raw=(root/part['path']).read_bytes()
        assert pin(raw)=={k:part[k] for k in ('bytes','sha256')} and part['offset']==offset
        parts.append(raw);offset+=len(raw)
    raw=b''.join(parts);assert pin(raw)==index['archive']
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert len(z.namelist())==len(set(z.namelist()))==index['member_count'] and z.testzip() is None
        assert {n:pin(z.read(n)) for n in z.namelist()}==index['members']
    out=index_path.parent/'COMPLETE_DIRECTORY.zip'
    assert not out.exists() or out.read_bytes()==raw
    out.write_bytes(raw)
    print(out.name,index['member_count'],index['archive'])
