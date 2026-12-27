"""Native guard and feedback-tree lookup, with per-request planning on demand."""
import argparse
import base64
from contextlib import contextmanager
from decimal import Decimal, localcontext
from hashlib import sha256
from itertools import product
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import compact as c
from portable import Portfolio, CHECKPOINT, Prefix, ROOT, DEFAULT, torch, train, np, build
from plan import MODES, CAP, PROB, lattice
from online import backup

PACK = "82c061322e918eeacbb3098186d20b71d8bc85151bb1951208fb679080d6de2c"
TREE = "80f48a954a3260eb149727149d02e78d4076bbb134ee4a668c9c8b35880ddae5"
REPORT = ROOT / "compact.json"
WIDTHS = (32,32,36,108)
WORD_BITS = 3*c.WIDTH
MAX_WORD = (1 << WORD_BITS)-1
SCALE = 1 << 52
REPLAN = 5


def threshold():
    """Round the required posterior confidence up conservatively."""
    with localcontext() as ctx:
        ctx.prec = 80
        lower = Decimal(-2).exp()
        tail = 1-lower
        d = Decimal(4*CAP)/c.S
        allowed = lower*((2*Decimal(str(c.TOL))).exp()-1)
        return int(SCALE*(tail-allowed)/(tail-d))+1


GATE = threshold()


def source():
    """A six-i64 HIA kernel. Validate operands before any checked shift."""
    params = ",".join(f"{s}:i64" for s in ("word","pos","left","mask","mass","ready"))
    lines = ["hia-asm.v1 hepta.hia.program.v8 compact_tree_v1","exports(step)",
             f"fn step({params}) -> (i64) effects(trap) entry(entry)",f"block entry({params})"]

    def add(name, expression, kind="i64"):
        lines.append(f"  {name}:{kind} = {expression}")
        return name

    def flag(name, expression):
        return add(name,expression,"bool")

    constants = dict(bad=-1,limit=MAX_WORD,last=c.WIDTH-1,full=15,scale=SCALE,gate=GATE)
    for i in range(8):
        constants[f"k{i}"] = i
    for key,value in constants.items():
        add(key,'const() {"value":'+str(value)+'}')
    valid = None
    for name,low,high in (("word","k0","limit"),("pos","k0","last"),("left","k1","k4"),
                          ("mask","k0","full"),("mass","k0","scale"),("ready","k0","k1")):
        flag("lo_"+name,f"compare.ge({name},{low})")
        flag("hi_"+name,f"compare.le({name},{high})")
        ok = flag("ok_"+name,f"bool.and(lo_{name},hi_{name})")
        if name in ("pos","left"):
            add("safe_"+name,f"select({ok},{name},{low})")
        valid = ok if not valid else flag("valid_"+name,f"bool.and({valid},{ok})")
    add("depth","int.sub.checked(k4,safe_left)")
    add("base","int.shl.checked(k1,depth)")
    add("endpos","int.add.checked(base,base)")
    add("node","int.add.checked(safe_pos,k1)")
    flag("a","compare.ge(node,base)")
    flag("b","compare.lt(node,endpos)")
    flag("onlevel","bool.and(a,b)")
    flag("state",f"bool.and({valid},onlevel)")
    add("shift","int.mul.checked(k3,safe_pos)")
    add("chunk","int.shr.checked(word,shift)")
    add("act","bit.and(chunk,k7)")
    flag("stop","compare.eq(act,k0)")
    add("nonzero","select(stop,k1,act)")
    add("bitpos","int.sub.checked(nonzero,k1)")
    add("bit","int.shl.checked(k1,bitpos)")
    add("available","bit.and(bit,mask)")
    flag("enabled","compare.ne(available,k0)")
    flag("eligible","bool.or(stop,enabled)")
    add("action","select(eligible,act,bad)")
    flag("low","compare.lt(mass,gate)")
    flag("cold","compare.eq(ready,k0)")
    flag("need","bool.and(low,cold)")
    flag("root","compare.eq(safe_pos,k0)")
    add("ask","select(root,k5,bad)")
    add("answer","select(need,ask,action)")
    add("result","select(state,answer,bad)")
    return ("\n".join(lines+["  ret(result)","end"])+"\n").encode("ascii")


@contextmanager
def compiled(backend):
    data = source()
    with TemporaryDirectory() as temp:
        path = Path(temp)/"step.hepta"
        path.write_bytes(data)
        with build(backend,program_path=path,expected_bytes=data,argc=6,entry="step") as result:
            yield result


def reference(word,pos,left,mask,mass,ready):
    if (not 0 <= word <= MAX_WORD or not 0 <= pos < c.WIDTH or not 1 <= left <= CAP
        or not 0 <= mask <= 15 or not 0 <= mass <= SCALE or ready not in (0,1)
        or (pos+1).bit_length() != CAP-left+1):
        return -1
    if mass < GATE and not ready:
        return REPLAN if pos == 0 else -1
    act = (word >> (3*pos)) & 7
    return act if not act or mask & (1 << (act-1)) else -1


def archived_policy():
    return c.restore(json.loads(REPORT.read_bytes())["controllers"]["one_hot"])


def word_at(blob, code):
    """Read at most seven bytes at the start of the code's 45-bit field."""
    if type(code) is not int or not 0 <= code < c.N:
        raise ValueError("invalid code")
    offset,shift = divmod(code*WORD_BITS,8)
    return (int.from_bytes(blob[offset:offset+7],"little") >> shift) & MAX_WORD


def terminal(decoder, anchors, code):
    """One proposed code, 81 exits, 64 possible targets. Discard after the request."""
    tiers = []
    for m in MODES:
        prev, outputs = None, []
        for j in range(3):
            prev = decoder.update(m,code,j,prev)
            outputs.append(decoder.finish(m,prev)[None])
        tiers.append(np.stack(outputs))
    u = c.qualities(tiers,anchors)[0][:,0]
    if not np.isfinite(u).all() or (u < 0).any() or (u > 1).any():
        raise ValueError("invalid terminal utility")
    return np.exp(-2*u)


class Live:
    """No DAG until the first hard request. No table of action quotes at any time."""
    def __init__(self, call, blob, pack=DEFAULT):
        if type(blob) is not bytes or len(blob)!=c.SIZE or sha256(blob).hexdigest()!=TREE:
            raise ValueError("unexpected policy")
        raw = Path(pack).read_bytes()
        if (sha256(raw).hexdigest()!=PACK or CAP!=4 or WORD_BITS!=45 or c.N!=64 or
            PROB.tolist()!=[[.95,.90,.55,.50],[.55,.50,.95,.90]] or c.S!=2**32):
            raise ValueError("policy belongs to another pack or service law")
        saved = json.loads(raw)
        arrays = base64.b64decode(saved["arrays"],validate=True)
        if saved["version"]!=1 or sha256(arrays).hexdigest()!=saved["sha256"]:
            raise ValueError("wrong array bundle")
        self.network = Portfolio(CHECKPOINT)
        if train.checksum(self.network.net.state_dict().values())!=saved["checkpoint"]:
            raise ValueError("wrong network")
        self.decoder = Prefix.__new__(Prefix)
        self.decoder.layers = []
        self.anchors = []
        with np.load(io.BytesIO(arrays),allow_pickle=False) as data:
            for m,width in enumerate(WIDTHS):
                a,d = data[f"anchors{m}"],data[f"digits{m}"]
                if (a.shape!=(c.N,width) or not np.isfinite(a).all() or d.dtype!=np.uint8
                    or d.shape!=(3,c.N,width) or d.max()>3):
                    raise ValueError("invalid arrays")
                self.anchors.append(a)
                self.decoder.layers.append(tuple(d))
        self.blob,self.call,self.graph = blob,call,None

    def replan(self,code,p):
        if self.graph is None:
            self.graph = lattice()
        costs = terminal(self.decoder,self.anchors,code)
        per_exit = np.einsum("ij,j->i",costs,p)[:,None]
        actions,_ = c.bellman(self.graph,per_exit)
        tree = c.full_history(self.graph,actions)[:,0]
        return sum(int(act) << (3*i) for i,act in enumerate(tree))

    def dispatch(self,p,attempt):
        if (p.shape!=(c.N,) or not np.isfinite(p).all() or (p<0).any() or
            (p>1).any() or abs(p.sum()-1)>1.e-12):
            raise ValueError("invalid posterior")
        code = int(p.argmax())
        mass = int(float(p[code])*SCALE)
        word = word_at(self.blob,code)
        events = []
        ready = pos = 0

        def decide(x,f):
            nonlocal word,ready
            left = CAP-sum(x)-sum(f)
            mask = sum(1<<m for m in MODES if x[m]<2)
            a = self.call(word,pos,left,mask,mass,ready)
            if a == REPLAN and not ready and not pos:
                word = self.replan(code,p)
                ready = 1
                a = self.call(word,pos,left,mask,mass,ready)
            if a not in range(5):
                raise ValueError("HIA refused the action")
            events.append(a)
            return a-1

        def step(m):
            nonlocal pos
            bit = attempt(m)
            if type(bit) is not bool:
                raise ValueError("expected one boolean completion")
            pos = 2*pos+1+int(bit)
            return bit

        media,x,f = self.decoder.run(code,decide,step)
        result = dict(outputs=media,code=code,cached=not ready,success=x,expired=f,actions=events)
        return result,word

    @torch.no_grad()
    def posterior(self,inputs):
        if len(inputs)!=4:
            raise ValueError("expected four input streams")
        obs = []
        for row,width in zip(inputs,WIDTHS,strict=True):
            v = torch.zeros(width) if row is None else torch.as_tensor(row,dtype=torch.float32)
            if v.shape!=(width,) or not v.isfinite().all():
                raise ValueError("invalid input")
            obs.append(v[None])
        return self.network.net(obs,self.network.tables).double().softmax(1).numpy()[0]

    def __call__(self,inputs,attempt):
        return self.dispatch(self.posterior(inputs),attempt)[0]


def exercise(call,interpret):
    count = interpreted = extremes = 0
    # Every valid depth/position, every mask, every three-bit action.
    for pos,mask,a in product(range(c.WIDTH),range(16),range(8)):
        left = CAP+1-(pos+1).bit_length()
        for mass,ready in ((GATE-1,0),(GATE-1,1),(GATE,0),(GATE+1,0)):
            args = (a << (3*pos),pos,left,mask,mass,ready)
            if call(*args)!=reference(*args):
                raise AssertionError(args)
            count += 1
    for slot in range(6):
        for x in (-(1<<63),-1,0,1,2,4,8,15,GATE-1,GATE,SCALE,SCALE+1,(1<<63)-1):
            row = [4,0,4,15,GATE,0]
            row[slot] = x
            if call(*row)!=reference(*row) or interpret(*row)!=reference(*row):
                raise AssertionError(row)
            interpreted += 1
            extremes += 1
    return dict(combinations=count,extremes=extremes,interpreted=interpreted)


def check_packed(model):
    """Verification only. Reconstruct and discard the original quotes one code at a time."""
    graph = lattice()
    tiers = list(model.decoder.tiers())
    paths = decisions = 0
    worst = 0.
    for k in range(c.N):
        diag = terminal(model.decoder,model.anchors,k)[:,k:k+1]
        rows,optimal,rounded = backup(graph,diag)
        worst = max(worst,float(rounded[0]-optimal[0]))
        word = word_at(model.blob,k)
        for bitstring in product((False,True),repeat=CAP):
            stream = iter(bitstring)
            result,used = model.dispatch(np.eye(1,c.N,k)[0],lambda m:next(stream))
            node = c.ROOT_NODE
            expected = []
            for i,bit in enumerate(bitstring):
                action = int(rows[node][:,0].argmax())
                if c.read(model.blob,k,c.index(bitstring[:i]))!=action:
                    raise AssertionError("uncompressed quote mismatch")
                expected.append(action)
                if not action:
                    break
                edge = next(e for e in graph[node] if e[0]+1==action)
                node = edge[2 if bit else 3]
            if (not result["cached"] or word!=used or result["actions"]!=expected
                or (result["success"],result["expired"])!=node):
                raise AssertionError("path mismatch")
            for m in MODES:
                np.testing.assert_array_equal(result["outputs"][m],tiers[m][node[0][m],k])
            paths += 1
            decisions += len(expected)
        del rows
    if model.graph is not None or worst>c.MAX_ONE_HOT_EXCESS:
        raise AssertionError("failed lazy loading or excess certificate")
    return dict(paths=paths,native_actions=decisions,media_arrays=4*paths,
                lazy_planner=True,max_one_hot_excess=worst)


class Compare:
    """Verification wrapper. Return the actual machine result after differential testing."""
    def __init__(self,call):
        self.call = call
        self.count = self.replans = 0

    def __call__(self,*args):
        value = self.call(*args)
        if value!=reference(*args):
            raise AssertionError(args)
        self.count += 1
        self.replans += value==REPLAN
        return value


def check_sessions(model,name,group,report):
    """Run the single-request serving path. Integrate each used tree separately for scoring."""
    n,seed = 2048,47492520+group
    service_seed = 47492540+group
    rng = np.random.default_rng(service_seed)
    inputs,targets = train.dataset(n,seed,bool(group),"cpu")
    if train.checksum(inputs+targets)!=report["sha256"]:
        raise ValueError("test cohort changed")
    tiers = list(model.decoder.tiers())
    counts = [model.call.count,model.call.replans]
    codes,words,exits = [],[],[]
    total = reused = failures = 0
    trace = sha256()
    for i in range(n):
        law = PROB[rng.integers(2)]
        stream = iter(rng.random(CAP))
        def attempt(m):
            return bool(next(stream)<law[m])
        posterior = model.posterior([x[i] for x in inputs])
        result,word = model.dispatch(posterior,attempt)
        code = result["code"]
        x,f = result["success"],result["expired"]
        confidence = posterior.max()
        bound = .5*np.log1p((confidence*c.MAX_ONE_HOT_EXCESS+
                           (1-confidence)*(1-c.MIN_MOMENT))/c.MIN_MOMENT)
        if (result["cached"]!=(bound<=c.TOL) or sum(x)+sum(f)>CAP
            or sum(x)+sum(f)!=sum(a>0 for a in result["actions"])):
            raise AssertionError("gate or ledger mismatch")
        for m in MODES:
            if not np.array_equal(result["outputs"][m],tiers[m][x[m],code]):
                raise AssertionError("wrong incremental media")
        trace.update(bytes([code,int(result["cached"]),*x,*f,len(result["actions"]),*result["actions"]]))
        trace.update(word.to_bytes(6,"little"))
        codes.append(code)
        words.append(word)
        exits.append(c.IDX[x])
        total += len(result["actions"])
        failures += sum(f)
        reused += result["cached"]
    calls = model.call.count-counts[0]
    replans = model.call.replans-counts[1]
    if calls!=total+replans or replans!=n-reused:
        raise AssertionError("native dispatch count")
    # Independent scoring only after generation. This work is absent in --serve.
    truth = targets[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
    dictionary = [v.double().numpy() for v in train.dictionary("cpu")[1]]
    score,_,decoded = c.qualities(tiers,dictionary)
    if not (decoded==np.arange(c.N)).all():
        raise AssertionError("tier mismatch")
    actual = np.exp(-2*score[:,codes,truth])
    def select(bits):
        return (np.asarray(words,dtype=np.int64) >> (3*c.index(bits))) & 7
    exact,_,debits = c.enumerate_law(select,actual,actual)
    sampled = actual[exits,np.arange(n)]
    correct = int(np.sum(codes==truth))
    error = abs(c.ce(exact)-report["arms"]["guarded"]["ce"])
    if error>1.e-11 or correct!=report["correct"] or reused!=report["guard"]["reused"]:
        raise AssertionError((name,correct,reused,error))
    return dict(seed=seed,service_seed=service_seed,requests=n,correct=correct,reused=reused,
                replans=replans,native_calls=calls,native_actions=total,failed_slots=failures,
                media_arrays=4*n,mean_debits=float(debits.mean()),exact_ce=c.ce(exact),
                archived_ce_difference=error,sampled_ce=c.ce(sampled),trace_sha256=trace.hexdigest())


def verify(backend,blob):
    with compiled(backend) as (call,interpret,build_info):
        tests = exercise(call,interpret)
        model = Live(Compare(call),blob)
        if model.graph is not None or hasattr(model,"lookup") or hasattr(model,"cost"):
            raise AssertionError("unexpected initialization")
        packed = check_packed(model)
        data = json.loads(REPORT.read_bytes())
        sessions = {}
        for group,name in enumerate(("iid","ood")):
            sessions[name] = check_sessions(model,name,group,data["groups"][name])
        return dict(build=build_info,source_pack=PACK,policy_sha256=sha256(blob).hexdigest(),
                    policy_bytes=len(blob),anchor_bytes=sum(v.nbytes for v in model.anchors),
                    packet_bytes=sum(v.nbytes for layers in model.decoder.layers for v in layers),
                    scale=SCALE,gate=GATE,gate_mass=GATE/SCALE,tests=tests,
                    packed=packed,sessions=sessions,total_verified_calls=model.call.count)


def serve(backend,blob):
    with compiled(backend) as (call,_,_):
        model = Live(call,blob)
        for line in sys.stdin:
            row = json.loads(line)
            bits = row["completed"]
            if len(bits)!=CAP or any(type(bit) is not bool for bit in bits):
                raise ValueError("expected four boolean completions")
            stream = iter(bits)
            result = model(row["inputs"],lambda m:next(stream))
            result["outputs"] = [v.tolist() for v in result["outputs"]]
            print(json.dumps(result,allow_nan=False),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("backend",type=Path,nargs="?")
    parser.add_argument("--blob",type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--export",action="store_true")
    mode.add_argument("--serve",action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    if args.export:
        sys.stdout.buffer.write(archived_policy())
    elif args.backend is None:
        parser.error("provide the pinned HIA backend directory")
    else:
        blob = args.blob.read_bytes() if args.blob else archived_policy()
        if args.serve:
            serve(args.backend,blob)
        else:
            print(json.dumps(verify(args.backend,blob),indent=2,allow_nan=False))
