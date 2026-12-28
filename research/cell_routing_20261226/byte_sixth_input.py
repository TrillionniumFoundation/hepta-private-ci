"""Extract the exact public byte strings locally without writing labels to model state."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from massive_panel import LANG,body,digest,read,require


SIXTH="374f19ca707bc93b78ebb6cb21e26b907fe159f663d6a705d9e780ef07614c38"


def extract(path):
    b=Path(__file__).with_name("massive_h.json").read_bytes()
    require(sha256(b).hexdigest()==SIXTH,"sixth block")
    doc=json.loads(b)["sixth"]
    languages=read(path)
    rows=[languages[lang][str(i)] for i,_ in doc["selection"] for lang in LANG]
    require(len(rows)==doc["count"] and all(row[0]=="test" for row in rows),"expected split")
    texts=[row[-1] for row in rows]
    require(digest(texts)==doc["text"],"sixth byte manifest")
    return body(texts)


if __name__=="__main__":
    sys.stdout.buffer.write(extract(Path(sys.argv[1])))
