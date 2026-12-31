"""Policy over explicit object observations and exact scalar answers. No corpus access."""
from fractions import Fraction
import re

PRIMARY="entity_protected"
ARMS=(PRIMARY,"entity","T10_previous","algebra","protected_short","direct",
      "reject_conflict","entity_first","protected_first")

def asked_object(q):
    # Match explicit count nouns only. An auxiliary verb immediately following "how many" is not a noun.
    m=re.search(r"\bhow many\s+([a-z][a-z-]*)\b",q)
    if m:
        if m[1] in ("has","have","did","does","do","is","are","was","were","in","of",
                    "left","remain","more","less","fewer","will","can","should","from"):return ""
        return m[1].rstrip("s")
    m=re.search(r"(?:多少|几)([只本面枚把个支件张份颗块条袋朵根套箱台盒])?([\u4e00-\u9fff]{0,8})(?=[?。!，,]|$)",q)
    if m:return m[2].rstrip("呢吗")
    return ""

def classify(plan):
    if plan.channel=="entity_storage":return "storage"
    if plan.channel!="entity_owner":return "ordinary"
    asked=asked_object(plan.q)
    if asked and (not plan.noun or asked!=plan.noun):return "unverified_object"
    return "owner"

def canonical(value):
    if value is None:return None
    if type(value) is not str:raise ValueError("answer type")
    return str(Fraction(value))

def agree(a,b):
    return a is None or b is None or Fraction(a)==Fraction(b)

def prefer(a,b):
    return b if a is None else a

def protected_short(text,old,proposal,observe,chars):
    packet=observe(text)
    low=packet is not None and len(packet[0])<=2
    parent=old if not chars.search(text) or low else None
    return prefer(parent,proposal)

def decide(kind,entity,protected):
    if kind=="ordinary":return protected
    if kind=="unverified_object" or entity is None or not agree(entity,protected):return None
    return entity

def routes(text,old,entity,kind,proposal,direct_entity,direct_kind,direct_proposal,observe,chars):
    p=protected_short(text,old,proposal,observe,chars)
    pd=protected_short(text,old,direct_proposal,observe,chars)
    a=decide(kind,entity,p)
    b=decide(direct_kind,direct_entity,pd)
    left=prefer(entity,p)
    conflicting=not agree(entity,p)
    out=[a,entity,old,proposal,p,b,None if conflicting else left,left,prefer(p,entity)]
    return {k:canonical(v) for k,v in zip(ARMS,out,strict=True)},conflicting
