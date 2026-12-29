from pathlib import Path
import hashlib,base64
here=Path(__file__).resolve().parent
b=base64.b64decode(b''.join((here/('%02d.b64'%i)).read_bytes()for i in range(2)),validate=True)
if len(b)!=157158 or hashlib.sha256(b).hexdigest()!='02db9a7329a043a8ffd42a697ee864ba52e3b404da3ae460f73adf8cb221fa81':
    raise ValueError('archive')
with open('clock-affine562.zip','xb') as f:f.write(b)
print(len(b),hashlib.sha256(b).hexdigest())
