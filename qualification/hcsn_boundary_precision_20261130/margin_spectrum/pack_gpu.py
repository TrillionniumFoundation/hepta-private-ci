import json
from pathlib import Path
import sys
root=Path(__file__).resolve().parent
table=json.loads((root/"tables.json").read_text())
sender=json.loads((root/"conditioning.json").read_text())
payload={k:table[k] for k in ("full","center","scale")}
payload.update({k:sender[k] for k in ("low","high")})
Path(sys.argv[1]).write_text((root/"gpu_check.py").read_text()+"\nmain("+repr(payload)+")\n")
