"""Deterministic specifications for real original Rust whole objects.

No Python-computed digest pairs or expected planner errors are supplied.
The original Rust harness constructs the objects, runs their original hash
functions, and executes both original finalize entry points.
"""
from itertools import combinations
from control_finalize_protocol import Case,MASK,records

FAULTS=(
    "snapshot-digest","backward-clock","snapshot-expiry","missing-owner",
    "prepared-expiry","prepared-digest","candidate-digest","snapshot-binding",
    "prepared-objective","prepared-generation","prepared-configuration",
    "prepared-revocation","evaluation-digest","evaluation-policy",
    "evaluation-objective","evaluation-generation","candidate-set",
    "disposition","advisory-outside-candidates",
)
SCENARIOS=(
    "unchanged-public-chain","duplicates-all-groups","evaluated-rejected-overlap",
    "pareto-is-not-subset","last-candidate-wins","last-candidate-zero-digest",
    "selected-zero-digest","all-128-byte-identifiers","empty-candidate-set",
    "missing-evaluated-member","foreign-rejected-member","foreign-valid-advisory",
    "reverse-original-order","distinct-resource-and-ndu-rejections",
    "full-128-evaluated-and-rejected","owner-opaque-fields",
    "candidate-opaque-fields","evaluation-opaque-fields","prepared-opaque-fields",
    "snapshot-opaque-fields","zero-opaque-digests","stable-id-ASCII",
    "full-original-public-object-fields","nonadjacent-three-equal-candidates",
    "resource-rejection-order-and-duplicates","duplicate-pareto-original-order",
    "no-advisory-full-pareto","five-disposition-matrix",
)

def cases():
    rows=[]
    def add(label,*,count=3,width=8,generation=7,collection=1000,now=1100,
            snapshot_expiry=3000,prepared_expiry=2500,disposition=3,
            scenario=0,faults=0,detail=0,scope="bounded-inner-adversarial"):
        assert 0<=count<=128 and width in (8,128)
        seed=len(rows)+1
        values=(1,seed,count,width,generation,collection,now,snapshot_expiry,
                prepared_expiry,disposition,scenario,faults,detail)
        rows.append(Case(label,values,scope))
    for disposition in range(5):
        add(f"original-public-chain-disposition-{disposition}",disposition=disposition,
            scope="actual-public-constructor-chain")
    for disposition in range(5):
        for advisory in range(5):
            for pareto in range(8):
                add(f"disposition-{disposition}-advisory-{advisory}-pareto-{pareto}",
                    disposition=disposition,scenario=27,detail=advisory+8*pareto)
    for bit,name in enumerate(FAULTS):
        add("first-error-single-"+name,faults=1<<bit)
    for left,right in combinations(range(len(FAULTS)),2):
        add(f"first-error-pair-{FAULTS[left]}--{FAULTS[right]}",
            faults=(1<<left)|(1<<right))
    for last in range(1,len(FAULTS)):
        add(f"first-error-prefix-through-{FAULTS[last]}",faults=(1<<(last+1))-1)
    for first in range(len(FAULTS)):
        mask=sum(1<<bit for bit in range(first,len(FAULTS)))
        add(f"first-error-all-from-{FAULTS[first]}",faults=mask)
    for count in (1,2,127,128):
        for width in (8,128):
            for generation in (1,1<<32,1<<63,MASK):
                for disposition in range(5):
                    add(f"public-count-{count}-ID-{width}-generation-{generation}-mode-{disposition}",
                        count=count,width=width,generation=generation,disposition=disposition,
                        scope="actual-public-constructor-chain")
    for scenario,name in enumerate(SCENARIOS[1:27],1):
        for disposition in range(5):
            count=128 if scenario in (7,14,22,26) else 4
            add(f"whole-object-{name}-mode-{disposition}",count=count,
                width=128 if scenario in (7,22) else 8,scenario=scenario,
                disposition=disposition,
                scope="actual-public-constructor-chain" if scenario==22 else "bounded-inner-adversarial")
    for collection in (0,1,(1<<63)-1,1<<63,MASK-1,MASK):
        for now in sorted({0,collection, max(0,collection-1),min(MASK,collection+1),MASK}):
            for expiry in sorted({0,collection,min(MASK,collection+1),MASK}):
                add(f"full-u64-clock-{collection}-{now}-{expiry}",collection=collection,now=now,
                    snapshot_expiry=expiry,prepared_expiry=MASK,generation=MASK,
                    scope="real-collect-snapshot-then-finalize" if collection<MASK else "bounded-inner-adversarial")
    for expiry in (0,1,999,1000,1099,1100,1101,1<<63,MASK):
        add(f"prepared-expiry-boundary-{expiry}",prepared_expiry=expiry)
    for mask in (1,3,5,7,15,31,63,127):
        add(f"compound-sealed-observations-{mask}",scenario=19,detail=mask)
    for variant in range(32):
        add(f"whole-object-byte-variation-{variant}",scenario=15+variant%5,
            detail=variant,width=128 if variant%3==0 else 8,generation=MASK-variant,
            count=1+variant%8)
    assert len({r.label for r in rows})==len(rows)
    return rows

def corpus():
    return records(row.record() for row in cases())

def inventory():
    import hashlib
    return [dict(label=row.label,scope=row.scope,bytes=len(row.record()),
                 sha256=hashlib.sha256(row.record()).hexdigest()) for row in cases()]
