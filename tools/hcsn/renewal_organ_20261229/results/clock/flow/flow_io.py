"""Content-addressed receipts."""
import json,hashlib
def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(d,k,obj):
    b=(json.dumps(obj,indent=1,sort_keys=True,allow_nan=False)+'\n').encode()
    with (d/k).open('xb')as f:f.write(b)
    print(k,sha(b),flush=True)
