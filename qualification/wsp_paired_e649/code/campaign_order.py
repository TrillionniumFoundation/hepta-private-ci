"""Pure deterministic mixed-panel question and replicate ordering."""
import hashlib

def order_key(item):
    return hashlib.sha256(("hepta-wsp-e649:question-order:"+item["id"]).encode()).digest()

def ordered_pairs(rows,replicates,schedule):
    if replicates<1:raise ValueError("At least one replicate is required")
    if len({x["id"] for x in rows})!=len(rows):raise ValueError("Duplicate item identity")
    if schedule=="dataset":
        for replicate in range(replicates):
            for i in sorted(range(len(rows)),key=lambda i:order_key(rows[i])):
                yield i,replicate
        return
    if schedule!="2math1ifeval":raise ValueError("Unknown schedule")
    math=sorted((i for i,x in enumerate(rows) if x.get("kind","math")=="math"),key=lambda i:order_key(rows[i]))
    retain=sorted((i for i,x in enumerate(rows) if x.get("kind")=="ifeval"),key=lambda i:order_key(rows[i]))
    if not math or not retain or len(math)+len(retain)!=len(rows):raise ValueError("Both exact panels are required")
    for replicate in range(replicates):
        a=b=0
        current_retain=retain if replicate==0 else []
        while a<len(math) or b<len(current_retain):
            for _ in range(2):
                if a<len(math):
                    yield math[a],replicate;a+=1
            if b<len(current_retain):
                yield current_retain[b],0;b+=1

