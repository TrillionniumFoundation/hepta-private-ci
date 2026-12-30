"""Independent receiver. Pure integer audit of the request, old view, staged ODS and contract."""
from pathlib import Path
import json,re
C=json.loads(Path(__file__).with_name("CONTRACT.json").read_bytes())


def meaning(text):
    # Independent slot extractor for the bounded accepted language.
    lower=text.lower()
    if not lower.startswith(("bring ","at ","给")):return
    nums=list(map(int,re.findall("[0-9]+",text)))
    if len(nums)!=3 or not all(0<n<=100 for n in nums):return
    site=[]
    for needle,normalized in [("north","North"),("south","South"),("北库","North"),("南库","South")]:
        if needle in lower:site.append(normalized)
    if len(site)!=1:return
    tokens={"bolts":"Bolt","fasteners":"Bolt","螺栓":"Bolt","clips":"Clip","clamps":"Clip","夹子":"Clip"}
    items=[tokens[t] for t in re.findall("bolts|fasteners|螺栓|clips|clamps|夹子",lower)]
    if sorted(items)!=["Bolt","Clip"]:return
    return site[0],dict(zip(items,nums)),nums[2]


def audit(text,old,file,rule):
    request=meaning(text)
    if request is None:return "text"
    if len(old)!=len(file) or len(old)!=5 or list(old[0])!=file[0]:return "sheet"
    if rule=="missing":return "missing_contract"
    site,items,cap=request
    families=dict(C["header_roles"],purchase=C["purchase"],redirect=C["redirect"])
    idx={}
    for key,title in families.items():
        values=[j for j,v in enumerate(file[0]) if v in title]
        if len(values)!=1:return "header"
        idx[key]=values[0]
    if len(set(idx.values()))!=12:return "duplicate"
    charge=0
    pending=set(items)
    for src,dst in zip(old[1:],file[1:]):
        if len(src)!=12 or len(dst)!=12:return "width"
        left={k:src[j] for k,j in idx.items()}
        right={k:dst[j] for k,j in idx.items()}
        for k in ("item","site","stock","due","box","fee","version"):
            if left[k]!=right[k]:return "revision_or_input"
        if left["version"]!=1:return "version"
        if left["purchase"]!=0 or left["redirect"]!=0:return "not_blank"
        if any(type(right[k]) is not int or not 0<=right[k]<=1000 for k in list(families)[2:]):return "range"
        if not left["box"] or not left["fee"]:return "units"
        need=0
        supply=left["stock"]+left["due"]
        if left["site"]==site and left["item"] in items:
            sku=left["item"]
            if sku not in pending:return "ambiguous"
            pending.remove(sku)
            while supply<items[sku]:
                need+=1
                supply+=left["box"]
        paid=need*left["fee"]
        charge+=paid
        if right["cost"]!=paid or right["next"]!=supply or right["moved"]!=0:return "forecast"
        qty,other=right["purchase"],right["redirect"]
        if rule=="opposite":qty,other=other,qty
        if rule=="unbound":
            if sorted((qty,other))!=[0,need]:return "quantity"
        elif qty!=need or other!=0:return "role"
    if pending or charge>cap:return "unmet"
    return "ok"
