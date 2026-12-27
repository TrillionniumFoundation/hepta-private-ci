from .run import HERE,REPEAT
from statistics import median
import json


data = json.loads((HERE/"timing.json").read_bytes())
r = json.loads((HERE/"results.json").read_bytes())
for k in ("build_ns","check_plan_ns"):
    print(k,median(row[k] for row in data))
for name in r["stats"]:
    times = [v for row in data for v in row["runs"][name]]
    assert len(times)==3*REPEAT
    print(name,[round(median(x),2) for x in zip(*times,strict=True)])
for row in data:
    assert row["outputs"]==r["outputs"]