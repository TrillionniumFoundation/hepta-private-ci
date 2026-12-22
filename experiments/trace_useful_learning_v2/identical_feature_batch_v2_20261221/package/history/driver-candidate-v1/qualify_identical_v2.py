"""Bounded identical-feature append qualification; no model or target."""
from fractions import Fraction as Q
import hashlib
import json
import math
import struct
import time

CELLS = (4, 5, 6, 7)
HELD = tuple(80*i for i in range(8))
SURVIVOR = 640


def run(kernel, extension, helpers, expectations, context):
    class Trial(helpers.Trial):
        def __init__(self):
            super().__init__(kernel, context)
            self.reference_arithmetic_attempts["divide"] = 0

        def ref_div(self, x, y):
            self.reference_arithmetic_attempts["divide"] += 1
            return x/y

        def new_batch(self, label, base, rows, zero=False):
            value = self.stage(label, lambda m:
                extension.append_identical_feature_batch_v2(base, rows, m))
            expected = 79 if zero else 4087
            self.check(label+".attempts", self.meters[-1]["arithmetic_attempts"] == expected)
            return value

        def state_output(self, label, state, members=False):
            groups = helpers.state_groups(state)
            raw = b"HEPTA-SCHUR-IDENTICAL-Q2\0" + b"".join(
                helpers.qbytes(x) for _,values in groups for x in helpers.flatten(values))
            self.io.write(label+"/STATE.exactbin", raw)
            record = {"numeric":helpers.state_fingerprint(state),
                "profile":state.problem.profile,"target":state.problem.target,
                "anchor_binding":state.problem.anchor_binding,
                "anchor":[helpers.exact_display(Q(x)) for x in state.problem.anchor],
                "regularization":helpers.exact_display(Q(state.problem.regularization)),
                "frame":{"d":state.frame.d,"dy":state.frame.dy},
                "rows":len(state.rows),"binary_format":"12 groups in V1 state_groups order"}
            self.io.write_json(label+"/STATE_IDENTITY.json",record)
            if members:
                self.io.write_json(label+"/MEMBERS.json",[
                    {"key":row.key,"row_sha256":hashlib.sha256(row.binary64_row).hexdigest(),
                     "weight":helpers.exact_display(Q(row.weight))}
                    for row in state.rows])

        def controls_faces(self, label, expected, actual):
            a = self.stage(label+".reference.faces", lambda m: expected.faces(m))
            b = self.stage(label+".v2.faces", lambda m: actual.faces(m))
            for tag,result in (("reference",a),("v2",b)):
                self.io.write_json(label+"/"+tag+"_FIT.json",fit_json(result,helpers))
                for rec in result.records:
                    if rec.rounded.coefficients_le is not None:
                        self.io.write(label+"/"+tag+"_mask%d.f64le"%rec.exact.mask,
                                      rec.rounded.coefficients_le)
            self.check(label+".complete",a.complete and b.complete and
                       a.status=="ok" and b.status=="ok")
            self.check(label+".all_fit_fields_exact",a==b)

        def aggregation(self,label,base,result,rows):
            weight=target_sum=target_square=Q(0)
            scale=kernel._power(base.frame.dy)
            for row in rows:
                y=self.ref_mul(Q.from_float(struct.unpack("<d",row.binary64_row[184:])[0]),scale)
                weight=self.ref_add(weight,row.weight)
                target_sum=self.ref_add(target_sum,self.ref_mul(row.weight,y))
                target_square=self.ref_add(target_square,self.ref_mul(row.weight,self.ref_mul(y,y)))
            if weight:
                scatter=self.ref_sub(target_square,
                    self.ref_div(self.ref_mul(target_sum,target_sum),weight))
                self.check(label+".scatter_nonnegative",scatter>=0)
            else:
                self.check(label+".zero_targets",target_sum==target_square==0)
                scatter=Q(0)
            self.check(label+".full_target_square_retained",
                self.ref_sub(result.data.c,base.data.c)==target_square)
            self.io.write_json(label+"/AGGREGATE.json",{
                "W":helpers.exact_display(weight),"m":helpers.exact_display(target_sum),
                "q":helpers.exact_display(target_square),
                "scatter":helpers.exact_display(scatter),
                "group_size":len(rows),"frame":base.frame.__dict__,
                "mean_observation_constructed":False,"all_original_members_retained":True})

        def run_cell(self,cell,ci,collocation,embedded,anchor_binding):
            k=self.k;prefix="cell%d"%cell
            rows=self.saved_rows(cell,ci,collocation)
            moment=json.loads(self.io.read("reference/cell_%d/INTEGER_MOMENTS.json"%cell))
            shared=json.loads(self.io.read("reference/cell_%d/SHARED_FACTOR.json"%cell))
            frame=k.Frame(tuple(moment["column_exponents"]),moment["target_exponent"])
            u=cell-4
            indices=[24+u,48+u]+list(range(52+4*u,56+4*u))+[36+2*u,37+2*u]+list(range(166+15*u,181+15*u))
            anchor=tuple(Q.from_float(embedded[j]) for j in indices)
            problem=k.Problem("hepta.hcsn.reflected-network.p15.226parameter.upper-effective-gain.research.v1",
                              "fixed-round0-forced-drive-sse",anchor_binding,anchor,Q(0))
            keep=tuple(row for i,row in enumerate(rows) if i not in HELD)
            held=tuple(rows[i] for i in HELD)
            keep_shard=self.stage(prefix+".keep_shard",lambda m:k.MomentShard.from_rows(problem,frame,keep,m))
            held_shard=self.stage(prefix+".held_shard",lambda m:k.MomentShard.from_rows(problem,frame,held,m))
            base=self.stage(prefix+".base_factor",lambda m:k.OnlineSchur.from_shards(problem,frame,(keep_shard,),m))
            full=self.stage(prefix+".full_factor",lambda m:k.OnlineSchur.from_shards(problem,frame,(keep_shard,held_shard),m))
            self.original_reference(cell,full,moment,shared)
            base_before=helpers.state_fingerprint(base)
            full_before=helpers.state_fingerprint(full)
            single=base
            for i,row in enumerate(held):
                single=self.stage(prefix+".append%d"%i,lambda m,s=single,r=row:s.append(r,m))
            self.compare_state(prefix+".single",single,full)
            batch=self.stage(prefix+".batch",lambda m:base.append_batch(held,m))
            self.compare_state(prefix+".batch",batch,full)
            self.state_output(prefix+"/original/reference",full)
            new=self.new_batch(prefix+".identical",base,held)
            self.state_output(prefix+"/original/v2",new,members=True)
            self.compare_state(prefix+".identical",new,full)
            self.aggregation(prefix+"/original",base,new,held)
            self.verify_faces(cell,full,prefix+".reference")
            self.verify_faces(cell,new,prefix+".identical")
            if cell==4:
                weights=(Q(2,3),Q(5,4),Q(1,2),Q(3,2),Q(1),Q(1),Q(0),Q(1))
                weighted=tuple(k.Observation(row.key,row.binary64_row,w) for row,w in zip(held,weights))
                wshard=self.stage(prefix+".weighted_shard",lambda m:k.MomentShard.from_rows(problem,frame,weighted,m))
                wfull=self.stage(prefix+".weighted_factor",lambda m:k.OnlineSchur.from_shards(problem,frame,(keep_shard,wshard),m))
                ws=base
                for i,row in enumerate(weighted):
                    ws=self.stage(prefix+".weighted_append%d"%i,lambda m,s=ws,r=row:s.append(r,m))
                self.compare_state(prefix+".weighted_single",ws,wfull)
                wb=self.stage(prefix+".weighted_batch",lambda m:base.append_batch(weighted,m))
                self.compare_state(prefix+".weighted_batch",wb,wfull)
                self.state_output(prefix+"/weighted/reference",wfull)
                wn=self.new_batch(prefix+".weighted_identical",base,weighted)
                self.state_output(prefix+"/weighted/v2",wn,members=True)
                self.compare_state(prefix+".weighted_identical",wn,wfull)
                self.aggregation(prefix+"/weighted",base,wn,weighted)
                self.controls_faces(prefix+"/weighted",wfull,wn)
                removed=wn
                for i,row in enumerate(weighted):
                    removed=self.stage(prefix+".weighted_remove%d"%i,
                        lambda m,s=removed,r=row:s.remove(r.key,r,m))
                self.compare_state(prefix+".weighted_removed",removed,base)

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
                self.compare_state(prefix+".prior_batch",pbatch,pf)
                self.state_output(prefix+"/prior/reference",pf)
                pn=self.new_batch(prefix+".prior_identical",pb,held)
                self.state_output(prefix+"/prior/v2",pn,members=True)
                self.compare_state(prefix+".prior_identical",pn,pf)
                self.aggregation(prefix+"/prior",pb,pn,held)
                for tag,state in (("base",pb),("full",pf),("single",ps),("batch",pbatch),("v2",pn)):
                    self.prior_check(prefix+".prior_once."+tag,state)
                self.controls_faces(prefix+"/prior",pf,pn)

                zero=tuple(k.Observation(row.key,row.binary64_row,Q(0)) for row in held)
                zb=self.stage(prefix+".zero_batch",lambda m:base.append_batch(zero,m))
                self.state_output(prefix+"/zero/reference",zb)
                zn=self.new_batch(prefix+".zero_identical",base,zero,zero=True)
                self.state_output(prefix+"/zero/v2",zn,members=True)
                self.compare_state(prefix+".zero_all",zn,zb)
                self.compare_state(prefix+".zero_numeric",zn,base,members=False)
                self.check(prefix+".zero_members_retained",len(zn.rows)==len(base.rows)+8
                           and all(row in zn.rows for row in zero))
                self.aggregation(prefix+"/zero",base,zn,zero)

                self.check(prefix+".negative_feature_fixture_distinct",
                           rows[1].binary64_row[:184]!=held[0].binary64_row[:184])
                different=k.Observation("negative-fixture/saved-row-1",
                                        rows[1].binary64_row,rows[1].weight)
                self.io.write_json(prefix+"/NEGATIVE_FIXTURE.json",{
                    "source_row_index":1,"source_key":rows[1].key,
                    "row_sha256":hashlib.sha256(rows[1].binary64_row).hexdigest(),
                    "test_key":different.key,"not_committed_as_training_member":True})
                cases=(("list",list(held)),("too_many",(held[0],)*33),
                       ("empty",()),("wrong_type",(object(),)),
                       ("duplicate",(held[0],held[0])),
                       ("overlap",(rows[SURVIVOR],)),
                       ("features",(held[0],different)))
                for tag,case in cases:
                    self.stage(prefix+".reject_"+tag,
                        lambda m,r=case:extension.append_identical_feature_batch_v2(base,r,m),
                        expected_error=k.ContractError)
                    self.check(prefix+".reject_"+tag+".base_unchanged",
                               helpers.state_fingerprint(base)==base_before and base.rows==tuple(sorted(keep,key=lambda r:r.key)))
                self.stage(prefix+".reject_budget",
                    lambda m:extension.append_identical_feature_batch_v2(base,held,m),
                    operation_limit=1,expected_error=k.ArithmeticLimit)
                self.check(prefix+".budget_prefix",self.meters[-1]["arithmetic_attempts"]==2
                           and self.meters[-1]["unexecuted_over_budget_attempt"]==1)
            self.check(prefix+".original_base_unchanged",helpers.state_fingerprint(base)==base_before)
            self.check(prefix+".original_full_unchanged",helpers.state_fingerprint(full)==full_before)
            self.check(prefix+".base_contract_unchanged",base.problem==problem and base.frame==frame and base.rows==tuple(sorted(keep,key=lambda r:r.key)))
            self.check(prefix+".original_members_unchanged",full.rows==tuple(sorted(rows,key=lambda r:r.key)))
            self.cells.append(cell)

    trial=Trial()
    start_cpu,start_wall=time.process_time(),time.perf_counter()
    try:
        collocation=context.read("inputs/COLLOCATION_ROWS.f64le")
        trial.check("collocation_length",len(collocation)==2560*4*9*8)
        anchor_bytes=context.read("inputs/EMBEDDED226.f64le")
        trial.check("embedded_length",len(anchor_bytes)==226*8)
        embedded=struct.unpack("<226d",anchor_bytes)
        trial.check("embedded_finite",all(math.isfinite(x) for x in embedded))
        trial.check("embedded_zero_extension",anchor_bytes[166*8:]==bytes(60*8))
        anchor_binding="saved-EMBEDDED226-sha256:"+hashlib.sha256(anchor_bytes).hexdigest()
        for ci,cell in enumerate(CELLS):
            try:
                trial.run_cell(cell,ci,collocation,embedded,anchor_binding)
            except Exception as exc:
                entry={"cell":cell,"type":type(exc).__name__,"message":str(exc)}
                trial.errors.append(entry);context.event("cell_failed",entry)
        if trial.errors or trial.cells!=list(CELLS):
            raise AssertionError("not all fixed cells completed")
        totals=event_totals(trial.meters)
        trial.gate_entered=True
        for group in ("v1_counts","v2_counts"):
            for name,count in expectations[group].items():
                trial.check("count."+name,totals.get(name,0)==count,
                            {"actual":totals.get(name,0),"expected":count})
        trial.check("count.stages",len(trial.meters)==expectations["stages"])
        trial.check("count.state_comparisons",trial.state_comparisons==expectations["state_comparisons"])
        trial.check("count.ok_stages",sum(s["status"]=="ok" for s in trial.meters)==expectations["ok_stages"])
        trial.check("count.expected_rejections",sum(s["status"]=="expected_rejection" for s in trial.meters)==expectations["expected_rejections"])
        v2_stages=[s for s in trial.meters if s["counts"].get("identical_feature_batches_started",0)]
        trial.check("count.v2_attempts",sum(s["arithmetic_attempts"] for s in v2_stages)==expectations["v2_attempts_total_including_one_unexecuted"])
        trial.check("count.unexecuted",sum(s["unexecuted_over_budget_attempt"] for s in trial.meters)==expectations["unexecuted_over_budget_attempts"])
        trial.gate_completed=True
    finally:
        totals=event_totals(trial.meters)
        v2_stages=[s for s in trial.meters if s["counts"].get("identical_feature_batches_started",0)]
        context.write_json("COUNTS.json",{
            "kernel_counts":totals,
            "kernel_arithmetic_attempts":sum(s["arithmetic_attempts"] for s in trial.meters),
            "v2_arithmetic_attempts":sum(s["arithmetic_attempts"] for s in v2_stages),
            "unexecuted_over_budget_attempts":sum(s["unexecuted_over_budget_attempt"] for s in trial.meters),
            "count_gate_entered":trial.gate_entered,"count_gate_completed":trial.gate_completed,
            "completed_cells":trial.cells,"state_comparisons":trial.state_comparisons,
            "exact_scalar_comparisons":trial.scalar_comparisons,"checks":trial.checks,
            "reference_arithmetic_attempts":trial.reference_arithmetic_attempts,
            "source_errors":trial.errors,"new_model_calls":0,"new_targets":0,
            "new_native_forwards":0,"qualification_uses_saved_targets_only":True,
            "cpu_seconds_before_control_writes":time.process_time()-start_cpu,
            "wall_seconds_before_control_writes":time.perf_counter()-start_wall},control=True)
        context.write_json("STAGES.json",trial.meters,control=True)
    return {"status":"passed","cells":trial.cells,"checks":trial.checks,
            "kernel_count_gate":trial.gate_completed,
            "scope":"fixed saved identical-feature numeric qualification only",
            "original_16_face_parameters_unchanged":True,
            "new_model_calls":0,"new_targets":0,"new_native_forwards":0}


def event_totals(stages):
    out={}
    for stage in stages:
        for name,value in stage["counts"].items():
            out[name]=out.get(name,0)+value
    return out


def fit_json(result,helpers):
    def encode(value):
        if isinstance(value,Q):
            return helpers.exact_display(value)
        if value is None or type(value) in (bool,int,str):
            return value
        if type(value) is bytes:
            return {"bytes_hex":value.hex(),"sha256":hashlib.sha256(value).hexdigest()}
        if type(value) in (tuple,list):
            return [encode(x) for x in value]
        if hasattr(value,"__dataclass_fields__"):
            return {name:encode(getattr(value,name)) for name in value.__dataclass_fields__}
        raise TypeError("unsupported exact fit record")
    return encode(result)
