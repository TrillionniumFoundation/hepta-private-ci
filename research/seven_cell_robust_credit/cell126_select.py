"""Preserve query counts, selected metadata, and abstract identity. Abstracts remain with the source."""
from hashlib import sha256
import json
from pathlib import Path
import sys

SELECT={"adapt":[0,2,6],"arbitrate":[1],"confidence":[0,3,6],"stability":[0]}


def collect(folder):
    out={}
    text={}
    for key,ids in SELECT.items():
        doc=json.loads((folder/(key+".json")).read_bytes())
        results=doc["data"]["resultList"]["result"]
        records=[]
        for i in ids:
            r=results[i]
            abstract=r.get("abstractText") or ""
            text[f"{key}.{i}"]=abstract
            item={k:r.get(k) for k in ("title","id","source","doi","firstPublicationDate","pubType","authorString")}
            item.update(journal=r.get("journalInfo",{}).get("journal",{}).get("title"),row=i,
                        abstract_sha256=sha256(abstract.encode()).hexdigest(),length=len(abstract))
            records.append(item)
        out[key]={"hits":doc["data"]["hitCount"],"read":len(results),
                  "parameters":doc["parameters"],"selection":records}
    return out,text


if __name__=="__main__":
    obj,_=collect(Path(sys.argv[1]))
    print(json.dumps(obj,sort_keys=True,indent=2))
