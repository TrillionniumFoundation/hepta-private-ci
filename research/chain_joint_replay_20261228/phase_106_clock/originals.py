"""Build a finite projection from already archived receipts. No machine path or job information."""
from pathlib import Path
import json,hashlib
D=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def get(f,h):
    b=(D/f).read_bytes()
    if sha(b)!=h:raise ValueError(f)
    return b
def extract():
    a=get('../logs/rog-s101release-succeeded.json','0572968a839429e3f0d38f06795347bf959e9dcceb70849c5c6c4a785e9580a5')
    v=json.loads(a)
    logs=v['output'].splitlines()
    case,=[json.JSONDecoder().raw_decode(line)[0]for line in logs if line.startswith('{"label": "normal"')]
    trees=[line.split()[1]for line in logs if line.startswith('tree ')]
    b=get('../inputs/receipts.json','ee9021672a54dd01ce705ef6596f41a8285e0a05998ce9dfd5673c7b1377e44a')
    m=json.loads(b)['chain']
    c=get('../../stage13/clock/native/s13clock-direct.log','cf547551d05cc7f8f7ed54af69f07a0d6da35d8ba3d03522fa7fc03a63e4cdb6')
    obj=json.loads(c.split(b'PON_LOCAL_RECEIVER_CLOCK ')[1].splitlines()[0])
    for t in obj['observed']:
        del t['marks'];t['reopen']=t['reopen']is not None
    digest=sha(json.dumps(obj,sort_keys=True,separators=(',',':')).encode())
    return dict(input_receipt=sha(b),chain={k:m[k]for k in ('dest','after','tree')},build_receipt=sha(a),normal=case,
        state=v['state'],exit=v['exit'],trees=trees,legacy_log=sha(c),legacy_business=digest)
if __name__=='__main__':print(json.dumps(extract(),sort_keys=True,indent=1))
