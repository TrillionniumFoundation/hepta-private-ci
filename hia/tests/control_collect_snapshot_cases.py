"""Deterministic complete original values. Only the frozen Rust emits results."""
import copy
from control_collect_snapshot_protocol import MASK,frame,snapshot_record

def base():
    return {"required":["c","a","b"],"owners":[
        {"id":"b","revision":7,"observed":85,"expires":190,"source":7,"support":17},
        {"id":"c","revision":9,"observed":90,"expires":180,"source":9,"support":19},
        {"id":"a","revision":3,"observed":95,"expires":195,"source":3,"support":13},
    ]}

def values():
    rows=[]
    def add(label,value):rows.append((label,copy.deepcopy(value)))
    add("unordered-complete",base())
    for required,owners in (([],[]),(["a"],[]),([],["a"]),(["c","a","b"],["b"]),(["c","a"],["a","c"])):
        value=base();value.update(required=required,owners=[{"id":owner} for owner in owners])
        add(f"observations-{len(required)}-{','.join(owners)}",value)
    for count in (0,1,31,32,33):
        keys=[f"k{i:02}" for i in range(count)]
        value=base();value.update(required=keys[::-1],owners=[{"id":key,"revision":i+1} for i,key in enumerate(keys)])
        add(f"both-counts-{count}",value)
    for group in ("required","owners"):
        for count in (0,1,31,32,33):
            value=base();keys=[f"k{i:02}" for i in range(count)]
            value[group]=keys[::-1] if group=="required" else [{"id":key} for key in keys]
            add(f"individual-count-{group}-{count}",value)
    for mask in range(1,16):
        for oversized in (False,True):
            value=base()
            for bit,name in enumerate(("objective","configuration","revocation","policy")):
                if mask&(1<<bit):value[name]=0
            value["maximum_age"]=0;value["expires"]=100
            value["required"]=["b","a","a"]+(["z"]*30 if oversized else [])
            value["owners"]=[{"id":"foreign","configuration":0}]
            add(f"scalar-first-digest-mask-{mask}-oversized-{oversized}",value)
    for age,expires in ((0,99),(0,100),(0,200),(1,99),(1,100)):
        value=base();value.update(maximum_age=age,expires=expires)
        add(f"request-time-first-{age}-{expires}",value)
    for ids in (["z","a","a","z"],["a","a"],["z","z","a","a"]):
        value=base();value.update(required=ids,owners=[{"id":"a"},{"id":"z"}])
        add("required-duplicates-"+",".join(ids),value)
    for ids in (["z","a","a","z"],["a","a"],["z","z","a","a"]):
        value=base();value.update(required=["a","z"],owners=[{"id":key,"revision":i+1,"observed":i} for i,key in enumerate(ids)])
        add("owner-stable-duplicates-"+",".join(ids),value)
    value=base();value.update(required=["a","a"],owners=[{"id":"a"},{"id":"a"},{"id":"foreign"}])
    add("public-membership-before-both-duplicates",value)
    value=base();value.update(required=["a","a"],owners=[{"id":"a"},{"id":"a"}])
    add("required-before-owner-duplicates",value)
    # Eight owner checks have the original canonical owner order and their
    # original within-owner priority. Every nonempty combination is retained.
    for mask in range(1,256):
        value=base();owner=value["owners"][2]
        if mask&1:owner["id"]="foreign"
        if mask&2:owner["configuration"]=0
        if mask&4:owner["source"]=0
        if mask&8:owner["support"]=0
        if mask&16:owner["objective"]=0
        if mask&32:owner["generation"]=2
        if mask&64 and not mask&2:owner["configuration"]=9
        if mask&128:owner["observed"]=101
        add(f"owner-first-error-mask-{mask}",value)
    for first in ("configuration","source","support","objective","generation","observed"):
        for second in ("configuration","source","support","objective","generation","observed"):
            value=base();value["owners"]=[{"id":"c"},{"id":"a"}]
            value["owners"][0][first]=101 if first=="observed" else (2 if first=="generation" else 0)
            value["owners"][1][second]=101 if second=="observed" else (2 if second=="generation" else 0)
            add(f"canonical-first-owner-{first}-{second}",value)
    for readiness in range(3):
        for observed in (0,79,80,81,100):
            for expires in (0,99,100,101,200,MASK):
                value=base();value["owners"]=[{"id":"b","observed":observed,"expires":expires,"readiness":readiness}]
                add(f"classification-{readiness}-{observed}-{expires}",value)
    for expires in ((200,200,200),(180,180,190),(190,180,180),(0,0,0),(MASK,MASK,MASK)):
        value=base()
        for owner,expiry in zip(value["owners"],expires):owner["expires"]=expiry
        add("first-minimum-"+",".join(map(str,expires)),value)
    for generation in (1,1<<32,1<<63,MASK):
        value=base();value["generation"]=generation
        for owner in value["owners"]:owner["generation"]=generation;owner["revision"]=generation
        add(f"complete-u64-generation-revision-{generation}",value)
    for collected,maximum_age,expiry in ((0,1,1),(0,MASK,MASK),(MASK-1,1,MASK),(MASK-1,MASK,MASK),(MASK,1,MASK)):
        value=base();value.update(collected=collected,maximum_age=maximum_age,expires=expiry)
        for i,owner in enumerate(value["owners"]):
            owner["observed"]=max(0,collected-i);owner["expires"]=MASK-i
        add(f"complete-u64-time-{collected}-{maximum_age}-{expiry}",value)
    for name in ("objective","configuration","revocation","policy"):
        value=base();value[name]=bytes(range(32))
        if name in ("objective","configuration"):
            for owner in value["owners"]:owner[name]=bytes(range(32))
        add("full-request-digest-"+name,value)
    for name in ("source","support"):
        value=base()
        for owner in value["owners"]:owner[name]=bytes(range(32))
        add("full-owner-digest-"+name,value)
    ids=["a","A","0",".","_",":","-"]
    value=base();value.update(required=ids,owners=[{"id":key} for key in reversed(ids)])
    add("original-ASCII-order",value)
    keys=[(f"{i:02}"+("A._-:0z"*18))[:128] for i in range(32)]
    assert all(len(key)==128 for key in keys)
    value=base();value.update(required=keys[::-1],generation=MASK,collected=MASK-1,maximum_age=MASK,expires=MASK,
        owners=[{"id":key,"revision":MASK-i,"generation":MASK,"observed":MASK-1-i,
                 "expires":MASK-i,"readiness":i%3,"source":i+1,"support":255-i} for i,key in enumerate(keys)])
    add("maximum-owners-full-ID",value)
    assert len({label for label,_ in rows})==len(rows)
    return rows

def raw_cases():
    rows=[(label+("-public" if public else "-internal"),frame(value,public))
          for label,value in values() for public in (False,True)]
    for group in range(2):
        for count in (33,1<<32,1<<63,MASK):
            for public in (False,True):
                for prior in ("none","objective","maximum_age","expires"):
                    value=base()
                    if prior=="objective":value[prior]=0
                    elif prior=="maximum_age":value[prior]=0
                    elif prior=="expires":value[prior]=100
                    counts=[len(value["required"]),len(value["owners"])];counts[group]=count
                    rows.append((f"full-usize-{group}-{count}-{public}-{prior}",frame(value,public,tuple(counts))))
    for public in (False,True):
        rows.append((f"both-full-usize-{public}",frame(base(),public,(MASK,MASK))))
    return rows

def snapshots():
    return [(label,snapshot_record(value)) for label,value in values()]
