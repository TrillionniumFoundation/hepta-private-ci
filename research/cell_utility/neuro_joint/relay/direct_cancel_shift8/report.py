import json
from .run import HERE
from .rows import TAGS,PRIMARY,Q
from .score import GROUPS,PRIMARY_ID,UNIT,BASE_IDS


rows = json.loads((HERE/"results.json").read_bytes())["evaluation"]["scenarios"]
for name,v in rows.items():
    print(name,v["groups"],v["reads"],"reads")
    print("paid and matched minima",v["paid_min"]/UNIT,v["matched_min"]/UNIT)
    print("versus free calendar",v["free_calendar"]/UNIT)
    for j,label in enumerate(TAGS):
        print(label,v["bytes"][j],v["hits"][j],v["paired"][j],v["loss"]["total"][j]/Q**2,
              v["paid"][j]/UNIT,v["free_or_matched"][j]/UNIT)
    for j in BASE_IDS:
        print("components vs",TAGS[j],{k:(v["loss"][k][j]-v["loss"][k][PRIMARY_ID])/Q**2
                                       for k in GROUPS})
