from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
def h(kind,value):return sha256(("hepta-seattle-"+kind+"-v1|"+value).encode()).hexdigest()

def main():
    groups=defaultdict(list)
    with (ROOT/"weather.csv").open() as stream:
        for row in csv.DictReader(stream):groups[row["date"][:7]].append(row["date"])
    assert len(groups)==48
    cases=[]
    for month,days in sorted(groups.items()):
        assert len(days)==len(set(days)) and len(days)>=12
        order=sorted(days,key=lambda d:h("date",d))[:12]
        for a,b in zip(order[::2],order[1::2]):
            pair=a+"|"+b;cases.append(dict(case_id=h("case",pair)[:32],first=a,second=b,month=month,fold="train" if month[:4] in ("2012","2013") else "test",direction=("higher","lower")[int(h("direction",pair),16)%2]))
    assert len(cases)==288 and len({d for c in cases for d in (c["first"],c["second"])})==576
    raw=(json.dumps(cases,sort_keys=True,indent=2)+"\n").encode()
    (ROOT/"cases.json").write_bytes(raw);print(len(cases),sha256(raw).hexdigest())
if __name__=="__main__":main()
