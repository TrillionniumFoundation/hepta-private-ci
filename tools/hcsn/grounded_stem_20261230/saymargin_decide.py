"""Blind integer projection for the frozen six-fold acoustic weights. No device grant."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PINS = {
    "audcard_gate.py":"c059d80932bb29f31c1b5057aaf1aaedd1babfb337a46f3ce6113eee72f8cbeb",
    "hia_draft.py":"630da7566b5152bb6a2060014c3080529556114f4147d33c49974344fd80e3bf",
    "meta_source.py":"76c27a05ef794358f248aa3327d57bfd529b98abaacc5fbd3534a7afe71b81d9"
}
HEADS = ["winner","pos","veto","sharedMin","typedMin","sharedSplit","typedSplit"]
ARMS = ["clean","half","noise20"]
MAX = 1 << 26


def need(test, why):
    if not test:
        raise ValueError(why)


def sha(raw):
    return sha256(raw).hexdigest()


def line(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")+b"\n"


def program():
    import audcard_gate as g
    import hia_draft as d
    rank = next(f for f in g.program()["functions"] if f["name"]=="rank")
    # Four incoming slot proposals. 10 is the explicit refusal. One learned negative per call.
    names = [f"arg{i}" for i in range(12)]
    good = ["dc","mc","nc","uc","dx","mx","nx","ux","sa","sb","sc","sd"]
    b = d._Builder("g")
    caps = [9,MAX,MAX,MAX]*2+[10]*4
    legal = b.all(*(b.range_ok(x,n) for x,n in zip(names,caps,strict=True)))
    entry = dict(id="entry",params=list(map(d._typed,names)),ops=b.ops,term=dict(
        op="branch",cond=legal,then=dict(target="accept",args=names),**{"else":dict(target="bad",args=[])}))
    v = d._Builder("z")
    k, pick = v.k, v.mux
    ge = lambda a,b:v.emit("compare.ge",a,b)
    mul = lambda a,b:v.emit("int.mul.checked",a,b)
    lesser = lambda a,b:pick(ge(a,b),b,a)
    # r+1 = 2*n/(m+n) except at zero/zero, which becomes 1/1.
    def fraction(a,b):
        den = v.add(a,b)
        empty = v.eq(den,k(0))
        return pick(empty,k(1),mul(k(2),b)),pick(empty,k(1),den)
    def ratio(x,y):
        a,b = fraction("mc",x)
        c,e = fraction("mx",y)
        return ge(mul(a,e),mul(c,b))
    smaller = ge("mx","mc")
    same = v.eq("dc","dx")
    merged = v.all(smaller,ratio(lesser("nc","uc"),lesser("nx","ux")))
    split = v.all(smaller,ratio("nc","nx"),ratio("uc","ux"))
    reject = [merged,v.all(same,merged),split,v.all(same,split)]
    replies = [pick(test,k(10),x) for x,test in zip(good[-4:],reject,strict=True)]
    body = dict(id="accept",params=list(map(d._typed,good)),ops=v.ops,term=dict(op="ret",values=replies))
    bad = dict(id="bad",params=[],ops=[],term=dict(op="trap",code="bounds"))
    front = dict(name="front",params=list(map(d._typed,names)),returns=["i64"]*4,
                 effects=["trap"],entry="entry",blocks=[entry,body,bad])
    return dict(schema="hepta.hia.program.v9",module="saymargin",exports=["front","rank"],functions=[front,rank])


def runtime(root):
    for name,expected in PINS.items():
        need(sha((HERE/name).read_bytes())==expected,name)
    sys.path.insert(0,str(HERE))
    from meta_source import SourceSet
    src = SourceSet(root)
    vm = src.bind()
    from hepta.hia_program_runtime import HIAProgramTrap
    blob = line(program())[:-1]
    graph = vm.verify_program(blob)
    need(graph.canonical_bytes==blob,"graph")
    log = dict(program=graph.sha256,source=sha(blob),bytes=len(blob),rank=0,front=0,denied=0,
               steps=0,rejected_steps=0,loaded=len(src.check()))
    trace = sha256()
    def call(name,args,bad=False):
        try:
            r = vm.execute_program(graph,name,args,max_steps=512)
        except HIAProgramTrap as exc:
            need(bad and exc.code=="bounds" and exc.report["program_sha256"]==graph.sha256,"bounds")
            log["denied"] += 1
            log["rejected_steps"] += exc.report["steps"]
            return
        need(not bad and r["status"]=="returned" and r["program_sha256"]==graph.sha256 and
             r["function"]==name and r["word_bits"]==64 and r["claims"]["finite_core_execution"] is True,"vm")
        values = list(r["values"])
        need(len(values)==4 and all(type(x) is int for x in values),"result")
        trace.update(line([name,args,values,r["steps"]]))
        log[name] += 1
        log["steps"] += r["steps"]
        log["trace"] = trace.hexdigest()
        return values
    return call,log,src


def scalar(blocker, current, slots):
    d,m,n,u = blocker
    e,p,q,v = current
    def higher(a,b):
        return (a-m)*max(1,b+p)>=(b-p)*max(1,a+m)
    short = m<=p and higher(min(n,u),min(q,v))
    long = m<=p and higher(n,q) and higher(u,v)
    reject = [short,short and d==e,long,long and d==e]
    return [10 if denied else t for denied,t in zip(reject,slots,strict=True)]


def decide(row,front,call):
    import audcard_gate as g
    if row is not None:
        need(type(row) is list and len(row)==14 and all(type(x) is int and 0<=x<=MAX for x in row),"Q24")
        digits = row[:10]
        m,n = sorted(digits)[:2]
        u = min(row[10:])
        check = [m,u]+[MAX]*8
    else:
        digits = check = None
    d = g.order(call,digits,True,0)
    pos = g.order(call,digits,True,35)
    allowed = g.order(call,check,True,35)==0
    veto = pos if allowed else 10
    slots = [veto]*4
    if veto!=10:
        query = [d,m,n,u]
        for member in front:
            expect = scalar(member,query,slots)
            slots = call("front",member+query+slots)
            need(expect==slots,"gate mismatch")
    return [d,pos,veto]+slots


def controls(root):
    call,log,src = runtime(root)
    points = [[0,0,0,0],[0,0,1,1],[0,2,7,3],[1,2,7,3],[2,1,5,8],[3,2,2,0],
              [1,2,3,1],[9,MAX,MAX,MAX],[9,0,MAX,MAX],[0,MAX,MAX,0],
              [1,1,MAX,MAX-1],[0,0,1,0],[0,0,0,1],[0,MAX-1,MAX,MAX-2]]
    for a in points:
        for b in points:
            for slots in [[0,0,0,0],[1,10,2,10],[10]*4]:
                need(call("front",a+b+slots)==scalar(a,b,slots),"cross multiplication")
    for j,n in enumerate([9,MAX,MAX,MAX]*2+[10]*4):
        for x in [-1,n+1]:
            args = [0]*12
            args[j] = x
            call("front",args,True)
    need(decide(None,points,call)==[10]*7,"missing")
    need(decide([0,0]+[MAX]*12,points,call)==[0]+[10]*6,"tie")
    need(decide([1]+[MAX]*13,[[0,1,MAX,MAX]],call)==[0]*3+[10]*4,"front")
    need(decide([1]+[MAX]*13,[],call)==[0]*7,"empty")
    need(log["denied"]==24 and log["front"]==589 and log["rank"]==12,"coverage")
    src.check()
    return log


def predict(root,stamp,weight,table,raw):
    need(sha(raw)==stamp and len(raw)<=400000,"acoustic bytes")
    pack = json.loads(raw)
    need(pack["weight"]==weight and sha(line(pack["front"]))==table,"binding")
    front = pack["front"]
    need(len(front)<=168 and all(type(t) is list and len(t)==4 and
         all(type(z) is int and 0<=z<=k for z,k in zip(t,[9,MAX,MAX,MAX],strict=True))
         for t in front),"front")
    call,log,src = runtime(root)
    arms = {}
    for condition in ARMS:
        rows = pack["scores"][condition]
        need(len(rows)==216,"queries")
        arms[condition] = [decide(row,front,call) for row in rows]
    need(pack["silence"] is None,"silence")
    quiet = decide(None,front,call)
    used = sum(int(t[2]!=10) for a in arms.values() for t in a)
    need(log["rank"]==1947 and log["front"]==len(front)*used and log["denied"]==0,"calls")
    need(quiet==[10]*7,"quiet")
    src.check()
    return dict(source=sha(Path(__file__).read_bytes()),acoustic=stamp,weight=weight,table=table,
                vm=log,heads=HEADS,arms=arms,quiet=quiet)


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) in (3,5),"use -IB")
    root = Path(sys.argv[1])
    if len(sys.argv)==3:
        need(sys.argv[2]=="--selftest","control")
        result = controls(root)
    else:
        result = predict(root,*sys.argv[2:],sys.stdin.buffer.read(400001))
    sys.stdout.buffer.write(line(result))
