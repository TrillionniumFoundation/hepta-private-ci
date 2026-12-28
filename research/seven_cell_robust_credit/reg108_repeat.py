"""Fresh process. Only the A/B file is made available to the external estimators."""
from pathlib import Path
from hashlib import sha256
from reg108_common import data,check,wire,EXTERNAL,digest
from reg108_learn import run
import json,sys,sklearn,numpy,scipy

stats=json.loads(Path("reg108_clock.json").read_bytes())
checked={}
for kind in EXTERNAL:
    doc=run(kind)
    check(wire(doc)==Path("reg108_"+kind+".json").read_bytes())
    check(digest(doc)==stats[kind]["sha"])
    checked[kind]=digest(doc)
sys.stdout.buffer.write(wire(dict(checks=checked,sklearn=sklearn.__version__,
                                   numpy=numpy.__version__,scipy=scipy.__version__)))
