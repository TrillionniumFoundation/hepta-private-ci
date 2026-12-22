"""Bounded qualification over frozen saved rows. No model or new target calls."""
import ast
from fractions import Fraction as Q
import hashlib
import io
import json
import math
import struct
import time
import zipfile

CELLS = (4, 5, 6, 7)
N = 2560
DIM = 23
GAIN = (6, 7)
FREE = tuple(j for j in range(DIM) if j not in GAIN)
MASKS = {4: 3, 5: 3, 6: 2, 7: 3}
HELD = tuple(80 * j for j in range(8))
SURVIVOR = 80 * 8
NPZ_NAMES = {"X.npy", "input_words_u64.npy", "clipped_boundaries.npy", "clip_flags.npy",
             "Z.npy", "pair_order.npy", "y.npy", "alias_group_id.npy",
             "alias_key_sorted_row_order.npy"}
EXPECTED = {
 "data_row_moments": 12944, "scaled_observations": 12944,
 "full_reductions": 20, "ldl_factorizations": 30, "linear_rhs": 624,
 "states_from_shards": 15, "shards_from_rows": 11,
 "positive_rank_updates": 47, "rank_downdates": 39,
 "zero_weight_numeric_noops": 2, "weighted_woodbury_batches": 6,
 "positive_batch_rows": 47, "append_commits": 48, "remove_commits": 40,
 "batch_commits": 6, "raw_moment_merge_commits": 5,
 "moment_coordinate_rebases": 24, "state_coordinate_rebase_commits": 8,
 "exact_faces": 32, "binary64_faces": 32, "four_face_selections": 8,
}

def frac(record):
    return None if record is None else Q(int(record["numerator"]), int(record["denominator"]))

def flatten(value):
    if isinstance(value, (tuple, list)):
        for x in value:
            yield from flatten(x)
    else:
        yield value

def qbytes(x):
    x = Q(x)
    n = abs(x.numerator).to_bytes(max(1, (abs(x.numerator).bit_length() + 7) // 8), "big")
    d = x.denominator.to_bytes(max(1, (x.denominator.bit_length() + 7) // 8), "big")
    return bytes((int(x.numerator < 0),)) + struct.pack("<II", len(n), len(d)) + n + d

def digest_values(values):
    h = hashlib.sha256(); count = 0
    for x in flatten(values):
        h.update(qbytes(x)); count += 1
    return {"sha256": h.hexdigest(), "exact_scalar_count": count}

def exact_display(x):
    return {"numerator_hex": format(x.numerator, "x"),
            "denominator_hex": format(x.denominator, "x")}

def state_groups(state):
    r = state.reduced
    return (("data.K", state.data.k), ("data.q", state.data.q), ("data.c", (state.data.c,)),
            ("total.K", state.total.k), ("total.q", state.total.q), ("total.c", (state.total.c,)),
            ("P", r.p), ("v", r.v), ("R", r.r), ("S", r.s), ("t", r.t), ("C", (r.c,)))

def state_fingerprint(state):
    return {name: digest_values(values) for name, values in state_groups(state)}


def npy_bytes(data, shape):
    if data[:6] != b"\x93NUMPY" or data[6:8] not in (b"\x01\x00", b"\x02\x00"):
        raise ValueError("unsupported frozen NPY")
    width = 2 if data[6] == 1 else 4
    length = int.from_bytes(data[8:8+width], "little")
    if length > 4096:
        raise ValueError("NPY header bound")
    start = 8 + width + length
    header = ast.literal_eval(data[8+width:start].decode("ascii").strip())
    if header != {"descr": "<f8", "fortran_order": False, "shape": shape}:
        raise ValueError("NPY shape or dtype")
    body = data[start:]
    count = math.prod(shape)
    if len(body) != count * 8:
        raise ValueError("NPY byte count")
    if not all(math.isfinite(x) for x in struct.unpack("<%dd" % count, body)):
        raise ValueError("nonfinite saved row")
    return body


class Trial:
    def __init__(self, kernel, context):
        self.k = kernel; self.io = context
        self.meters = []; self.cells = []; self.errors = []
        self.checks = 0; self.scalar_comparisons = 0; self.state_comparisons = 0
        self.gate_entered = False; self.gate_completed = False
        self.reference_arithmetic_attempts = {"add":0,"subtract":0,"multiply":0}

    def ref_add(self,x,y):
        self.reference_arithmetic_attempts["add"]+=1
        return x+y

    def ref_sub(self,x,y):
        self.reference_arithmetic_attempts["subtract"]+=1
        return x-y

    def ref_mul(self,x,y):
        self.reference_arithmetic_attempts["multiply"]+=1
        return x*y

    def check(self, name, condition, detail=None):
        self.checks += 1
        self.io.event("check", {"name": name, "passed": bool(condition), "detail": detail})
        if not condition:
            raise AssertionError(name)

    def stage(self, label, fn, *, operation_limit=8000000, expected_error=None):
        meter = self.k.Meter(max_operations=operation_limit)
        start_cpu, start_wall = time.process_time(), time.perf_counter()
        status, error = "running", None
        self.io.event("stage_begin", {"label": label})
        try:
            result = fn(meter)
            if expected_error is not None:
                raise AssertionError("expected rejection did not occur: " + label)
            status = "ok"
            return result
        except BaseException as exc:
            error = type(exc).__name__ + ": " + str(exc)
            if expected_error is not None and isinstance(exc, expected_error):
                status = "expected_rejection"
                return None
            status = "failed"
            raise
        finally:
            record = {"label": label, "status": status, "error": error,
                      "cpu_seconds": time.process_time()-start_cpu,
                      "wall_seconds": time.perf_counter()-start_wall,
                      "arithmetic_attempts": meter.operations, "counts": dict(meter.counts),
                      "max_numerator_bits": meter.largest_numerator_bits,
                      "max_denominator_bits": meter.largest_denominator_bits,
                      "unexecuted_over_budget_attempt": int(
                          error == "ArithmeticLimit: arithmetic operation limit")}
            self.meters.append(record)
            self.io.event("stage_end", record)

    def compare_values(self, name, actual, expected):
        a, b = tuple(flatten(actual)), tuple(flatten(expected))
        self.check(name+".shape", len(a) == len(b))
        bad = []
        for i, (x, y) in enumerate(zip(a, b)):
            self.scalar_comparisons += 1
            if x != y and len(bad) < 4:
                bad.append({"index": i, "actual": exact_display(Q(x)), "expected": exact_display(Q(y))})
        self.check(name+".all_exact", not bad,
                   {"scalar_count": len(a), "actual": digest_values(a),
                    "expected": digest_values(b), "first_mismatches": bad})

    def compare_state(self, name, actual, expected, *, members=True):
        self.state_comparisons += 1
        self.check(name+".problem_frame", actual.problem == expected.problem and actual.frame == expected.frame)
        for (an, av), (bn, bv) in zip(state_groups(actual), state_groups(expected)):
            self.check(name+".field_name", an == bn)
            self.compare_values(name+"."+an, av, bv)
        if members:
            self.check(name+".members", actual.rows == expected.rows,
                       {"actual_members": len(actual.rows), "expected_members": len(expected.rows)})


    def saved_rows(self, cell, ci, collocation):
        with zipfile.ZipFile(io.BytesIO(self.io.read("inputs/cell_%d/FEATURES.npz" % cell))) as z:
            entries = z.infolist()
            self.check("npz.roster.%d" % cell, len(entries) == 9 and
                       {x.filename for x in entries} == NPZ_NAMES and
                       all(x.file_size <= 4*1024*1024 for x in entries) and
                       sum(x.file_size for x in entries) <= 4*1024*1024)
            xb = npy_bytes(z.read("X.npy"), (N,8))
            zb = npy_bytes(z.read("Z.npy"), (N,15))
            yb = npy_bytes(z.read("y.npy"), (N,))
        rows = []
        for i in range(N):
            offset = (i*4+ci)*72
            self.check("collocation.%d.%d"%(cell,i),
                       xb[i*64:(i+1)*64] == collocation[offset:offset+64]
                       and yb[i*8:(i+1)*8] == collocation[offset+64:offset+72])
            word = xb[i*64:(i+1)*64] + zb[i*120:(i+1)*120] + yb[i*8:(i+1)*8]
            key = "fixed-round0/cell%d/sample%02d/tick%02d"%(cell,i//80,i%80)
            rows.append(self.k.Observation(key, word, Q(1)))
        for i in HELD:
            self.check("span.%d.%d"%(cell,i),
                       rows[i].binary64_row[:184] == rows[SURVIVOR].binary64_row[:184],
                       {"removed_sample_position":i//80,"tick":0,"retained_sample_position":8})
        return tuple(rows)

    def original_reference(self, cell, state, moments, shared):
        self.compare_values("original.%d.K"%cell, state.data.k,
                            tuple(tuple(Q(int(x)) for x in row) for row in moments["K"]))
        self.compare_values("original.%d.q"%cell, state.data.q, tuple(Q(int(x)) for x in moments["q"]))
        self.compare_values("original.%d.c"%cell, (state.data.c,), (Q(int(moments["c"])),))
        for name in ("v","R","S","t"):
            value = shared[name]
            expected = tuple(tuple(frac(x) for x in row) for row in value) if name in ("R","S") else tuple(frac(x) for x in value)
            self.compare_values("original.%d.%s"%(cell,name), getattr(state.reduced,name.lower()), expected)
        self.compare_values("original.%d.C"%cell, (state.reduced.c,),
                            (self.ref_sub(Q(int(moments["c"])),frac(shared["qF_dot_v"])),))
        # Independent full A*P identity, using saved original integer moments.
        a = tuple(tuple(Q(int(moments["K"][i][j])) for j in FREE) for i in FREE)
        product=[]
        for i in range(21):
            line=[]
            for j in range(21):
                value=Q(0)
                for k in range(21):
                    value=self.ref_add(value,self.ref_mul(a[i][k],state.reduced.p[k][j]))
                line.append(value)
            product.append(tuple(line))
        product=tuple(product)
        self.compare_values("original.%d.A_times_P"%cell, product,
                            tuple(tuple(Q(int(i==j)) for j in range(21)) for i in range(21)))

    def verify_faces(self, cell, state, label):
        result = self.stage(label+".faces", lambda m: state.faces(m))
        self.check(label+".four_complete", result.complete and result.status=="ok" and len(result.records)==4)
        self.check(label+".selection", result.selected_mask==MASKS[cell])
        summaries = []
        original_moments=json.loads(self.io.read("reference/cell_%d/INTEGER_MOMENTS.json"%cell))
        def two(n): return Q(1<<n) if n>=0 else Q(1,1<<(-n))
        for rec in result.records:
            mask=rec.exact.mask
            old=json.loads(self.io.read("reference/cell_%d/mask_%d/RATIONAL_SOLUTION.json"%(cell,mask)))
            oldfloat=json.loads(self.io.read("reference/cell_%d/mask_%d/FLOAT_CANDIDATE.json"%(cell,mask)))
            raw=self.io.read("reference/cell_%d/mask_%d/COEFFICIENTS.f64le"%(cell,mask))
            original_theta=tuple(frac(x) for x in old["coefficients"])
            self.compare_values(label+".theta.%d"%mask,rec.exact.theta,original_theta)
            expected_w=tuple(self.ref_mul(original_theta[j],two(state.frame.dy-state.frame.d[j])) for j in range(DIM))
            expected_rho=tuple(self.ref_mul(frac(old["rho"][j]),
                two(state.frame.dy-original_moments["target_exponent"]+
                    state.frame.d[j]-original_moments["column_exponents"][j])) for j in range(DIM))
            self.compare_values(label+".w.%d"%mask,rec.exact.w,expected_w)
            self.compare_values(label+".rho.%d"%mask,rec.exact.rho,expected_rho)
            if rec.exact.dual_feasible:
                self.compare_values(label+".dual.%d"%mask,(rec.exact.dual_lower,),
                                    (frac(old["valid_lower_bound"]),))
            self.compare_values(label+".loss.%d"%mask,
                                (rec.exact.data_sse,rec.exact.prior_penalty,rec.exact.objective),
                                (frac(old["SSE"]),Q(0),frac(old["SSE"])))
            self.check(label+".kkt.%d"%mask,
                       (rec.exact.primal_feasible,rec.exact.dual_feasible,rec.exact.kkt)==
                       (old["primal_feasible"],old["dual_feasible"],old["kkt_exact"]))
            self.check(label+".float_bytes.%d"%mask,rec.rounded.finite and rec.rounded.coefficients_le==raw)
            self.check(label+".float_feasible.%d"%mask,rec.rounded.feasible==oldfloat["gain_feasible_exact"])
            self.compare_values(label+".float_loss.%d"%mask,(rec.rounded.data_sse,rec.rounded.objective),
                                (frac(oldfloat["SSE_exact_direct"]),frac(oldfloat["SSE_exact_direct"])))
            self.io.write("cell_%d/%s_mask_%d.f64le"%(cell,label.replace(".","_"),mask),rec.rounded.coefficients_le)
            summaries.append({"mask":mask,"theta_identity":digest_values(rec.exact.theta),
                              "rho_identity":digest_values(rec.exact.rho),"kkt":rec.exact.kkt,
                              "finite":rec.rounded.finite,"feasible":rec.rounded.feasible,
                              "old_coefficient_bytes_equal":True})
        self.io.write_json("cell_%d/%s_FACES.json"%(cell,label.replace(".","_")),
                           {"selected_mask":result.selected_mask,"records":summaries})


    def prior_check(self, name, state):
        frame=state.frame; p=state.problem; lam=p.regularization
        def two(n): return Q(1<<n) if n>=0 else Q(1,1<<(-n))
        delta_k=tuple(tuple(self.ref_sub(state.total.k[i][j],state.data.k[i][j]) for j in range(DIM)) for i in range(DIM))
        expected_k=tuple(tuple(self.ref_mul(lam,two(2*frame.d[i])) if i==j else Q(0)
                               for j in range(DIM)) for i in range(DIM))
        delta_q=tuple(self.ref_sub(state.total.q[j],state.data.q[j]) for j in range(DIM))
        expected_q=tuple(self.ref_mul(self.ref_mul(lam,p.anchor[j]),two(frame.d[j]+frame.dy)) for j in range(DIM))
        norm=Q(0)
        for x in p.anchor: norm=self.ref_add(norm,self.ref_mul(x,x))
        expected_c=self.ref_mul(self.ref_mul(lam,two(2*frame.dy)),norm)
        self.compare_values(name+".prior_K",delta_k,expected_k)
        self.compare_values(name+".prior_q",delta_q,expected_q)
        self.compare_values(name+".prior_c",(self.ref_sub(state.total.c,state.data.c),),(expected_c,))

    def run_cell(self, cell, ci, collocation, embedded, anchor_binding):
        k=self.k
        prefix="cell%d"%cell
        rows=self.saved_rows(cell,ci,collocation)
        moment=json.loads(self.io.read("reference/cell_%d/INTEGER_MOMENTS.json"%cell))
        shared=json.loads(self.io.read("reference/cell_%d/SHARED_FACTOR.json"%cell))
        frame=k.Frame(tuple(moment["column_exponents"]),moment["target_exponent"])
        u=cell-4
        indices=[24+u,48+u]+list(range(52+4*u,56+4*u))+[36+2*u,37+2*u]+list(range(166+15*u,181+15*u))
        anchor=tuple(Q.from_float(embedded[j]) for j in indices)
        problem=k.Problem("hepta.hcsn.reflected-network.p15.226parameter.upper-effective-gain.research.v1",
                          "fixed-round0-forced-drive-sse",anchor_binding,anchor,Q(0))
        keep=tuple(r for i,r in enumerate(rows) if i not in HELD)
        held=tuple(rows[i] for i in HELD)
        keep_shard=self.stage(prefix+".keep_shard",lambda m:k.MomentShard.from_rows(problem,frame,keep,m))
        held_shard=self.stage(prefix+".held_shard",lambda m:k.MomentShard.from_rows(problem,frame,held,m))
        base=self.stage(prefix+".base_factor",lambda m:k.OnlineSchur.from_shards(problem,frame,(keep_shard,),m))
        full=self.stage(prefix+".full_factor",lambda m:k.OnlineSchur.from_shards(problem,frame,(keep_shard,held_shard),m))
        self.original_reference(cell,full,moment,shared)
        reduced=full.reduced
        raw=b"HEPTA-SCHUR-Q1\0"+b"".join(qbytes(x) for values in
                 (reduced.p,reduced.v,reduced.r,reduced.s,reduced.t,(reduced.c,)) for x in flatten(values))
        self.io.write("cell_%d/BASELINE_REDUCED.exactbin"%cell,raw)
        self.io.write_json("cell_%d/BASELINE_STATE_IDENTITY.json"%cell,state_fingerprint(full))
        removed=full
        for i,row in enumerate(held):
            removed=self.stage(prefix+".remove%d"%i,lambda m,s=removed,r=row:s.remove(r.key,r,m))
        self.compare_state(prefix+".remove_all",removed,base)
        single=base
        for i,row in enumerate(held):
            single=self.stage(prefix+".append%d"%i,lambda m,s=single,r=row:s.append(r,m))
        self.compare_state(prefix+".single_all",single,full)
        batch=self.stage(prefix+".batch",lambda m:base.append_batch(held,m))
        self.compare_state(prefix+".batch_all",batch,full)
        merged=self.stage(prefix+".merge",lambda m:base.merge(held_shard,m))
        self.compare_state(prefix+".merge_all",merged,full)


        new_frame=k.Frame(tuple(d+(1 if j%2==0 else -1) for j,d in enumerate(frame.d)),frame.dy+1)
        keep_new=self.stage(prefix+".rebase_keep",lambda m:keep_shard.rebase(new_frame,m))
        held_new=self.stage(prefix+".rebase_held",lambda m:held_shard.rebase(new_frame,m))
        rebuilt_new=self.stage(prefix+".rebase_factor",
              lambda m:k.OnlineSchur.from_shards(problem,new_frame,(keep_new,held_new),m))
        rebased=self.stage(prefix+".rebase_state",lambda m:full.rebase(new_frame,m))
        self.compare_state(prefix+".rebase_all",rebased,rebuilt_new)
        back=self.stage(prefix+".rebase_back",lambda m:rebased.rebase(frame,m))
        self.compare_state(prefix+".rebase_roundtrip",back,full)
        self.verify_faces(cell,full,prefix+".full")
        self.verify_faces(cell,rebased,prefix+".rebased")
        self.stage(prefix+".reject_duplicate",lambda m:full.append(rows[0],m),expected_error=k.ContractError)
        changed=k.Observation(rows[0].key,rows[0].binary64_row,Q(2))
        self.stage(prefix+".reject_wrong_weight",lambda m:full.remove(rows[0].key,changed,m),expected_error=k.ContractError)
        self.stage(prefix+".reject_wrong_frame",lambda m:full.merge(held_new,m),expected_error=k.ContractError)
        self.stage(prefix+".reject_shard_overlap",
             lambda m:k.OnlineSchur.from_shards(problem,frame,(held_shard,held_shard),m),
             expected_error=k.ContractError)
        self.stage(prefix+".reject_singular_shard",
             lambda m:k.OnlineSchur.from_shards(problem,frame,(held_shard,),m),
             expected_error=k.RankFailure)
        if cell==4:
            weights=(Q(2,3),Q(5,4),Q(1,2),Q(3,2),Q(1),Q(1),Q(0),Q(1))
            weighted=tuple(k.Observation(row.key,row.binary64_row,w) for row,w in zip(held,weights))
            wshard=self.stage(prefix+".weighted_shard",lambda m:k.MomentShard.from_rows(problem,frame,weighted,m))
            wfull=self.stage(prefix+".weighted_factor",
                   lambda m:k.OnlineSchur.from_shards(problem,frame,(keep_shard,wshard),m))
            wsingle=base
            for i,row in enumerate(weighted):
                before=wsingle
                wsingle=self.stage(prefix+".weighted_append%d"%i,
                             lambda m,s=wsingle,r=row:s.append(r,m))
                if row.weight==0:
                    self.compare_state(prefix+".zero_numeric",wsingle,before,members=False)
                    self.check(prefix+".zero_member_retained",
                               len(wsingle.rows)==len(before.rows)+1 and row in wsingle.rows)
            self.compare_state(prefix+".weighted_single",wsingle,wfull)
            wbatch=self.stage(prefix+".weighted_batch",lambda m:base.append_batch(weighted,m))
            self.compare_state(prefix+".weighted_batch_all",wbatch,wfull)
            wremoved=wfull
            for i,row in enumerate(weighted):
                wremoved=self.stage(prefix+".weighted_remove%d"%i,
                              lambda m,s=wremoved,r=row:s.remove(r.key,r,m))
            self.compare_state(prefix+".weighted_remove_all",wremoved,base)
            self.stage(prefix+".charge_guard",lambda m:base.append(held[0],m),
                       operation_limit=1,expected_error=k.ArithmeticLimit)
            self.check(prefix+".charge_guard_attempts",
                       self.meters[-1]["arithmetic_attempts"]==2
                       and self.meters[-1]["unexecuted_over_budget_attempt"]==1)
            p1=k.Problem(problem.profile,problem.target,problem.anchor_binding,problem.anchor,Q(1))
            pk=self.stage(prefix+".prior_keep_shard",lambda m:k.MomentShard.from_rows(p1,frame,keep,m))
            ph=self.stage(prefix+".prior_held_shard",lambda m:k.MomentShard.from_rows(p1,frame,held,m))
            pb=self.stage(prefix+".prior_base_factor",lambda m:k.OnlineSchur.from_shards(p1,frame,(pk,),m))
            pf=self.stage(prefix+".prior_full_factor",lambda m:k.OnlineSchur.from_shards(p1,frame,(pk,ph),m))
            ps=pb
            for i,row in enumerate(held):
                ps=self.stage(prefix+".prior_append%d"%i,lambda m,s=ps,r=row:s.append(r,m))
            self.compare_state(prefix+".prior_single",ps,pf)
            pbatch=self.stage(prefix+".prior_batch",lambda m:pb.append_batch(held,m))
            self.compare_state(prefix+".prior_batch_all",pbatch,pf)
            pm=self.stage(prefix+".prior_merge",lambda m:pb.merge(ph,m))
            self.compare_state(prefix+".prior_merge_all",pm,pf)
            for tag,state in (("base",pb),("full",pf),("single",ps),("merge",pm)):
                self.prior_check(prefix+".prior_once."+tag,state)
            self.stage(prefix+".reject_prior_mismatch",lambda m:full.merge(ph,m),expected_error=k.ContractError)
        self.check(prefix+".original_still_unchanged",state_fingerprint(full)==
                   json.loads(self.io.read_output("cell_%d/BASELINE_STATE_IDENTITY.json"%cell)))
        self.check(prefix+".original_members_unchanged",full.rows==tuple(sorted(rows,key=lambda r:r.key)))
        self.cells.append(cell)


def run(kernel, context):
    trial=Trial(kernel,context)
    started_cpu,started_wall=time.process_time(),time.perf_counter()
    try:
        collocation=context.read("inputs/COLLOCATION_ROWS.f64le")
        trial.check("collocation_length",len(collocation)==N*4*9*8)
        anchor_bytes=context.read("inputs/EMBEDDED226.f64le")
        trial.check("embedded226_length",len(anchor_bytes)==226*8)
        embedded=struct.unpack("<226d",anchor_bytes)
        trial.check("embedded226_finite",all(math.isfinite(x) for x in embedded))
        trial.check("embedded226_zero_extension",anchor_bytes[166*8:]==bytes(60*8))
        anchor_binding="saved-EMBEDDED226-sha256:"+hashlib.sha256(anchor_bytes).hexdigest()
        for ci,cell in enumerate(CELLS):
            try:
                trial.run_cell(cell,ci,collocation,embedded,anchor_binding)
            except Exception as exc:
                error={"cell":cell,"type":type(exc).__name__,"message":str(exc)}
                trial.errors.append(error);context.event("cell_failed",error)
        if trial.errors or trial.cells!=list(CELLS):
            raise AssertionError("not all fixed cells completed")
        totals={}
        for stage in trial.meters:
            for name,value in stage["counts"].items():
                totals[name]=totals.get(name,0)+value
        trial.gate_entered=True
        for name,expected in EXPECTED.items():
            trial.check("count."+name,totals.get(name,0)==expected,
                        {"actual":totals.get(name,0),"expected":expected})
        trial.check("count.state_comparisons",trial.state_comparisons==31)
        trial.check("count.stages",len(trial.meters)==171)
        trial.gate_completed=True
    finally:
        totals={}
        for stage in trial.meters:
            for name,value in stage["counts"].items():
                totals[name]=totals.get(name,0)+value
        context.write_json("COUNTS.json",{
            "kernel_counts":totals,"kernel_arithmetic_attempts":sum(x["arithmetic_attempts"] for x in trial.meters),
            "unexecuted_over_budget_attempts":sum(x["unexecuted_over_budget_attempt"] for x in trial.meters),
            "count_gate_entered":trial.gate_entered,"count_gate_completed":trial.gate_completed,
            "completed_cells":trial.cells,"state_comparisons":trial.state_comparisons,
            "exact_scalar_comparisons":trial.scalar_comparisons,"checks":trial.checks,
            "all_iterables_are_launcher_materialized_bounded_tuples":True,
            "no_untrusted_infinite_iterable_guarantee":True,
            "solver_work_is_qualification_not_new_training":True,
            "model_calls":0,"new_targets":0,"native_forwards":0,
            "reference_arithmetic_attempts":trial.reference_arithmetic_attempts,
            "source_errors":trial.errors,
            "cpu_seconds_before_control_writes":time.process_time()-started_cpu,
            "wall_seconds_before_control_writes":time.perf_counter()-started_wall,
        },control=True)
        context.write_json("STAGES.json",trial.meters,control=True)
    return {"status":"passed","cells":trial.cells,"checks":trial.checks,
            "kernel_count_gate":trial.gate_completed,"scope":"fixed saved data numerical qualification only",
            "original_16_face_parameters_unchanged":True,"model_calls":0,"new_targets":0}
