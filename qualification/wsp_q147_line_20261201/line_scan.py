"""Exact real-affine Q147 policy-cell scan on the disclosed old128 archive.

This does not prove completeness over coordinate-rounded F64 interpolation.
Actual KEEP actions are the baseline. Selected F64 candidates are re-executed.
No new environment, body forward, gradient, or final512 access is allowed.
"""
from pathlib import Path
from fractions import Fraction as F
from functools import lru_cache
from collections import defaultdict
import ast, copy, gzip, hashlib, io, json, math, os, resource, struct, sys, time, zipfile

ARCHIVE_SHA = "5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca"
MODEL_SHA = "56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437"
DIRECTIONS = ["EDIT", "GD128_FULL"]
MIN_MEAN_GAIN = F(1, 2**20)
MAX_EVENTS = 500000
MAX_CPU = 600
START = None
WORK = defaultdict(int)
TIMES = defaultdict(float)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def dump(p, x):
    with p.open("x") as f:
        json.dump(x, f, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())

def check_budget():
    if START is not None and time.process_time() - START > MAX_CPU:
        raise TimeoutError("frozen 600 CPU-second scientific budget exhausted")

def choose(scores, mask):
    best = 0
    for a in range(1, 6):
        if mask[a] and scores[a] > scores[best]:
            best = a
    return best

def matrix_npy(raw):
    assert raw[:6] == b"\x93NUMPY" and raw[6] in [1, 2, 3]
    size = 2 if raw[6] == 1 else 4
    n = int.from_bytes(raw[8:8+size], "little")
    h = ast.literal_eval(raw[8+size:8+size+n].decode().strip())
    assert h["descr"] == "<f8" and not h["fortran_order"]
    assert len(h["shape"]) == 2
    nr, nc = h["shape"]
    b = raw[8+size+n:]
    assert len(b) == nr * nc * 8
    return [tuple(row) for row in struct.iter_unpack("<" + str(nc) + "d", b)]

def common_dyadics(values):
    rats = [x.as_integer_ratio() for x in values]
    exponent = max(d.bit_length()-1 for _, d in rats)
    return [n << (exponent - (d.bit_length()-1)) for n, d in rats], exponent

def rows(model):
    n = model["network"]
    return [n["w2"][j] + [n["b2"][j]] for j in range(3)]

def sum49(products):
    assert len(products) == 49
    lanes = list(products[:8])
    for start in range(8, 48, 8):
        for k in range(8):
            lanes[k] += products[start+k]
    subtotal = ((lanes[0]+lanes[1])+(lanes[2]+lanes[3])) + ((lanes[4]+lanes[5])+(lanes[6]+lanes[7]))
    return 0.0 + (subtotal + products[48])

def q_forward(h, q):
    return [sum49([x*y for x, y in zip(h, row)]) for row in q]

def value_at(world, i, actions, values):
    a = actions[i]
    if a in [0, 4, 5]:
        return world["terminal"][i][a]
    return sum((p * (values[nxt] - fee) for p, nxt, fee in world["edges"][i][a-1]), F(0))

def reverse_dp(world, actions):
    vals = [F(0)] * len(actions)
    for i in world["order"]:
        vals[i] = value_at(world, i, actions, vals)
    return vals

def recursive_dp(world, actions):
    @lru_cache(None)
    def value(i):
        a = actions[i]
        if a in [0, 4, 5]:
            return world["terminal"][i][a]
        return sum((p * (value(nxt) - fee) for p, nxt, fee in world["edges"][i][a-1]), F(0))
    return [value(i) for i in range(len(actions))]

def load(archive, out):
    raw = archive.read_bytes()
    assert len(raw) == 52410014 and sha(raw) == ARCHIVE_SHA
    worlds = []
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        original = gzip.decompress(z.read("repair/candidates/KEEP.MODEL.json.gz"))
        assert sha(original) == MODEL_SHA
        model = json.loads(original)
        endpoints = {a: json.loads(gzip.decompress(z.read("repair/candidates/"+a+".MODEL.json.gz"))) for a in DIRECTIONS}
        q = {"KEEP": rows(model), **{a: rows(m) for a, m in endpoints.items()}}
        for m in endpoints.values():
            for key in ["w1", "b1"]:
                assert m["network"][key] == model["network"][key]
            assert m["network"]["w2"][3] == model["network"]["w2"][3]
            assert m["network"]["b2"][3] == model["network"]["b2"][3]
            assert {k:v for k,v in m.items() if k!="network"} == {k:v for k,v in model.items() if k!="network"}
        identities = []
        for index in range(128):
            check_budget()
            prefix = f"repair/confirmation/world_{index:03d}/"
            gr = gzip.decompress(z.read(prefix+"graph.private.json.gz"))
            ar = z.read(prefix+"arrays.private.npz")
            g = json.loads(gr)
            with zipfile.ZipFile(io.BytesIO(ar)) as a:
                hidden = matrix_npy(a.read("hidden.npy"))
                scores = {arm: matrix_npy(a.read(arm+"_scores.npy")) for arm in ["KEEP"]+DIRECTIONS}
            n = len(g["states"])
            assert n == len(hidden) == len(g["masks"]) == len(g["terminal"])
            assert all(len(h)==49 and h[48]==1.0 for h in hidden)
            # This is a new partial head execution, counted as such, not a full body forward.
            for arm in ["KEEP"] + DIRECTIONS:
                for i, h in enumerate(hidden):
                    got = q_forward(h, q[arm])
                    want = scores[arm][i][1:4]
                    assert struct.pack("<3d", *got) == struct.pack("<3d", *want), ("HEAD_PARITY", index, arm, i)
                    WORK["parity_head_state_evaluations"] += 1
                    WORK["parity_q_score_words"] += 3
            w = dict(index=index, graph=g, hidden=hidden, scores=scores,
                     masks=g["masks"], root=g["initial"], ticks=[s["tick"] for s in g["states"]],
                     terminal=[[F(v) for v in row] for row in g["terminal"]],
                     edges=[[[tuple([F(p), nxt, F(fee)]) for p,nxt,fee in edge] for edge in rr] for rr in g["edges"]])
            assert len(w["edges"]) == n
            parents = [set() for _ in range(n)]
            for i, rr in enumerate(w["edges"]):
                for edge in rr:
                    for p, nxt, fee in edge:
                        assert p > 0 and 0 <= nxt < n and w["ticks"][nxt] == w["ticks"][i]+1
                        parents[nxt].add(i)
            w["parents"] = parents
            w["order"] = sorted(range(n), key=lambda j:(w["ticks"][j],j), reverse=True)
            w["base_actions"] = [choose(s,m) for s,m in zip(scores["KEEP"],w["masks"])]
            w["baseline"] = reverse_dp(w, w["base_actions"])
            assert recursive_dp(w, w["base_actions"]) == w["baseline"]
            WORK["independent_baseline_world_dps"] += 1
            identities.append(dict(world=index, graph_sha256=sha(gr), arrays_sha256=sha(ar),
                                   state_order_sha256=g["state_order_sha256"], states=n))
            worlds.append(w)
    dump(out/"INPUT_IDENTITY.json", dict(archive_sha256=ARCHIVE_SHA, model_sha256=MODEL_SHA,
         worlds=identities, new_empirical_worlds=0, new_full_body_forwards=0, new_gradient_steps=0,
         head_parity="all old128, three archived Q147 heads, exact F64 words", counts=dict(WORK)))
    return model, original, endpoints, worlds

def affine_winner(lines, alpha):
    return min(lines, key=lambda a: (-lines[a][0]-alpha*lines[a][1], a))

def state_events(lines):
    roots = {F(0), F(1)}
    aa = sorted(lines)
    for j, a in enumerate(aa):
        for b in aa[j+1:]:
            if lines[a][1] != lines[b][1]:
                cross = (lines[b][0]-lines[a][0])/(lines[a][1]-lines[b][1])
                if 0 <= cross <= 1:
                    roots.add(cross)
    points = sorted(roots)
    current = initial = affine_winner(lines, F(0))
    events = []
    for lo, hi in zip(points, points[1:]):
        right = affine_winner(lines, (lo+hi)/2)
        if right != current:
            events.append((lo, 1, right))
            current = right
        at = affine_winner(lines, hi)
        if at != current:
            events.append((hi, 0, at))
            current = at
    return initial, events

def direction_events(worlds, q0, q1):
    allweights = [x for row in q0+q1 for x in row]
    ints, eq = common_dyadics(allweights)
    arows = [ints[i*49:(i+1)*49] for i in range(3)]
    brows = [ints[(i+3)*49:(i+4)*49] for i in range(3)]
    slopes = [[b-a for a,b in zip(ar,br)] for ar,br in zip(arows,brows)]
    events = defaultdict(list)
    initial = []
    for w in worlds:
        acts = []
        for i, h in enumerate(w["hidden"]):
            hi, eh = common_dyadics(h)
            den = 1 << (eq+eh)
            constant = choose([w["scores"]["KEEP"][i][a] if a in [0,4,5] else -math.inf for a in range(6)], w["masks"][i])
            assert constant in [0,4,5]
            lines = {constant:(F(w["scores"]["KEEP"][i][constant]), F(0))}
            for a in [1,2,3]:
                if w["masks"][i][a]:
                    j=a-1
                    lines[a] = (F(sum(x*y for x,y in zip(hi,arows[j])),den),
                                F(sum(x*y for x,y in zip(hi,slopes[j])),den))
            first, changes = state_events(lines)
            acts.append(first)
            for at, phase, action in changes:
                events[(at,phase)].append((w["index"],i,action))
        initial.append(acts)
        check_budget()
    assert len(events) <= MAX_EVENTS
    return initial, events

def apply_group(worlds, entries, actions, values):
    by_world = defaultdict(list)
    for wi, si, action in entries:
        by_world[wi].append((si,action))
    for wi, changes in by_world.items():
        w = worlds[wi]
        affected = set()
        stack = []
        for si, action in changes:
            assert actions[wi][si] != action
            actions[wi][si] = action
            if si not in affected:
                affected.add(si); stack.append(si)
        while stack:
            si = stack.pop()
            for parent in w["parents"][si]:
                if parent not in affected:
                    affected.add(parent); stack.append(parent)
        t=time.process_time()
        for si in sorted(affected, key=lambda j:(w["ticks"][j],j), reverse=True):
            values[wi][si] = value_at(w,si,actions[wi],values[wi])
        TIMES["incremental_dp_cpu_seconds"] += time.process_time()-t
        # Independent all-state recursive DP after EVERY affected-world transition group.
        t=time.process_time()
        independent = recursive_dp(w,actions[wi])
        assert independent == values[wi], ("INCREMENTAL_DIVERGENCE",wi)
        TIMES["independent_dp_cpu_seconds"] += time.process_time()-t
        WORK["independent_event_world_dps"] += 1
        WORK["independent_event_state_values"] += len(independent)
    return sorted(by_world)

def representative(lo, hi):
    if lo == hi:
        x=float(lo)
        return x if math.isfinite(x) and F(x)==lo else None
    x=float((lo+hi)/2)
    if not lo < F(x) < hi:
        x=float(lo)
        if F(x)<=lo:x=math.nextafter(x,math.inf)
    return x if lo < F(x) < hi else None

def scan(direction, worlds, initial, events, out):
    actions = [list(a) for a in initial]
    values = [reverse_dp(w,a) for w,a in zip(worlds,actions)]
    for w,a,v in zip(worlds,actions,values):
        assert v == recursive_dp(w,a)
    base_roots=[w["baseline"][w["root"]] for w in worlds]
    changed_at_zero=sum(a!=b for aa,w in zip(actions,worlds) for a,b in zip(aa,w["base_actions"]))
    negatives=[sum(v<b for v,b in zip(vv,w["baseline"])) for vv,w in zip(values,worlds)]
    root_delta=[vv[w["root"]]-b for vv,w,b in zip(values,worlds,base_roots)]
    points=sorted({F(0),F(1)}|{k[0] for k in events})
    best=None
    best_real=None
    policy_cells=noninferior=positive=0
    record_path=out/(direction+"_POLICY_CELLS.jsonl")
    event_path=out/(direction+"_EVENTS.jsonl")
    with event_path.open("x") as f:
        for (alpha,phase),entries in sorted(events.items()):
            f.write(json.dumps(dict(alpha=str(alpha),phase=phase,changes=entries),separators=(",",":"))+"\n")
    with record_path.open("x") as f:
        def observe(lo,hi):
            nonlocal best,best_real,policy_cells,noninferior,positive
            policy_cells+=1
            bad=sum(negatives)
            mean=sum(root_delta,F(0))/128
            alpha=representative(lo,hi)
            row=dict(cell=policy_cells-1,lower=str(lo),upper=str(hi),singleton=lo==hi,
                     negative_states=bad,mean_gain_exact=str(mean),
                     mean_IID_exact=str(sum(root_delta[:64],F(0))/64),
                     mean_OOD_exact=str(sum(root_delta[64:],F(0))/64),
                     representative_f64_hex=None if alpha is None else alpha.hex())
            if bad==0:
                noninferior+=1
                if mean>=MIN_MEAN_GAIN:positive+=1
                if best_real is None or mean>best_real["mean"]:
                    best_real=dict(mean=mean,cell=row.copy())
                if alpha is not None and mean>=MIN_MEAN_GAIN:
                    key=(mean,-F(alpha))
                    if best is None or key>best["key"]:
                        best=dict(key=key,alpha=alpha,mean=mean,cell=row.copy(),actions=[list(x) for x in actions])
            if bad:
                wi=next(i for i,n in enumerate(negatives) if n)
                si=next(i for i,(v,b) in enumerate(zip(values[wi],worlds[wi]["baseline"])) if v<b)
                row["negative_witness"]=dict(world=wi,state=si,delta=str(values[wi][si]-worlds[wi]["baseline"][si]))
            f.write(json.dumps(row,separators=(",",":"))+"\n")
        for j,lo in enumerate(points):
            for phase in [0,1]:
                if phase==1 and j+1==len(points):break
                changed=apply_group(worlds,events.get((lo,phase),[]),actions,values)
                for wi in changed:
                    w=worlds[wi]
                    negatives[wi]=sum(v<b for v,b in zip(values[wi],w["baseline"]))
                    root_delta[wi]=values[wi][w["root"]]-base_roots[wi]
                if phase==0:observe(lo,lo)
                else:observe(lo,points[j+1])
            if j%64==0:check_budget()
        f.flush();os.fsync(f.fileno())
    summary=dict(direction=direction,breakpoints=len(points),event_groups=len(events),
                 state_action_transitions=sum(map(len,events.values())),policy_cells=policy_cells,
                 actual_KEEP_vs_alpha_zero_proxy_action_differences=changed_at_zero,
                 noninferior_policy_cells=noninferior,positive_noninferior_policy_cells=positive,
                 positive_mean_gate=str(MIN_MEAN_GAIN),
                 best_real_noninferior=None if best_real is None else dict(mean_gain_exact=str(best_real["mean"]),cell=best_real["cell"]),
                 selected_proxy=None if best is None else dict(mean_gain_exact=str(best["mean"]),alpha=best["alpha"],alpha_hex=best["alpha"].hex(),cell=best["cell"]),
                 selection="maximum exact pooled root gain among all-state-NI proxy cells containing a binary64 representative; tie lower representative; mean >= 2^-20",
                 completeness="exact real-affine scores on captured H and fixed archived terminal score words; not all coordinate-rounded F64 paths")
    dump(out/(direction+"_SCAN_RESULT.json"),summary)
    return summary,best

def validate_candidate(direction, best, base, endpoint, worlds, out):
    if best is None:
        return dict(direction=direction,choice="KEEP",candidate_head_state_evaluations=0)
    alpha=F(best["alpha"])
    q0,q1=rows(base),rows(endpoint)
    q=[[float(F(a)+alpha*(F(b)-F(a))) for a,b in zip(ar,br)] for ar,br in zip(q0,q1)]
    norm=sum(((F(y)-F(x))**2 for ar,br in zip(q0,q) for x,y in zip(ar,br)),F(0))
    assert norm<=F(1,4), "frozen shared L2 <= .5 gate"
    model=copy.deepcopy(base)
    patch=[]
    for j in range(3):
        for k in range(49):
            old,new=q0[j][k],q[j][k]
            if struct.pack("<d",old)!=struct.pack("<d",new):
                patch.append(dict(head=j,column=k,old_f64_le=struct.pack("<d",old).hex(),new_f64_le=struct.pack("<d",new).hex()))
        model["network"]["w2"][j]=q[j][:48]
        model["network"]["b2"][j]=q[j][48]
    actual=[]
    value_rows=[]
    negative=proxy_mismatches=0
    for wi,w in enumerate(worlds):
        scores=[]
        for i,h in enumerate(w["hidden"]):
            row=list(w["scores"]["KEEP"][i])
            row[1:4]=q_forward(h,q)
            scores.append(row)
            WORK["candidate_head_state_evaluations"]+=1
        actions=[choose(s,m) for s,m in zip(scores,w["masks"])]
        vals=reverse_dp(w,actions)
        assert vals==recursive_dp(w,actions)
        delta=[v-b for v,b in zip(vals,w["baseline"])]
        neg=sum(v<0 for v in delta);negative+=neg
        mismatch=sum(a!=b for a,b in zip(actions,best["actions"][wi]));proxy_mismatches+=mismatch
        value_rows.append(dict(world=wi,negative_states=neg,root_delta=str(delta[w["root"]]),
                               proxy_action_mismatches=mismatch,changed_actions=sum(a!=b for a,b in zip(actions,w["base_actions"]))))
        actual.append(dict(actions=actions,scores=scores))
    mean=sum((F(r["root_delta"]) for r in value_rows),F(0))/128
    result=dict(direction=direction,alpha_exact=str(alpha),alpha_f64_hex=float(alpha).hex(),
                changed_parameters=len(patch),squared_L2_exact=str(norm),L2=math.sqrt(float(norm)),
                proxy_action_mismatches=proxy_mismatches,negative_states=negative,mean_root_gain_exact=str(mean),
                raw_actual_all_state_noninferior=negative==0,
                raw_gain_gate_pass=mean>=MIN_MEAN_GAIN,adopted=False,
                native_owner_validation_pending=True,normalized_law_validation_pending=True,
                no_fresh_holdout_or_production_claim=True,worlds=value_rows)
    candidate_dir=out/(direction+"_CANDIDATE");candidate_dir.mkdir()
    model_raw=(json.dumps(model,separators=(",",":"),allow_nan=False)+"\n").encode()
    (candidate_dir/"MODEL.private.json").write_bytes(model_raw)
    dump(candidate_dir/"PATCH.private.json",dict(schema="hepta.q147.exact-linear-round.patch.v1",source_model_sha256=MODEL_SHA,changes=patch))
    # Restore every modified word in a detached copy and compare ALL 4324 network words.
    restored=copy.deepcopy(model)
    for row in patch:
        val=struct.unpack("<d",bytes.fromhex(row["old_f64_le"]))[0]
        if row["column"]==48:restored["network"]["b2"][row["head"]]=val
        else:restored["network"]["w2"][row["head"]][row["column"]]=val
    def flatten(n):
        return [x for row in n["w1"] for x in row]+n["b1"]+[x for row in n["w2"] for x in row]+n["b2"]
    old_words,restored_words=flatten(base["network"]),flatten(restored["network"])
    assert len(old_words)==4324 and struct.pack("<4324d",*old_words)==struct.pack("<4324d",*restored_words)
    result["detached_inverse_all_4324_words_exact"]=True
    result["candidate_sha256"]=sha(model_raw)
    result["actual_policy_scores_sha256"]=sha(json.dumps(actual,separators=(",",":")).encode())
    with gzip.open(candidate_dir/"ACTUAL_SCORES_ACTIONS.private.json.gz","wb") as f:
        f.write(json.dumps(actual,separators=(",",":")).encode())
    dump(candidate_dir/"VALIDATION.json",result)
    return result

def controls():
    # Triple intersection: the singleton chooses the smallest action, independent of either side.
    lines={0:(F(0),F(0)),1:(F(-1),F(2)),2:(F(1),F(-2))}
    first,events=state_events(lines)
    assert first==2 and (F(1,2),0,0) in events and (F(1,2),1,1) in events
    assert affine_winner(lines,F(1,2))==0
    assert representative(F(1,3),F(1,3)) is None
    assert F(1,3)<F(representative(F(1,3),F(2,3)))<F(2,3)
    # Stored fee remains inside the represented edge-mass sum.
    w={"terminal":[[F(0)]*6,[F(0)]*4+[F(1),F(-1)]],"edges":[[[(F(3,4),1,F(1,5))],[],[]],[[],[],[]]],"order":[1,0]}
    v=reverse_dp(w,[1,4]);assert v==[F(3,5),F(1)] and recursive_dp(w,[1,4])==v
    return dict(triple_crossing_tie_pass=True,nonrepresentable_singleton_not_selected=True,fee_inside_mass_sum=True)

def main():
    global START
    archive,out=Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()
    out.mkdir(exist_ok=False)
    START=time.process_time();wall=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(610,615))
    dump(out/"CONTROLS.json",controls())
    model,original,endpoints,worlds=load(archive,out)
    results=[]
    for direction in DIRECTIONS:
        t=time.process_time()
        initial,events=direction_events(worlds,rows(model),rows(endpoints[direction]))
        TIMES[direction+"_affine_enumeration_cpu_seconds"]=time.process_time()-t
        scan_result,best=scan(direction,worlds,initial,events,out)
        actual=validate_candidate(direction,best,model,endpoints[direction],worlds,out)
        results.append(dict(scan=scan_result,actual=actual))
        check_budget()
    result=dict(schema="hepta.q147.real-affine-line-complete-policy.v1",status="COMPLETE",
                source_archive_sha256=ARCHIVE_SHA,worlds=len(worlds),states=sum(len(w["hidden"]) for w in worlds),
                directions=DIRECTIONS,new_worlds=0,new_full_body_forwards=0,new_gradient_steps=0,
                counts=dict(WORK),times=dict(TIMES),cpu_seconds=time.process_time()-START,
                wall_seconds=time.monotonic()-wall,results=results,
                final512_accessed=False,production_changed=False)
    dump(out/"RESULT.json",result)
    print(json.dumps({k:v for k,v in result.items() if k!="results"},indent=2))
    for row in results:
        print(json.dumps(dict(scan=row["scan"],actual={k:v for k,v in row["actual"].items() if k!="worlds"}),indent=2))

if __name__=="__main__":
    try:
        main()
    except BaseException as exc:
        if len(sys.argv)>2 and Path(sys.argv[2]).is_dir():
            p=Path(sys.argv[2])/"FAILURE.json"
            if not p.exists():
                dump(p,dict(type=type(exc).__name__,message=str(exc),counts=dict(WORK),times=dict(TIMES),
                            cpu_seconds=None if START is None else time.process_time()-START,
                            adopted=False,no_automatic_scientific_retry=True))
        raise
