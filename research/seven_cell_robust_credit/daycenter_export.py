"""Compact numeric input from public historical pairs, derived after policy scoring."""
import base64
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import zlib

from daycenter import distance,train
from fremont_daily import check,days,wire

HERE = Path(__file__).resolve().parent


def encode(root):
    prior = json.loads((HERE/"daycenter_check.json").read_bytes())
    table = bytearray(b"DCT1")
    days_total = n = 0
    for year in range(2016,2025):
        a,b,c = (days(root,year,p) for p in "ABC")
        model = train(a+b)
        for m,d,t,*_ in model:
            table.extend(struct.pack("<HIQ",m,d,t))
        table.extend(struct.pack("<H",len(c)))
        days_total += len(c)
        baseline = prior["fixed"][str(year)]["gap"]
        count = 0
        for stamp,xs,ys in c:
            w = int(date.fromisoformat(stamp).weekday()>=5)
            table.extend(struct.pack("<BB",w,len(xs)))
            for (h,g,x),y in zip(xs,ys,strict=True):
                check(g == w*24+h)
                s = distance(model[g],x)
                table.extend(struct.pack("<BII",g,s,abs(x-y)))
            count += len(xs)
        check(count==baseline["labels"])
        n += count
    check(n==24840)
    return dict(schema="DCT1", bytes=len(table), days=days_total, n=n, sha256=sha256(table).hexdigest(),
                data=base64.b64encode(zlib.compress(table,9)).decode("ascii"))


if __name__ == "__main__":
    sys.stdout.buffer.write(wire(encode(Path(sys.argv[1]))))
