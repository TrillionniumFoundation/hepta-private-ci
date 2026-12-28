"""Accept reruns with changed wall times only. Every non-timing field remains pinned."""
from hashlib import sha256
import json
from massive_panel import body,require

FROZEN="8bbd8c66268f078c3641871331dce3603f146bcc05633b0f753ce81d149a47e6"
CANON="9de8cfff46877bf9c2e07523345e9dd57ad23a7c86636ec6306a10232a8f0758"


def verified(raw):
    record=json.loads(raw)
    require(raw==body(record)+b"\n","canonical result")
    for panel in record["panels"].values():
        times=panel.pop("elapsed_ns")
        require(set(times)=={"main","alt","noedge","fixed","full"} and
                all(type(t) is int and t>0 for t in times.values()),"durations")
    require(sha256(body(record)).hexdigest()==CANON,"changed non-timing result")
    return record["panels"]
