"""Pack only public, already revealed Fremont development examples for a T4 survey."""
from base64 import b64encode
import json
from pathlib import Path
import struct
import sys
import zlib

from deferred_check import HERE,wire
from fremont_reference import YEARS,amount,direct,recorded
from hour_numeric import Kernel,scoring
from scale_audit import check
from settle_split_check import digest


def export(source,binary,target):
    check(not target.exists())
    lib = Kernel(binary)
    try:
        packed = bytearray()
        for year in YEARS:
            rows = sorted(t for g in direct(source,year,"C")[0] for t in g)
            d = {t[0]:amount(t) for t in rows}
            daily = scoring([(s,x) for s,x,y in rows],[(28,0,16)],lib)
            check(len(daily)==115 and all(len(g)==24 for g in daily))
            for group in daily:
                for key,s in sorted((-v[1],s) for s,v in group):
                    packed.extend(struct.pack("<HH",(1023-key)//1024,d[s]))
        limits = recorded("hour_pace.json")["blocks"]
        flat = [limits[t]["constant"] for t in ("early","late")]
        quota = [flat[0][k]+flat[1][k] for k in ("old","pacing")]+[[690]*12]
        args = dict(data=b64encode(zlib.compress(packed,9)).decode(),checksum=digest(packed),quota=quota)
        raw = (HERE/"hour_device.py").read_bytes()
        stub = raw.replace(b"PAYLOAD = None",b"PAYLOAD = "+wire(args).strip())
        check(len(raw)<len(stub)<256*1024 and stub.count(b"PAYLOAD = {")==1)
        with target.open("xb") as f:
            f.write(stub)
        return dict(input_sha256=digest(packed),bytes=len(packed),quota=quota,native=lib.calls,
                    source=digest(raw),job=digest(stub),length=len(stub))
    finally:
        lib.close()


if __name__=="__main__":
    print(json.dumps(export(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
