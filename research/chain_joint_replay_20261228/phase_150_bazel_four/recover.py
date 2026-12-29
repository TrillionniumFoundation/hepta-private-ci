from pathlib import Path
import hashlib,base64
here=Path(__file__).resolve().parent
b=base64.b64decode(b''.join((here/('%02d.b64'%i)).read_bytes()for i in range(3)),validate=True)
if len(b)!=391919 or hashlib.sha256(b).hexdigest()!='927cb732c91fb35443e792ce4cf38c5727b8622c442916b8b48fcc16fc7129ca':
    raise ValueError('archive')
with open('bazelfinal125.zip','xb') as f:f.write(b)
print(len(b),hashlib.sha256(b).hexdigest())
