"""Binary-only view of River Elec2 in published order. Do not pass any covariates."""
import csv
from hashlib import sha256
import io
from pathlib import Path
import sys
from urllib.request import urlopen
import zipfile

from lineage_source import check,digest,wire

URL="https://maxhalford.github.io/files/datasets/electricity.zip"
N=45312
BYTES=714469
ETAG='"6b2ae3a0-ae6e5"'


def read(src):
    if not src.exists():
        with urlopen(URL,timeout=90) as res:
            check(res.status==200 and res.geturl()==URL)
            check(res.headers.get("ETag")==ETAG)
            raw=res.read(BYTES+1)
        check(len(raw)==BYTES)
        with src.open("xb") as stream:
            stream.write(raw)
    raw=src.read_bytes()
    check(len(raw)==BYTES)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        name,=[p for p in z.infolist() if p.filename=="electricity.csv"]
        check(name.file_size==3091689)
        plain=z.read(name)
    rows=csv.DictReader(io.StringIO(plain.decode("utf-8-sig")))
    check(len(rows.fieldnames)==len(set(rows.fieldnames))==9 and "class" in rows.fieldnames)
    values=[]
    for row in rows:
        check(None not in row and row["class"] in ("UP","DOWN"))
        values.append(int(row["class"]=="UP"))
    check(len(values)==N)
    return tuple(values),dict(archive=sha256(raw).hexdigest(),csv=sha256(plain).hexdigest(),
                              n=N,classes=digest(values))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(read(Path(sys.argv[1]))[1]))
