"""Collect public metadata for computational accounts of confidence, replay and correlated evidence."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import Request,urlopen

END="2026-12-28"
ROOT="https://www.ebi.ac.uk/europepmc/webservices/rest/search"
QUERIES={
    "dependence":'(TITLE_ABS:"correlated evidence" OR TITLE_ABS:"correlated observations" OR TITLE_ABS:"redundant evidence" OR TITLE_ABS:"evidence correlation") AND (TITLE_ABS:perceptual OR TITLE_ABS:"decision making" OR TITLE_ABS:confidence OR TITLE_ABS:Bayesian)',
    "change":'(TITLE_ABS:"volatility" OR TITLE_ABS:"environmental change") AND (TITLE_ABS:"meta-learning" OR TITLE_ABS:"learning rates") AND (TITLE_ABS:"human" OR TITLE_ABS:"reversal learning" OR TITLE_ABS:"prefrontal")',
    "replay":'(TITLE_ABS:"replay") AND (TITLE_ABS:"generalization" OR TITLE_ABS:"generalisation" OR TITLE_ABS:"interference") AND (TITLE_ABS:"hippocampal" OR TITLE_ABS:"hippocampus")',
    "hierarchy":'(TITLE_ABS:"hierarchical learning" OR TITLE_ABS:"learning to learn" OR TITLE_ABS:"structure learning") AND (TITLE_ABS:"reward" OR TITLE_ABS:"prefrontal") AND (TITLE_ABS:"transfer" OR TITLE_ABS:"flexibility" OR TITLE_ABS:"uncertainty")',
}


def collect(key,root):
    query=QUERIES[key]+f' AND FIRST_PDATE:[2025-01-01 TO {END}]'
    q=dict(query=query,format="json",resultType="core",pageSize=40,sort="P_PDATE_D desc")
    path=root/(key+".json")
    if not path.exists():
        with urlopen(Request(ROOT+"?"+urlencode(q),headers={"User-Agent":"HeptaResearch/1.0"}),timeout=60) as f:
            data=json.load(f)
        with path.open("x") as f:
            json.dump(dict(parameters=q,data=data),f,sort_keys=True)
    row=json.loads(path.read_bytes())
    if row["parameters"]!=q:
        raise ValueError(key)
    d=row["data"]
    return [key,d["hitCount"],[[r.get("doi",r.get("id")),r.get("title","")[:140]]
                               for r in d["resultList"]["result"]]]


if __name__=="__main__":
    root=Path(sys.argv[1])
    root.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        records=list(pool.map(lambda k:collect(k,root),sorted(QUERIES)))
    print(json.dumps(records,ensure_ascii=True,separators=(",",":")))
