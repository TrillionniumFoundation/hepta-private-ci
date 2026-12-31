"""Retrospective blind confidence routing. Only the committed anonymous signal enters this program."""
from hashlib import sha256
import base64
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
PINS = {
    "audcard_predict.py": "9121c7c77169f89aa3c235c781b36e32e2c3599a479c0bc3b94eafe25e6cc3e6",
    "hia_draft.py": "630da7566b5152bb6a2060014c3080529556114f4147d33c49974344fd80e3bf",
    "meta_source.py": "76c27a05ef794358f248aa3327d57bfd529b98abaacc5fbd3534a7afe71b81d9"
}
SIGNAL = "3b8b4013442dfecff4a539b38c1ad66b10e5278c230412ab877fe5bd4873f982"
FIRST = "8eea8a7cead7dfeea783c3771f71e7b615b8e6f6989c959328dcf023ba5ca591"
MAX = 1 << 26
A_MAX = 11408507
V_MAX = 106496
SETTINGS = {"full":(0,0), "audio":(35,0), "image":(0,120), "joint":(35,120), "strict":(70,240)}


def need(ok, code):
    if not ok:
        raise ValueError(code)


def key(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def sha(b):
    return sha256(b).hexdigest()


def program():
    import hia_draft as d

    def fn(name, xs, caps, ys, v, values):
        b = d._Builder("t")
        gates = [b.range_ok(x,n) for x,n in zip(xs,caps,strict=True)]
        entry = dict(id="entry", params=list(map(d._typed, xs)), ops=b.ops, term={
            "op":"branch", "cond":b.all(*gates), "then":dict(target="good",args=xs),
            "else":dict(target="bad",args=[])})
        body = dict(id="good", params=list(map(d._typed,ys)), ops=v.ops, term=dict(op="ret",values=values))
        bad = dict(id="bad", params=[], ops=[], term=dict(op="trap",code="bounds"))
        return dict(name=name, params=list(map(d._typed,xs)), returns=["i64"]*len(values), effects=["trap"],
                    entry="entry", blocks=[entry,body,bad])

    # Accept a ten-way cost vector. Equal costs keep the lower-index winner,
    # but any nonzero threshold rejects ties. Missing input always returns 10.
    raw = ["cost"+str(i) for i in range(10)]
    x = ["x"+str(i) for i in range(10)]
    v = d._Builder("r")
    k, pick, add = v.k, v.mux, v.add
    mul = lambda a,b:v.emit("int.mul.checked",a,b)
    lt = lambda a,b:v.emit("compare.lt",a,b)
    ge = lambda a,b:v.emit("compare.ge",a,b)
    best, second, winner = x[0], k(MAX+1), k(0)
    for j in range(1,10):
        improve = lt(x[j],best)
        second = pick(improve, best, pick(lt(x[j],second), x[j], second))
        best = pick(improve, x[j], best)
        winner = pick(improve, k(j), winner)
    gap = v.emit("int.sub.checked",second,best)
    left = mul(gap, k(1000))
    right = mul("threshold", pick(v.eq("acoustic",k(1)), add(second,best), second))
    enough = pick(v.eq("acoustic",k(1)), pick(lt(right,left),k(1),k(0)), pick(ge(left,right),k(1),k(0)))
    confident = v.all(lt(best,second),ge("maximum",best),v.eq(enough,k(1)))
    accept = v.all(v.eq("available",k(1)),v.either(v.eq("threshold",k(0)),confident))
    result = pick(accept,winner,k(10))
    rank = fn("rank",raw+["present","is_audio","permille","bound"],[MAX]*10+[1,1,1000,MAX],
              x+["available","acoustic","threshold","maximum"],v,[result,winner,best,second])

    # Bind each surviving assignment to the same slot and quantity in both phases.
    v = d._Builder("p")
    k, add, pick = v.k, v.add, v.mux
    mul = lambda a,b:v.emit("int.mul.checked",a,b)
    tens = lambda a:v.emit("int.div.checked",a,k(10))
    unit = lambda a:v.emit("int.rem.checked",a,k(10))
    seen = v.emit("compare.lt","ink",k(10))
    ok = v.all(v.emit("compare.lt","sound",k(10)),seen)
    amount = pick(seen,add("ink",k(1)),k(0))
    z = add(tens("idnum"),mul(unit("idnum"),k(2)))
    z = add(z,mul("sound",k(3)))
    z = add(z,mul(tens(amount),k(4)))
    z = add(z,mul(unit(amount),k(5)))
    check = [pick(ok,unit(add(z,k(n))),k(10)) for n in (6,12)]
    bind = fn("bind",["index","slot","digit"],[39,10,10],["idnum","sound","ink"],v,
              ["sound",amount,*check])
    return dict(schema="hepta.hia.program.v9", module="audcard", exports=["bind","rank"], functions=[bind,rank])


def compile_ops(root):
    from meta_source import SourceSet
    src = SourceSet(root)
    vm = src.bind()
    from hepta.hia_program_runtime import HIAProgramTrap
    blob = key(program())
    graph = vm.verify_program(blob)
    need(graph.canonical_bytes == blob, "graph")
    log = dict(program=graph.sha256, source=sha(blob), bytes=len(blob), rank=0, bind=0, denied=0,
               steps=0, rejected_steps=0, loaded=len(src.check()))
    trace = sha256()
    def call(name, args, bad=False):
        try:
            r = vm.execute_program(graph,name,args,max_steps=512)
        except HIAProgramTrap as e:
            need(bad and e.code=="bounds" and e.report["program_sha256"]==graph.sha256, "bad trap")
            log["denied"] += 1
            log["rejected_steps"] += e.report["steps"]
            return
        need(not bad and r["status"]=="returned" and r["program_sha256"]==graph.sha256 and
             r["function"]==name and r["word_bits"]==64 and r["claims"]["finite_core_execution"] is True, "VM")
        values = list(r["values"])
        need(len(values)==4 and all(type(x) is int for x in values), "response")
        log[name] += 1
        log["steps"] += r["steps"]
        trace.update(key([name,args,values,r["steps"]])+b"\n")
        log["trace"] = trace.hexdigest()
        return values
    return call,log,src


def order(call, numbers, audio, limit):
    values = numbers if numbers is not None else [0]*10
    ceiling = A_MAX if audio else V_MAX
    reply = call("rank",values+[int(numbers is not None),int(audio),limit,ceiling])
    j, h = sorted(range(10),key=values.__getitem__)[:2]
    m, n = values[j], values[h]
    good = (1000*(n-m)>limit*(m+n)) if audio else (1000*(n-m)>=limit*n)
    allowed = numbers is not None and (limit == 0 or (m < n and m <= ceiling and good))
    need(reply == [j if allowed else 10, j, m, n], "rank arithmetic")
    return reply[0]


def bind(call, idx, s, f):
    a,b,q,r = call("bind",[idx,s,f])
    need(a == s and b == (f+1 if f < 10 else 0), "selection")
    proposal = [None if a == 10 else a, b or None]
    if None in proposal:
        need(q == r == 10, "abstention")
        return proposal,None
    checks = [q,r]
    for step,expected in enumerate(checks,1):
        fields = f"{idx:02d}{a}{b:02d}{step}"
        need(sum((j+1)*int(d) for j,d in enumerate(fields))%10 == expected, "routing check")
    return proposal,checks


def controls(call):
    trial = 0
    for i in (0,9,10,39):
        for s in range(11):
            for f in range(11):
                bind(call,i,s,f)
                trial += 1
    for audio in (False,True):
        for threshold in (0,35,70,120,240):
            order(call,None,audio,threshold)
            for j in range(10):
                for a,b in [(0,0),(0,1),(88,100),(76,100),(965,1035),(930,1070),
                            (A_MAX,A_MAX*2),(A_MAX+1,A_MAX*2),(MAX,MAX)]:
                    cost = [MAX]*10
                    cost[j], cost[(j+1)%10] = a,b
                    order(call,cost,audio,threshold)
    for name,limits in [("rank",[MAX]*10+[1,1,1000,MAX]), ("bind",[39,10,10])]:
        for j,cap in enumerate(limits):
            for v in (-1,cap+1):
                row = [0]*len(limits)
                row[j] = v
                call(name,row,True)
    return trial


def sensor(raw):
    import audcard_predict as base
    import numpy as np
    need(sha(raw) == SIGNAL, "only the original blinded observations")
    calibration, pairs = json.loads(raw)
    pen, ear = base.frozen()
    pictures, starts = pen.bank()
    fixed = base.features(pictures)
    bank = tuple(ear._features(base64.b64decode(row, validate=True),(1.,))[0] for row in calibration)
    def visual(image):
        if not image.any():
            return None
        vectors = base.features(image)
        cost = sum(w*np.rint(4096*np.clip(1-a @ b.T,0,2)).astype("i8")
                   for w,a,b in zip((6,4,3),vectors,fixed,strict=True))
        return np.minimum.reduceat(cost,starts,axis=1)[0].tolist()
    acoustic, optical = [], []
    for u,v in pairs:
        pcm = base64.b64decode(u,validate=True)
        image = np.frombuffer(base64.b64decode(v,validate=True),dtype="u1").reshape(1,8,8)
        need(ear._features(bytes(len(pcm)),ear.WARP) is None and visual(np.zeros_like(image)) is None, "dropout")
        snd = ear._features(pcm,ear.WARP)
        if snd is None:
            acoustic.append(None)
        else:
            distance,_ = ear._distances(snd,bank)
            acoustic.append(np.rint(ear._pool(distance)*(1<<24)).astype("i8").tolist())
        optical.append(visual(image))
    need(len(acoustic)==len(optical)==40, "observations")
    return acoustic,optical,base.PINS


def run(root, data):
    for k,v in PINS.items():
        need(sha((HERE/k).read_bytes())==v, k)
    call,log,src = compile_ops(root)
    if data is None:
        trials = controls(call)
        src.check()
        return dict(synthetic_bindings=trials,vm=log)
    audio, image, locks = sensor(data)
    predictions, statistics = {}, {}
    for profile,(a,v) in SETTINGS.items():
        voices = [order(call,x,True,a) for x in audio]
        eyes = [order(call,x,False,v) for x in image]
        absent_audio = [order(call,None,True,a)]*40
        absent_image = [order(call,None,False,v)]*40
        modes = dict(main=(voices,eyes), no_audio=(absent_audio,eyes), no_image=(voices,absent_image),
                     silence=(absent_audio,eyes), empty=(voices,absent_image),
                     swap_audio=(voices[1:]+voices[:1],eyes), swap_image=(voices,eyes[1:]+eyes[:1]))
        arms, checks = {}, {}
        for name,(choices,quantities) in modes.items():
            pairs = [bind(call,i,s,f) for i,(s,f) in enumerate(zip(choices,quantities,strict=True))]
            arms[name] = [p for p,_ in pairs]
            checks[name] = [c for _,c in pairs]
        original = dict(blind=SIGNAL,arms=arms,pins=locks)
        if profile == "full":
            need(sha(key(original)+b"\n") == FIRST, "Q24 changed a sealed decision")
        predictions[profile] = dict(original, gate=dict(program=log["program"],profile=profile,
                                    permille=[a,v],audio_limit=A_MAX,source=sha(Path(__file__).read_bytes())),
                                    checks=checks)
        statistics[profile] = dict(audio=40-voices.count(10),image=40-eyes.count(10),
                                   ready=40-checks["main"].count(None))
    need(log["rank"]==410 and log["bind"]==1400, "call coverage")
    src.check()
    return dict(parent=FIRST, signal=SIGNAL, costs=sha(key([audio,image])), vm=log,
                counts=statistics,predictions=predictions)


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) in (2,3), "use -IB VM_ROOT [--selftest]")
    if len(sys.argv)==3:
        need(sys.argv[2]=="--selftest", "mode")
        data = None
    else:
        data = sys.stdin.buffer.read(1300001)
    sys.stdout.buffer.write(key(run(Path(sys.argv[1]),data))+b"\n")
