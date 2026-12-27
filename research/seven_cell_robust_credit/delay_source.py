"""Use the declared Public Domain total and calendar field of each Seattle site."""
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HERE=Path(__file__).resolve().parent
DATA={r["id"]:r for r in json.loads((HERE/"delay_sites.json").read_bytes())}
CORE=("upms-nr8w","u38e-ybnc","4qej-qvrz","2z5v-ecg8")
CASES=[(s,y) for s in CORE for y in range(2016,2026)]
CASES.extend([("t8i6-tipf",y) for y in range(2023,2026)])
CASES.append(("m2yw-err8",2025))
SITES={s:(s,row["column"]) for s,row in DATA.items()}


def key(site,y,p):
    return f"{site}-{y}{p}"


def url(site,y,p):
    if (site,y) not in CASES or p not in ("A","B","C"):
        raise ValueError("unplanned source")
    clock=DATA[site]["time"]
    field=DATA[site]["column"]
    months=[f"{y}-01-01",f"{y}-05-01",f"{y}-09-01",f"{y+1}-01-01"]
    i="ABC".index(p)
    span=f"{clock} >= '{months[i]}T00:00:00.000' AND {clock} < '{months[i+1]}T00:00:00.000'"
    sel=clock if clock=="date" else clock+" as date"
    return "https://data.seattle.gov/resource/"+site+".csv?"+urlencode(
        {"$select":sel+","+field,"$where":span,"$order":clock,"$limit":"10000"})


def pin(raw,site):
    if len(raw)>1048576:
        raise ValueError("file size")
    rows=list(csv.reader(io.StringIO(raw.decode("ascii"))))
    if not rows or rows[0]!=["date",DATA[site]["column"]] or len(rows)>10000:
        raise ValueError("file schema")
    return dict(rows=len(rows)-1,bytes=len(raw),sha256=sha256(raw).hexdigest())


def fetch(path,parts):
    if parts not in ("AB","C"):
        raise ValueError("phase")
    path.mkdir(exist_ok=True)
    out={}
    for site,y in CASES:
        for p in parts:
            name=key(site,y,p)
            file=path/(name+".csv")
            if file.is_symlink():
                raise ValueError("unexpected input")
            if not file.exists():
                with urlopen(Request(url(site,y,p),headers={"User-Agent":"HeptaResearch/1.0"}),timeout=35) as r:
                    data=r.read(1048577)
                pin(data,site)
                with file.open("xb") as f:
                    f.write(data)
            out[name]=pin(file.read_bytes(),site)
    return out


if __name__=="__main__":
    print(json.dumps(fetch(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,separators=(",",":")))
