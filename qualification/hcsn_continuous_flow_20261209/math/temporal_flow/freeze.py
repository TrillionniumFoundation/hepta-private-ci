from pathlib import Path
from hashlib import sha256
from datetime import datetime,timezone
import json
here=Path(__file__).resolve().parent
files=[here/f for f in ('flow.py','oracle.py','qualify.py','PROTOCOL.md','freeze.py')]+[here.parent/'reflected_channel_parameter_jvp_v2.py']
pin=dict(sources={str(f.relative_to(here.parent)):sha256(f.read_bytes()).hexdigest() for f in files},
         utc=datetime.now(timezone.utc).isoformat())
path=here/'SOURCE_MANIFEST.json'
with path.open('x') as fp:json.dump(pin,fp,indent=2)
print(sha256(path.read_bytes()).hexdigest())
