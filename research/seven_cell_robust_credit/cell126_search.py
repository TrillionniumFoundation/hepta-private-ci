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
    "confidence": "(TITLE_ABS:\"confidence weighting\" OR TITLE_ABS:\"confidence-weighted\" OR TITLE_ABS:\"relative confidence\" OR TITLE_ABS:\"confidence signals\") AND (TITLE_ABS:\"decision making\" OR TITLE_ABS:metacognition) AND (TITLE_ABS:human OR TITLE_ABS:cortex OR TITLE_ABS:perceptual)",
    "adapt": "(TITLE_ABS:\"metaplasticity\" OR TITLE_ABS:\"meta-learning\" OR TITLE_ABS:\"meta learning\") AND (TITLE_ABS:\"learning rate\" OR TITLE_ABS:\"learning rates\") AND (TITLE_ABS:dopamine OR TITLE_ABS:cortical OR TITLE_ABS:\"reinforcement learning\")",
    "stability": "(TITLE_ABS:\"stability-plasticity\" OR TITLE_ABS:\"stability plasticity\") AND (TITLE_ABS:synaptic OR TITLE_ABS:cortex OR TITLE_ABS:hippocampal) AND (TITLE_ABS:\"continual learning\" OR TITLE_ABS:consolidation)",
    "arbitrate": "(TITLE_ABS:\"arbitration\" OR TITLE_ABS:\"strategy selection\") AND (TITLE_ABS:\"model-based\" OR TITLE_ABS:\"reinforcement learning\") AND (TITLE_ABS:cortex OR TITLE_ABS:\"human decision\" OR TITLE_ABS:confidence)"
}


def collect(key,root):
    query=QUERIES[key]+f' AND FIRST_PDATE:[2025-01-01 TO {END}]'
    q=dict(query=query,format="json",resultType="core",pageSize=18,sort="P_PDATE_D desc")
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
