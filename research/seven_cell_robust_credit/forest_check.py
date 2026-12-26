"""Integer reference over raw tree nodes and byte equality with the original unmodified B and C orders."""
import ctypes as ct
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

from dialogue_credit import apply_tree,model,visible_features
from dialogue_source import HERE,check,digest,read
from dialogue_text import load_readout,router,predict
from forest_live import NativeForest,BASE,ONE,MARK,REJECT,RESULT,INPUT,PAIR,LOCK,A

ORIGINAL={"b":"bbfcaae54145aee6ad328d4ac67c05123837683dd3989258613167e65c50ee20",
          "c":"8bd340d72019069478ed3fbd67bb746e42afd3e33b14656dcdabf0d584fe0f10"}


def exact_reference(forest):
    def integer(value):
        a=Fraction(value)*ONE
        check(a.denominator==1,"dyadic conversion")
        return int(a)
    trees=[[integer(v[0]) if len(v)==1 else tuple(v) for v in t] for t in forest["trees"]]
    intercept=integer(forest["start"])
    def score(x):
        total=intercept
        for tree in trees:
            node=tree[0]
            while isinstance(node,tuple):
                feature,cut,yes,no=node
                node=tree[yes if x[feature]<=cut else no]
            total+=node
        return total
    return score


def edge_checks(api,reference):
    proof=sha256()
    count=0
    def test(x):
        nonlocal count
        answer=api.evaluate(x)
        score=reference(x)
        check(answer==(score,int(score>0)),"integer reference")
        proof.update(INPUT.pack(*x)+score.to_bytes(10,"little",signed=True))
        count+=1
    for u in (0,1,1024,ONE-1):
        test([u]*15)
    rng=random.Random(241225)
    for i in range(4096):
        test([rng.choice([0,1,ONE-1,rng.randrange(1025)]) for _ in range(15)])
    # Generate a path witness for each leaf that is reachable on the nonnegative integer domain.
    reached=unreachable=0
    for t in api.forest["trees"]:
        def walk(pos,low,high):
            nonlocal reached,unreachable
            row=t[pos]
            if len(row)==1:
                if any(a>b for a,b in zip(low,high,strict=True)):
                    unreachable+=1
                    return
                reached+=1
                test(low)
                test(high)
                return
            k,z,l,r=row
            hi=high.copy()
            hi[k]=min(hi[k],int(z))
            lo=low.copy()
            lo[k]=max(lo[k],int(z)+1)
            walk(l,low,hi)
            walk(r,lo,high)
        walk(0,[0]*15,[ONE-1]*15)
    check(reached+unreachable==1500,"leaf count")
    # Independent wire fixtures, including sums below, at and above zero by one unit of 2^-64.
    zero=PAIR.pack(2<<16,0)
    neutral=PAIR.pack(MARK+(2<<16),0)
    body=neutral*2900
    refusals=0
    def invoke(src,width=24,columns=120,value=None):
        nonlocal refusals
        guard=b"g"*16
        initial=[src,b"a"*width,b"b"*columns]
        owned=[ct.create_string_buffer(guard+x+guard,len(x)+32) for x in initial]
        args=[v for buf,x in zip(owned,initial,strict=True) for v in (ct.addressof(buf)+16,len(x))]
        n=api.fn(*args)
        if value is None:
            check(n==REJECT,"return on malformed words")
            refusals+=1
        else:
            check(n==24,"reply size")
            high,low=divmod(202*ONE+value,BASE)
            initial[1]=RESULT.pack(high,low,int(value>0))
        check(all(b.raw==guard+x+guard for b,x in zip(owned,initial,strict=True)),"all bytes")
    for value in (-2*ONE,-BASE,-1,0,1,BASE,2*ONE):
        invoke(PAIR.pack(*divmod(2*ONE+value,BASE))+body,value=value)
    one_below=PAIR.pack(MARK+(2<<16)-1,BASE-1)
    invoke(zero+one_below*2900,value=-100)
    invoke(PAIR.pack(2<<16,100)+one_below*2900,value=0)
    invoke(PAIR.pack(2<<16,101)+one_below*2900,value=1)
    for bad in (PAIR.pack(262145,0),PAIR.pack(0,BASE)):
        invoke(bad+body)
    faults=[(MARK+262145,0),(MARK,BASE),(15+16+2*512,0),(2*512,0),(16+512,0),(16+29*512,0)]
    for tag,word in faults:
        for at in (0,99*29):
            invoke(zero+body[:at*16]+PAIR.pack(tag,word)+body[at*16+16:])
    for width in (0,23,25):
        invoke(zero+body,width)
    for columns in (0,119,121):
        invoke(zero+body,24,columns)
    for n in (0,8,46415):
        invoke((zero+body)[:n])
    return dict(vectors=count,paths=reached,empty=unreachable,digest=proof.hexdigest(),refusals=refusals,
                exact_edge_values=10)


def compare(api,reference,models,free,panel,stage):
    spec=HERE/("dialogue_"+stage+"_orders.json")
    check(digest(spec)==ORIGINAL[stage],"recorded B or C trial")
    log=panel/"route.json"
    check(digest(log)==json.loads(spec.read_bytes())["request"],"original route")
    record=json.loads(log.read_bytes())
    check(digest(free/"turns")==record["free"] and digest(free/"schema.json")==record["schema"],"free text")
    lock=model()
    lookup,_=router(models,lock)
    schema=json.loads((free/"schema.json").read_bytes())
    rows=list(read(free/"turns"))
    scores,_=predict(load_readout(models,"free",lock),rows,[[]]*len(rows),schema,lookup)
    features=[visible_features(c,row,schema) for c,row in zip(scores,rows,strict=True)]
    current=apply_tree(api.forest,features)
    decisions=bytearray()
    proof=sha256()
    minimum=None
    gap=zero=0
    for row,x,f in zip(rows,features,current,strict=True):
        q,buy=api.evaluate(x)
        check(q==reference(x),"exact forest")
        check(buy==int(f>0),"float action agreement")
        decisions.append(int(bool(row[3]) and buy))
        proof.update(INPUT.pack(*x)+q.to_bytes(10,"little",signed=True))
        if q==0:
            zero+=1
        if minimum is None or abs(q)<minimum:
            minimum=abs(q)
        diff=abs(Fraction(float(f))*ONE-q)
        gap=max(gap,diff)
    original=panel/"orders"/"boost.bin"
    check(digest(original)==record["orders"]["boost"] and decisions==original.read_bytes(),"fixed orders")
    return dict(rows=len(rows),orders=sum(decisions),ties=zero,min_abs_units=minimum,max_abs_float_gap_units=str(gap),
                digest=proof.hexdigest(),actions=digest(original),disagreements=0)


def run(module,prior,models,dev,bo,test,co):
    api=NativeForest(module,prior)
    try:
        reference=exact_reference(api.forest)
        tests=edge_checks(api,reference)
        b=compare(api,reference,models,dev,bo,"b")
        c=compare(api,reference,models,test,co,"c")
        return dict(original=ORIGINAL,prior=A,kernel=LOCK,packed=sha256(api.data).hexdigest(),bytes=len(api.data),
                    driver=digest(HERE/"forest_live.py"),source=digest(Path(__file__)),tests=tests,B=b,C=c)
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
