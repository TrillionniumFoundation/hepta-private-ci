"""Fixed input and whole-object transport; no expected binding decisions."""
from control_prepare_plan_protocol import MASK, MAXIMUM, INVALID, SHORT, put, word, identifier, digest, records, split_records, Writer
SOURCE=52552
BODY=52616
REPLY=57744
WORK=4096
BASES=(328,17736,35144)

def frame(value,counts=None):
    groups=[value.get(name,()) for name in ("evaluated","rejected","pareto")]
    counts=tuple(map(len,groups)) if counts is None else counts
    data=bytearray(SOURCE)
    for at,n in ((0,1),(8,counts[0]),(16,counts[1]),(24,counts[2]),
                 (32,value.get("disposition",3)),(40,int(value.get("advisory") is not None)),
                 (48,value.get("generation",1))):put(data,at,n)
    for i,name in enumerate(("objective","policy","evaluation","uncertainty")):
        data[64+32*i:96+32*i]=digest(value.get(name,i+1))
    if value.get("advisory") is not None:identifier(data,192,value["advisory"])
    for group,(values,count) in enumerate(zip(groups,counts)):
        if count<=128:
            assert len(values)==count
            for i,text in enumerate(values):identifier(data,BASES[group]+136*i,text)
    return bytes(data)

def binding_record(value):
    w=Writer()
    for name,i in zip(("objective","policy","evaluation","uncertainty"),range(1,5)):w.digest(value.get(name,i))
    w.q(value.get("generation",1));w.q(value.get("disposition",3))
    advisory=value.get("advisory")
    w.q(int(advisory is not None))
    if advisory is not None:w.id(advisory)
    for name in ("evaluated","rejected","pareto"):
        values=value.get(name,());w.q(len(values))
        for text in values:w.id(text)
    return w.done()
