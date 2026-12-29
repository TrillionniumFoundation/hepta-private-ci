"""Whole original objects; Python supplies no hashes or expected results."""
from itertools import combinations
from control_grant_requests_protocol import Case, MASK, records
STAGES=(
    (1,"snapshot-digest"),(2,"backward-clock"),(3,"snapshot-expiry"),
    (4,"missing-owner"),(5,"stale-owner"),(6,"unavailable-owner"),
    (7,"receipt-digest"),(9,"prepared-digest"),(10,"candidate-digest"),
    (12,"receipt-snapshot"),(13,"prepared-snapshot"),(14,"receipt-candidates"),
    (15,"receipt-prepared"),(16,"resource-binding"),(17,"evaluation-binding"),
    (18,"objective-binding"),(19,"generation-binding"),(20,"configuration-binding"),
    (21,"revocation-binding"),(22,"receipt-expiry"),(23,"no-chosen-ID"),
    (24,"no-chosen-plan"),(25,"no-matching-candidate"),
)
SCENARIOS=(
    "unchanged-public-chain","all-public-fields-full-capacity","reverse-candidates",
    "reverse-payload-order","zero-and-duplicate-payloads","nonadjacent-first-matching-row",
    "same-ID-wrong-plan-before-match","same-plan-wrong-ID-before-match","Some-ZERO-plan",
    "missing-chosen-ID","missing-chosen-plan","empty-prepared-set","opaque-receipt-fields",
    "opaque-prepared-fields-and-expiry","opaque-snapshot-fields","zero-opaque-digests",
    "complete-StableId-ASCII","full-inner-128-candidates-64-payloads-each",
)
def cases():
    rows=[]
    def add(label,*,count=3,width=8,generation=7,collection=1000,now=1100,
            snapshot_expiry=3000,receipt_expiry=2500,payloads=2,
            scenario=0,faults=0,detail=0,scope="bounded-inner-adversarial"):
        assert 0<=count<=128 and width in (8,128) and 0<=payloads<=64
        seed=len(rows)+1
        values=(1,seed,count,width,generation,collection,now,snapshot_expiry,
                receipt_expiry,payloads,scenario,faults,detail)
        rows.append(Case(label,values,scope))
    add("original-public-chain",scope="actual-public-constructor-chain")
    for count in (1,2,127,128):
        for payloads in (0,1,63,64):
            for width in (8,128):
                for generation in (1,1<<32,1<<63,MASK):
                    add(f"public-count-{count}-payloads-{payloads}-ID-{width}-generation-{generation}",
                        count=count,payloads=payloads,width=width,generation=generation,
                        scope="actual-public-constructor-chain")
    for stage,name in STAGES:
        add("first-error-single-"+name,faults=1<<(stage-1))
    for (left,a),(right,b) in combinations(STAGES,2):
        add(f"first-error-pair-{a}--{b}",faults=(1<<(left-1))|(1<<(right-1)))
    for last in range(1,len(STAGES)):
        add(f"first-error-prefix-through-{STAGES[last][1]}",
            faults=sum(1<<(stage-1) for stage,_ in STAGES[:last+1]))
    for first in range(len(STAGES)):
        add(f"first-error-all-from-{STAGES[first][1]}",
            faults=sum(1<<(stage-1) for stage,_ in STAGES[first:]))
    for scenario,name in enumerate(SCENARIOS[1:],1):
        for payloads in ((64,) if scenario==17 else (0,1,64)):
            for width in (8,128):
                count=128 if scenario in (1,5,17) else 4
                add(f"whole-object-{name}-payloads-{payloads}-ID-{width}",
                    count=count,payloads=payloads,width=width,scenario=scenario,
                    scope="actual-public-constructor-chain" if scenario==1 else "bounded-inner-adversarial")
    for collection in (0,1,(1<<63)-1,1<<63,MASK-1,MASK):
        for now in sorted({0,collection,max(0,collection-1),min(MASK,collection+1),MASK}):
            for expiry in sorted({0,collection,min(MASK,collection+1),MASK}):
                add(f"full-u64-clock-{collection}-{now}-{expiry}",
                    collection=collection,now=now,snapshot_expiry=expiry,
                    receipt_expiry=MASK,generation=MASK,
                    scope="actual-public-constructor-chain" if collection<MASK and expiry==MASK else "bounded-inner-adversarial")
    for expiry in (0,1,999,1000,1099,1100,1101,1<<63,MASK):
        add(f"receipt-expiry-boundary-{expiry}",receipt_expiry=expiry)
    for count in (0,1):
        for scenario in (0,9,10,11):
            add(f"empty-or-abstain-{count}-scenario-{scenario}",count=count,payloads=0,scenario=scenario)
    for detail in range(32):
        add(f"opaque-original-field-variation-{detail}",scenario=12+detail%4,detail=detail,
            width=128 if detail%3==0 else 8,generation=MASK-detail,count=1+detail%8)
    assert len({row.label for row in rows})==len(rows)
    return rows

def corpus():
    return records(row.record() for row in cases())

def inventory():
    import hashlib
    return [dict(label=row.label,scope=row.scope,bytes=len(row.record()),
                 sha256=hashlib.sha256(row.record()).hexdigest()) for row in cases()]
