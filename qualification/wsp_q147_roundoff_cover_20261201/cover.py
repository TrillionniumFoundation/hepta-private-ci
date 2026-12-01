"""Roundoff-complete Q147 line-family exclusion by optimistic action-set DP.

All coefficients and DP bounds use exact rational arithmetic. The forward error
bound is analytic, not fitted to observed discrepancies. This is a conditional
proof for captured hidden words and the pinned stored/normalized graph laws.
"""
from pathlib import Path
from fractions import Fraction as F
from functools import lru_cache
from collections import defaultdict
import ast, gzip, hashlib, importlib.util, io, json, math, os, resource, struct, sys, time, zipfile

LINE_SHA="779f4cc9cd770838dd06e50fdac441d37bb90419e1cab9ea128b9253b063d444"
ARCHIVE_SHA="5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca"
MODEL_SHA="56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437"
NINPUT_SHA="b746452188ded068b2864631d4051212a7e3ee2f41523f10b9dc766990116649"
NOUTPUT_SHA="c8803903c35885f18702f156556f3af7898dcf95e49b6137d2addf709287a735"
MIN_GAIN=F(1,2**20)
DIRECTIONS=["EDIT","GD128_FULL"]
START=None
WORK=defaultdict(int)
TIMES=defaultdict(float)
L=None

def sha(b):
    return hashlib.sha256(b).hexdigest()

def dump(path,value):
    with path.open("x") as f:
        json.dump(value,f,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())

def budget():
    if time.process_time()-START>600:
        raise TimeoutError("frozen 600 CPU-second proof budget exhausted")

def same_word(a,b):
    return struct.pack("<d",a)==struct.pack("<d",b)

class Reader:
    def __init__(self,b):
        self.b=memoryview(b);self.p=0
    def take(self,n):
        assert n>=0 and self.p+n<=len(self.b)
        v=self.b[self.p:self.p+n];self.p+=n;return v
    def u32(self):
        return struct.unpack("<I",self.take(4))[0]
    def f64(self):
        x=struct.unpack("<d",self.take(8))[0];assert math.isfinite(x);return x
    def band(self):
        lo,hi=self.f64(),self.f64();assert lo<=hi;return F(lo),F(hi)
    def end(self):
        assert self.p==len(self.b)

def history(s):
    ticks=[h["observation_tick"] for h in s["history"]]
    assert len(ticks)<=3 and ticks==sorted(set(ticks))
    return len(ticks),ticks[-1] if ticks else 0

def load_inputs(archive_path,native_dir,out):
    raw=archive_path.read_bytes();assert sha(raw)==ARCHIVE_SHA and len(raw)==52410014
    ninput=(native_dir/"INPUT.bin").read_bytes();assert sha(ninput)==NINPUT_SHA
    noutput=(native_dir/"OUTPUT.bin").read_bytes();assert sha(noutput)==NOUTPUT_SHA
    ri,ro=Reader(ninput),Reader(noutput)
    assert ri.take(8).tobytes()==b"HNDPv001" and ro.take(8).tobytes()==b"HNDOv001"
    assert ro.u32()==128 and ro.u32()==8
    output_extrema=[ro.f64() for _ in range(4)]
    worlds=[];lineage=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        model_raw=gzip.decompress(z.read("repair/candidates/KEEP.MODEL.json.gz"));assert sha(model_raw)==MODEL_SHA
        base=json.loads(model_raw)
        endpoints={arm:json.loads(gzip.decompress(z.read("repair/candidates/"+arm+".MODEL.json.gz"))) for arm in DIRECTIONS}
        tables=base["core"]["tables"]
        assert ri.u32()==len(tables)
        for t in tables:
            assert len(t["matrix"])==33
            for row in t["matrix"]:
                assert len(row)==33
                for x in row:
                    assert same_word(ri.f64(),x);WORK["normalized_input_physical_words"]+=1
        for row in base["confusion"]:
            for x in row:
                assert same_word(ri.f64(),x);WORK["normalized_input_physical_words"]+=1
        assert ri.u32()==128 and ri.u32()==8
        for arm,m in endpoints.items():
            assert {k:v for k,v in m.items() if k!="network"}=={k:v for k,v in base.items() if k!="network"}
            for k in ["w1","b1"]:assert m["network"][k]==base["network"][k]
            assert m["network"]["w2"][3]==base["network"]["w2"][3] and m["network"]["b2"][3]==base["network"]["b2"][3]
        for wi in range(128):
            prefix=f"repair/confirmation/world_{wi:03d}/"
            gr=gzip.decompress(z.read(prefix+"graph.private.json.gz"));ar=z.read(prefix+"arrays.private.npz")
            g=json.loads(gr);n=len(g["states"])
            with zipfile.ZipFile(io.BytesIO(ar)) as arrays:
                hidden=L.matrix_npy(arrays.read("hidden.npy"));scores=L.matrix_npy(arrays.read("KEEP_scores.npy"))
            assert n==len(hidden)==len(scores)
            assert all(len(h)==49 and h[-1]==1.0 and all(abs(v)<=1 for v in h) for h in hidden)
            acts=[L.choose(s,m) for s,m in zip(scores,g["masks"])]
            assert ri.u32()==ro.u32()==n and ri.u32()==ro.u32()==g["initial"]
            assert same_word(ri.f64(),g["public"]["failure_probability"])
            posterior=[];nbands=[]
            for si,s in enumerate(g["states"]):
                m,ell=history(s);mask=sum(1<<a for a,v in enumerate(g["masks"][si]) if v)
                assert [ri.u32() for _ in range(4)]==[s["tick"],mask,m,ell]
                for a,x in enumerate(scores[si]):
                    assert same_word(ri.f64(),x if g["masks"][si][a] else 0.0)
                    WORK["normalized_input_baseline_score_words"]+=1
                assert same_word(ri.f64(),g["posterior"][si])
                posterior.append(ro.band());edges=[]
                for edge in g["edges"][si]:
                    assert ri.u32()==ro.u32()==len(edge);en=[]
                    for p,nxt,fee in edge:
                        ns=g["states"][nxt];nm,nell=history(ns)
                        assert ns["tick"]==s["tick"]+1
                        if len(edge)==1:
                            kind=0;assert p==1.0 and ns["history"]==s["history"]
                        elif nm==m+1:
                            kind=2+ns["history"][-1]["observation"]
                            assert nell==ns["tick"] and ns["history"][:-1]==s["history"]
                        else:
                            kind=1;assert nm==m and nell==ell and ns["history"]==s["history"]
                            assert p==g["public"]["failure_probability"]
                        assert ri.u32()==kind and same_word(ri.f64(),p) and ri.u32()==nxt and same_word(ri.f64(),fee)
                        assert same_word(fee,ns["charges"]-s["charges"])
                        pl,pu=ro.band();assert 0<=pl<=pu<=1
                        en.append((pl,pu,nxt,F(fee)));WORK["normalized_input_edge_bindings"]+=1
                    edges.append(en)
                nbands.append(edges)
            lower=[];baseline_bands=[]
            for _ in range(n):
                band=ro.band();baseline_bands.append(band);lower.append(band[0])
            # Only the authenticated baseline arm is used here; other seven arms are framed and skipped.
            for si in range(n):
                for a,x in enumerate(scores[si]):
                    assert same_word(ri.f64(),x if g["masks"][si][a] else 0.0)
                assert ro.take(1)[0]==acts[si]
                band=[ro.band() for _ in range(5)]
                assert band[0]==baseline_bands[si] and band[4]==(F(0),F(0))
            ri.take(7*n*6*8);ro.take(7*n*(1+5*16))
            w=dict(index=wi,graph=g,hidden=hidden,scores=scores,masks=g["masks"],root=g["initial"],
                   ticks=[s["tick"] for s in g["states"]],base_actions=acts,
                   terminal=[[F(v) for v in row] for row in g["terminal"]],
                   edges=[[[tuple([F(p),nxt,F(fee)]) for p,nxt,fee in edge] for edge in rr] for rr in g["edges"]],
                   norm_edges=nbands,norm_posterior=posterior,norm_baseline_lower=lower)
            parents=[set() for _ in range(n)]
            for si,rr in enumerate(w["edges"]):
                for edge in rr:
                    for p,nxt,fee in edge:
                        assert p>=0 and w["ticks"][nxt]==w["ticks"][si]+1
                        parents[nxt].add(si)
            w["parents"]=parents;w["order"]=sorted(range(n),key=lambda j:(w["ticks"][j],j),reverse=True)
            w["baseline"]=L.reverse_dp(w,acts);assert w["baseline"]==L.recursive_dp(w,acts)
            WORK["new_raw_baseline_DP_worlds"]+=1
            lineage.append(dict(world=wi,states=n,graph_sha256=sha(gr),arrays_sha256=sha(ar),
                                state_order_sha256=g["state_order_sha256"]))
            worlds.append(w);budget()
    ri.end();ro.end()
    dump(out/"INPUT_BINDING.json",dict(archive_sha256=ARCHIVE_SHA,model_sha256=MODEL_SHA,native_input_sha256=NINPUT_SHA,
         native_output_sha256=NOUTPUT_SHA,normalized_source_commit="e6c9a23eff3969767b981142bb579640a8bf1dc1",
         worlds=lineage,counts=dict(WORK),new_full_body_forwards=0,new_F64_head_forwards=0,new_worlds=0))
    return base,endpoints,worlds

def upward_power_two(x):
    assert x>0
    k=x.numerator.bit_length()-x.denominator.bit_length()
    p=F(2**k) if k>=0 else F(1,2**(-k))
    if p<x:
        k+=1;p*=2
    assert p>=x and p/2<x
    return p,k

def error_bounds(q0,q1):
    u=F(1,2**53);eta=F(1,2**1074);gamma=100*u/(1-100*u)
    output=[];certificate=[]
    for j in range(3):
        m=[max(abs(F(a)),abs(F(b))) for a,b in zip(q0[j],q1[j])]
        assert len(m)==49 and all(x<=10**6 for x in m)
        qerror=[u*x+eta for x in m]
        exact=sum(qerror,F(0))+gamma*sum((x+e for x,e in zip(m,qerror)),F(0))+100*eta/(1-100*u)
        bound,exponent=upward_power_two(exact)
        output.append(bound)
        certificate.append(dict(head=j+1,sum_endpoint_maxabs_exact=str(sum(m,F(0))),gamma100_exact=str(gamma),
                                error_upper_exact=str(exact),dyadic_error=str(bound),dyadic_exponent=exponent,
                                parameter_rounding_plus_100_operations=True,hidden_absolute_bound=1))
    return output,certificate

def possible_region(lines,errors,action):
    lo,hi=F(0),F(1)
    for other in lines:
        c=lines[action][0]-lines[other][0]+errors[action]+errors[other]
        d=lines[action][1]-lines[other][1]
        if d==0:
            if c<0:return None
        elif d>0:
            lo=max(lo,-c/d)
        else:
            hi=min(hi,-c/d)
    lo=max(F(0),lo);hi=min(F(1),hi)
    return None if lo>hi else (lo,hi)

def build_events(worlds,q0,q1,bounds):
    ints,eq=L.common_dyadics([x for row in q0+q1 for x in row])
    arows=[ints[j*49:(j+1)*49] for j in range(3)]
    brows=[ints[(j+3)*49:(j+4)*49] for j in range(3)]
    slopes=[[b-a for a,b in zip(ar,br)] for ar,br in zip(arows,brows)]
    events=defaultdict(list);initial=[];interval_count=0
    for w in worlds:
        masks=[]
        for si,h in enumerate(w["hidden"]):
            hs,eh=L.common_dyadics(h);den=1<<(eq+eh)
            c=L.choose([w["scores"][si][a] if a in [0,4,5] else -math.inf for a in range(6)],w["masks"][si])
            assert c in [0,4,5]
            lines={c:(F(w["scores"][si][c]),F(0))};errs={c:F(0)}
            for a in [1,2,3]:
                if w["masks"][si][a]:
                    lines[a]=(F(sum(x*y for x,y in zip(hs,arows[a-1])),den),
                              F(sum(x*y for x,y in zip(hs,slopes[a-1])),den))
                    errs[a]=bounds[a-1]
            allowed=0
            for a in lines:
                region=possible_region(lines,errs,a)
                if region is None:continue
                interval_count+=1;lo,hi=region
                if lo==0:allowed|=1<<a
                else:events[(lo,0)].append((w["index"],si,a,1))
                if hi<1:events[(hi,1)].append((w["index"],si,a,-1))
            assert allowed
            masks.append(allowed)
        initial.append(masks);budget()
    assert len(events)<=500000
    WORK["possible_action_closed_intervals"]+=interval_count
    return initial,events

def terminal_upper(w,si,a,law):
    if law=="raw":return w["terminal"][si][a]
    if a==0:return F(0)
    lo,hi=w["norm_posterior"][si]
    return 1-2*lo if a==4 else 2*hi-1

def upper_at(w,si,allowed,values,law):
    candidates=[]
    for a in range(6):
        if not allowed[si]&(1<<a):continue
        if a in [0,4,5]:
            val=terminal_upper(w,si,a,law)
        elif law=="raw":
            val=sum((p*(values[nxt]-fee) for p,nxt,fee in w["edges"][si][a-1]),F(0))
        else:
            val=F(0)
            for pl,pu,nxt,fee in w["norm_edges"][si][a-1]:
                term=values[nxt]-fee
                val+=(pu if term>=0 else pl)*term
        candidates.append(val)
    assert candidates
    return max(candidates)

def upper_reverse(w,allowed,law):
    values=[F(0)]*len(allowed)
    for si in w["order"]:
        values[si]=upper_at(w,si,allowed,values,law)
    return values

def upper_recursive(w,allowed,law):
    @lru_cache(None)
    def value(si):
        options=[]
        for a in range(6):
            if not (allowed[si]>>a)&1:continue
            if a==0:q=F(0)
            elif a>=4:
                if law=="raw":q=w["terminal"][si][a]
                elif a==4:q=1-2*w["norm_posterior"][si][0]
                else:q=2*w["norm_posterior"][si][1]-1
            elif law=="raw":
                q=F(0)
                for probability,child,fee in w["edges"][si][a-1]:
                    q+=probability*(value(child)-fee)
            else:
                q=F(0)
                for pl,pu,child,fee in w["norm_edges"][si][a-1]:
                    residual=value(child)-fee
                    q+=(pu*residual if residual>=0 else pl*residual)
            options.append(q)
        assert options
        return max(options)
    return [value(i) for i in range(len(allowed))]

def apply_events(worlds,entries,allowed,values):
    by_world=defaultdict(list)
    for wi,si,a,operation in entries:
        by_world[wi].append((si,a,operation))
    for wi,changes in by_world.items():
        w=worlds[wi];affected=set();stack=[]
        for si,a,operation in changes:
            if operation>0:
                assert not allowed[wi][si]&(1<<a);allowed[wi][si]|=1<<a
            else:
                assert allowed[wi][si]&(1<<a);allowed[wi][si]&=~(1<<a)
            if si not in affected:
                affected.add(si);stack.append(si)
        assert all(allowed[wi][si] for si in affected)
        while stack:
            si=stack.pop()
            for parent in w["parents"][si]:
                if parent not in affected:
                    affected.add(parent);stack.append(parent)
        order=sorted(affected,key=lambda j:(w["ticks"][j],j),reverse=True)
        for law in ["raw","normalized"]:
            for si in order:
                values[law][wi][si]=upper_at(w,si,allowed[wi],values[law][wi],law)
            t=time.process_time()
            independent=upper_recursive(w,allowed[wi],law)
            assert independent==values[law][wi],("UPPER_DP_MISMATCH",law,wi)
            TIMES["independent_recursive_dp_cpu_seconds"]+=time.process_time()-t
            WORK["independent_event_world_law_DPs"]+=1
            WORK["independent_event_state_law_values"]+=len(independent)
    return sorted(by_world)

def scan(direction,worlds,initial,events,out):
    allowed=[list(x) for x in initial]
    values={law:[upper_reverse(w,a,law) for w,a in zip(worlds,allowed)] for law in ["raw","normalized"]}
    baseline={"raw":[w["baseline"] for w in worlds],"normalized":[w["norm_baseline_lower"] for w in worlds]}
    negatives={law:[] for law in values};root_upper={law:[] for law in values}
    for law in values:
        for wi,w in enumerate(worlds):
            assert values[law][wi]==upper_recursive(w,allowed[wi],law)
            negatives[law].append(sum(v<b for v,b in zip(values[law][wi],baseline[law][wi])))
            root_upper[law].append(values[law][wi][w["root"]]-baseline[law][wi][w["root"]])
    points=sorted({F(0),F(1)}|{alpha for alpha,_ in events})
    summary={law:defaultdict(int) for law in values}
    unresolved=[];cells=0
    with gzip.open(out/(direction+"_POSSIBLE_ACTION_EVENTS.jsonl.gz"),"xt") as f:
        for (alpha,phase),changes in sorted(events.items()):
            f.write(json.dumps(dict(alpha=str(alpha),phase=phase,changes=changes),separators=(",",":"))+"\n")
    with gzip.open(out/(direction+"_CELL_CERTIFICATES.jsonl.gz"),"xt") as f:
        def observe(lo,hi):
            nonlocal cells
            row=dict(cell=cells,lower=str(lo),upper=str(hi),singleton=lo==hi,laws={});cells+=1
            for law in values:
                count=sum(negatives[law]);gain=sum(root_upper[law],F(0))/128
                if count:
                    status="UNAVOIDABLE_STATE_REGRESSION"
                    wi=next(i for i,n in enumerate(negatives[law]) if n)
                    si=next(i for i,(v,b) in enumerate(zip(values[law][wi],baseline[law][wi])) if v<b)
                    witness=dict(world=wi,state=si,optimistic_delta_upper=str(values[law][wi][si]-baseline[law][wi][si]))
                elif gain<MIN_GAIN:
                    status="ROOT_GAIN_GATE_UNREACHABLE"
                    witness=None
                    if gain<=0:summary[law]["nonpositive_root_upper_cells"]+=1
                else:
                    status="UNRESOLVED"
                    witness=None
                    unresolved.append(dict(cell=cells-1,law=law,lower=str(lo),upper=str(hi),root_upper=str(gain)))
                summary[law][status]+=1
                row["laws"][law]=dict(status=status,optimistic_mean_root_upper_exact=str(gain),
                                     unavoidable_negative_states=count,witness=witness)
            f.write(json.dumps(row,separators=(",",":"))+"\n")
        for j,lo in enumerate(points):
            for phase in [0,1]:
                if phase==1 and j+1==len(points):break
                changed=apply_events(worlds,events.get((lo,phase),[]),allowed,values)
                for wi in changed:
                    w=worlds[wi]
                    for law in values:
                        negatives[law][wi]=sum(v<b for v,b in zip(values[law][wi],baseline[law][wi]))
                        root_upper[law][wi]=values[law][wi][w["root"]]-baseline[law][wi][w["root"]]
                observe(lo,lo if phase==0 else points[j+1])
            if j%64==0:budget()
    result=dict(direction=direction,breakpoints=len(points),event_groups=len(events),
                possible_action_membership_changes=sum(map(len,events.values())),cells=cells,
                laws={law:dict(row) for law,row in summary.items()},
                all_cells_resolved_all_laws=not unresolved,unresolved=unresolved,
                fixed_mean_gain_gate=str(MIN_GAIN),
                nonnegative_binary64_alpha_words_in_0_to_1=int("3ff0000000000000",16)+1,
                zero_head_or_body_forwards_in_this_proof=True,
                scope="RN(exact per-coordinate affine interpolation), captured H49, archived unchanged terminal words, stated raw and certified normalized finite laws; not new worlds or arbitrary weight directions")
    dump(out/(direction+"_RESULT.json"),result)
    return result

def controls():
    lines={0:(F(0),F(0)),1:(F(-1),F(2)),2:(F(1),F(-2))}
    errors={a:F(0) for a in lines}
    assert possible_region(lines,errors,0)==(F(1,2),F(1,2))
    assert possible_region(lines,errors,1)==(F(1,2),F(1))
    assert possible_region(lines,errors,2)==(F(0),F(1,2))
    expanded={0:F(0),1:F(1,8),2:F(1,8)}
    for a in lines:
        r0=possible_region(lines,errors,a);r1=possible_region(lines,expanded,a)
        assert r1[0]<=r0[0]<=r0[1]<=r1[1]
    # An optimistic future must multiply a negative residual by the LOWER probability.
    w=dict(terminal=[[F(0)]*6,[F(0)]*4+[F(-1),F(1)]],
           norm_posterior=[(F(0),F(1)),(F(1),F(1))],
           edges=[[[tuple([F(1,2),1,F(0)])],[],[]],[[],[],[]]],
           norm_edges=[[[tuple([F(1,4),F(3,4),1,F(0)])],[],[]],[[],[],[]]],
           order=[1,0])
    allowed=[1<<1,1<<4]
    assert upper_reverse(w,allowed,"normalized")==[F(-1,4),F(-1)]
    assert upper_recursive(w,allowed,"normalized")==[F(-1,4),F(-1)]
    for x in [F(1,3),F(1,2**200),F(17,2**45)]:
        b,k=upward_power_two(x);assert b>=x and b/2<x
    return dict(singleton_possible_action_preserved=True,error_expansion_superset=True,
                signed_probability_product_upper_uses_lower_mass_when_negative=True,analytic_dyadic_outward_rounding=True)

def main():
    global START,L
    line_path,archive,native_dir,out=map(lambda x:Path(x).resolve(),sys.argv[1:5])
    assert sha(line_path.read_bytes())==LINE_SHA
    spec=importlib.util.spec_from_file_location("frozen_line_helpers",line_path);L=importlib.util.module_from_spec(spec);spec.loader.exec_module(L)
    out.mkdir(exist_ok=False);START=time.process_time();wall=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(610,615))
    dump(out/"CONTROLS.json",controls())
    base,endpoints,worlds=load_inputs(archive,native_dir,out)
    results=[]
    for direction in DIRECTIONS:
        q0,q1=L.rows(base),L.rows(endpoints[direction])
        errors,certificate=error_bounds(q0,q1)
        dump(out/(direction+"_ROUNDING_CERTIFICATE.json"),certificate)
        t=time.process_time();initial,events=build_events(worlds,q0,q1,errors)
        TIMES[direction+"_geometry_cpu_seconds"]=time.process_time()-t
        result=scan(direction,worlds,initial,events,out)
        results.append(result);budget()
    result=dict(schema="hepta.q147.full-f64-line-roundoff-cover.v1",status="COMPLETE",worlds=128,
                states=sum(len(w["hidden"]) for w in worlds),directions=results,
                new_worlds=0,new_F64_head_forwards=0,new_full_body_forwards=0,new_training_steps=0,
                exact_affine_geometry_is_counted_in_cpu=True,
                adopted=False,final512_accessed=False,production_changed=False,
                counts=dict(WORK),times=dict(TIMES),cpu_seconds=time.process_time()-START,wall_seconds=time.monotonic()-wall)
    dump(out/"RESULT.json",result)
    print(json.dumps({k:v for k,v in result.items() if k!="directions"},indent=2))
    for row in results:print(json.dumps({k:v for k,v in row.items() if k!="unresolved"},indent=2))

if __name__=="__main__":
    try:main()
    except BaseException as exc:
        if len(sys.argv)>4 and Path(sys.argv[4]).is_dir():
            p=Path(sys.argv[4])/"FAILURE.json"
            if not p.exists():dump(p,dict(type=type(exc).__name__,message=str(exc),counts=dict(WORK),times=dict(TIMES),
                                        adopted=False,automatic_retry=False,cpu_seconds=None if START is None else time.process_time()-START))
        raise
