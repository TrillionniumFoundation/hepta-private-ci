"""Public Seattle totals only. Train and test downloads use disjoint directories."""
from pathlib import Path
import json
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from delay_source import DATA, pin

SITES=("4qej-qvrz","u38e-ybnc","t8i6-tipf","m2yw-err8")


def retrieve(folder,phase):
    if phase not in ("pre","test"):
        raise ValueError("unknown period")
    start,stop={"pre":("01","05"),"test":("05","09")}[phase]
    folder.mkdir(exist_ok=True)
    if folder.is_symlink():
        raise ValueError("folder")
    index={}
    for site in SITES:
        item=DATA[site]
        clock,field=item["time"],item["column"]
        query=f"{clock} >= '2026-{start}-01T00:00:00.000' AND {clock} < '2026-{stop}-01T00:00:00.000'"
        column=clock if clock=="date" else clock+" as date"
        url="https://data.seattle.gov/resource/"+site+".csv?"+urlencode(
            {"$select":column+","+field,"$where":query,"$order":clock,"$limit":"10000"})
        file=folder/f"{site}-2026{start}.csv"
        if file.is_symlink():
            raise ValueError("file")
        if not file.exists():
            with urlopen(Request(url,headers={"User-Agent":"HeptaResearch/1.0"}),timeout=40) as r:
                raw=r.read(1048577)
            pin(raw,site)
            with file.open("xb") as dst:
                dst.write(raw)
        index[file.name]=pin(file.read_bytes(),site)
    if set(x.name for x in folder.iterdir())!=set(index):
        raise ValueError("mixed inputs")
    return index


if __name__=="__main__":
    print(json.dumps(retrieve(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,separators=(",",":")))
