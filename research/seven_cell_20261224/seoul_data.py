"""Owner view split for UCI Seoul 560. Never export counts, names or future labels in inputs."""
import csv
from datetime import datetime,timedelta
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import zipfile

ZIP = "139e9908f0a3544bb222386855c9ce107e96467306bb8e4ce936aab59e7baac4"
CSV = "373339b71a8935d69e9af0abf26a70744632119862eeb3919efb389a7b749c60"


def require(ok):
    if not ok:
        raise ValueError("Seoul data identity")


def packet(archive,part):
    buf = Path(archive).read_bytes()
    require(sha256(buf).hexdigest()==ZIP)
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        raw = z.read("SeoulBikeData.csv")
    require(sha256(raw).hexdigest()==CSV)
    rows = list(csv.reader(io.StringIO(raw.decode("latin-1"))))[1:]
    require(len(rows)==8760 and all(len(r)==14 and r[-2] in ("Holiday","No Holiday")
                                    and r[-1] in ("No","Yes") for r in rows))
    def target(i):
        return int(int(rows[i+1][1])>=700)
    if part=="outcomes":
        return dict(archive=ZIP,y=[target(i) for i in range(4320,8759)])
    require(part=="inputs")
    stamps = [datetime.strptime(r[0],"%d/%m/%Y")+timedelta(hours=int(r[2])) for r in rows]
    gaps = [i for i in range(8759) if stamps[i+1]-stamps[i]!=timedelta(hours=1)]
    def key(i):
        r,t = rows[i],stamps[i]
        require(t.hour==int(r[2]))
        w = int(t.weekday()<5 and r[-2]=="No Holiday")
        return 4*t.hour+2*w+int(Decimal(r[3])>=15)
    return dict(archive=ZIP,csv=CSV,gaps=gaps,service_off=sum(r[-1]=="No" for r in rows),
                target_off=[sum(rows[i+1][-1]=="No" for i in range(a,b))
                            for a,b in [(0,2880),(2880,4320),(4320,8759)]],
                times=[str(stamps[i]) for i in (0,2880,4320,8759)],
                keys=[key(i) for i in range(8759)],train=[target(i) for i in range(4320)])


if __name__=="__main__":
    print(json.dumps(packet(*sys.argv[1:]),separators=(",",":"),sort_keys=True))
