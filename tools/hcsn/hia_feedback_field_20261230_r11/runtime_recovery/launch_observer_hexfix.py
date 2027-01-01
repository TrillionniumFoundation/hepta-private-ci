"""Launch exactly the frozen observer qualifier after checking its raw source bytes."""
import hashlib
import json
from pathlib import Path
import sys

EXPECTED = "a2ddeab4a8de9d3929395338f02fd0e6ec1de8a74bc9284a36919fcf354ac75a"
path = Path.home() / "work/hcsn-audit-3c210f35677b/process_record_observer_ee6104_v1/qualify_observer_hexfix.py"
raw = path.read_bytes()
actual = hashlib.sha256(raw).hexdigest()
if actual != EXPECTED:
    raise ValueError("Frozen qualifier SHA256 differs before startup")
print(json.dumps({"schema":"hepta.hcsn.observer.qualifier-launch.v1","qualifier_sha256":actual,"source_check":"passed","tests_started":False}), flush=True)
sys.argv = [str(path), "eaf45dd8dc21f0277a4a38c2da1924c83618e25c95926003e2767ad4a808eb9e"]
scope = {"__name__":"__main__","__file__":str(path)}
exec(compile(raw, str(path), "exec"), scope, scope)
