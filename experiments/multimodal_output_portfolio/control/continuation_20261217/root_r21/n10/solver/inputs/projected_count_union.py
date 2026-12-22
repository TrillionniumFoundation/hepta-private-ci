"""One private, bounded projected count-union proposal; never a model/native acceptance.
The caller binds whole private material, actual N8 evidence and this source,
imports a qualified single-thread NumPy, supplies the exact geometry module,
and enforces its original private-provider CPU/wall/publication contract.
No filesystem, subprocess, network, installation, random restart or ref mutation.
"""
from fractions import Fraction as F
import hashlib
import json
import math
import struct

SCHEMA = "N10.projected-private-count-union-proposal.v1"
CURRENT_SHA = "730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"
ORIGIN_SHA = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
TARGET_SHA = "8d8d4e065830de7727abbcb07a5777ba5a3460a3cd8d9a9301d833cc88e333b6"
TARGET_BYTES = 292301
LABEL = "necessary_screened_common_catalogue_winner_v1"
MAX_ITERATIONS = 1024
MAX_CHARTS = 4096
MAX_BACKTRACKS = 12
EXTRA_NUMERIC_MARGIN = 2.0**-24
ARMIJO = 2.0**-12
INITIAL_STEP = 2.0**-4
MAX_STEP = 16.0

# Independently reconstructed from all72 original states, all30 masks and59 aliases.
ARRAY_PINS = {
    "X": ("<f8",8496,"620b599409fd3c3eee4653c88a2fb5562ac94a2ea748017c39489d3c8879a399"),
    "X23": ("<f8",10856,"8eda6eb9a90d672198379d72e7b5d997d2da4aba4dc1e39718597e8987691ab4"),
    "A": ("<f8",113280,"c3b8f2f54f9695b9e3d0e321a401a960e13a83c81ed179a577710242aa1e9dcb"),
    "b": ("<f8",22656,"5ee4c70cb8857622e27ceccd4b26b502af139f8d5416e5e96664571996858050"),
    "valid": ("u1",2832,"fbc655549faa2ccadffb18ac456dd53eb9550a5c6cf88b5b143e188f822d488f"),
    "masks": ("u1",177,"4ca304be6bec607f0b239e2f908643a13cb9a20a663faf1a88fd3b0f65fe1df2"),
    "weights": ("<f8",472,"32d83480b2581568d92bdfc2ee16cdf5796d46a209744231bfca6d1d2cedb9ca"),
    "node_groups": ("<i8",576,"df52e86f556617893d4745e27b957893abda053eb8ee9056966312657040bc09"),
}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pair(x):
    return [str(x.numerator), str(x.denominator)]

def fraction(x):
    need(type(x) is list and len(x) == 2 and all(type(a) is str for a in x),
         "exact whole rational pair")
    value = F(int(x[0]), int(x[1]))
    need(pair(value) == x, "canonical rational pair")
    return value

def load_json(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            need(key not in out, "duplicate input key")
            out[key] = value
        return out
    def bad(_):
        raise ValueError("non-finite JSON constant")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)

def represented_counts(raw):
    need(type(raw) is bytes and len(raw) == 20, "five actual anchor F32 words")
    values = struct.unpack("<5f", raw)
    need(all(math.isfinite(v) and v > 0 for v in values), "positive anchor actor")
    exact = tuple(F.from_float(v) for v in values)
    total = sum(exact, F(0))
    p = tuple(v / total for v in exact)
    quota = tuple(11 * v for v in p)
    floor = [v.numerator // v.denominator for v in quota]
    left = 11 - sum(floor)
    need(0 <= left < 5, "whole anchor Hamilton law")
    for a in sorted(range(5), key=lambda j: (-(quota[j] - floor[j]), j))[:left]:
        floor[a] += 1
    return tuple(v + 1 for v in floor)

def line_rows(cell):
    floor, mask, counts = cell["floor"], cell["award_mask"], cell["counts"]
    need(type(mask) is int and 1 <= mask <= 30 and
         type(floor) is list and type(counts) is list and
         len(floor) == len(counts) == 5, "whole guarded cell")
    award = tuple(a for a in range(5) if mask & (1 << a))
    need(all(type(v) is int and v >= 0 for v in floor) and
         all(type(v) is int and v >= 1 for v in counts) and
         counts == [1 + floor[a] + int(a in award) for a in range(5)] and
         sum(counts) == 16 and sum(floor) == 11 - len(award),
         "exact floor/award/count relation")
    lines = []
    for a in range(5):
        v = [0] * 5
        v[a] = 11
        lines.append((v, 4096 * floor[a] + 1))
        v = [0] * 5
        v[a] = -11
        lines.append((v, -4096 * (floor[a] + 1) + 1))
    for a in award:
        for b in range(5):
            if b not in award:
                v = [0] * 5
                v[a], v[b] = 11, -11
                lines.append((v, 4096 * (floor[a] - floor[b]) + 1))
    return lines

class NumericalLimit(RuntimeError):
    pass

class ProjectedUnion:
    def __init__(self,np,geometry,material,target_raw,check):
        self.np,self.geometry,self.check = np,geometry,check
        self.counts = dict(chart_calls=0,original_F64_final_chart_calls=0,
            exact_original_metric_checks=0,projected_trials=0,accepted_steps=0,
            backtracks=0,derivative_comparisons=0,model_calls=0,
            raw_encoder_forwards=0,actual_F32_actor_calls=0,
            fixed_branch_probe_charts=0,full_mask_journal_entries=0,chart_returns=0,
            real_bound_hypothesis_checks=0)
        self.trace,self.mask_journal = [],[]
        self.maximum_exact_original_policy_norm = F(0)
        self.maximum_exact_evaluated_policy_norm = F(0)
        self.best,self.last_masks = None,None
        check()
        need(type(target_raw) is bytes and len(target_raw)==TARGET_BYTES and
             hashlib.sha256(target_raw).hexdigest()==TARGET_SHA,"whole frozen union target")
        target=load_json(target_raw)
        need(target["schema"]=="N10.private-guarded-count-union-target.v1" and
             target["classification"]=="private-model-derived" and
             target["label"]==LABEL and target["catalogue_id"]=="root_8_child_4" and
             target["root_event"]==[1,4] and target["child_event"]==[0,4] and
             target["margin"]==["1","4096"] and
             target["real_chart_uniform_nonstop_lower"]==["16","175"] and
             target["objective_denominator"]==1152 and len(target["cells"])==72 and
             target["native_F32_guarded_union_uses_all_legal_masks"] is True,
             "complete frozen count union; original guard and real-only bound")
        need(material["schema"] == "PRIVATE.compact-policy-material-not-a-job.v1" and
             material["data_classification"] == "private-model-derived" and
             material["current_checkpoint_sha256"] == CURRENT_SHA and
             material["original_theta0_sha256"] == ORIGIN_SHA and
             material["reviewed_original_core_sha256"] ==
             "6ae7c4acf611cb07c0042fc02e143035b063e71257d60b943192d31c1ad45419",
             "private original checkpoint/core identities")
        need(material["original_layout"] == dict(
             policy_w_byte_offset=57088, policy_b_byte_offset=57528,
             policy_bytes=460, ordering="110 weights row-major then five biases"),
             "original noninterleaved policy layout")
        self.current_raw = bytes.fromhex(material["current_policy_f32_hex"])
        self.origin_raw = bytes.fromhex(material["origin_policy_f32_hex"])
        self.current = geometry.decode_policy(self.current_raw)
        self.origin = geometry.decode_policy(self.origin_raw)
        self.B = fraction(material["remaining_policy_ball_squared"])
        fixed = fraction(material["fixed_generator_distance_squared"])
        total = fraction(material["actual_current_full_distance_squared"])
        policy_current = sum(((a-b)**2 for r,o in zip(self.current,self.origin)
                              for a,b in zip(r,o)), F(0))
        need(fraction(material["original_radius_squared"]) == F(1,64) and
             F(0) < self.B <= F(1,64) and fixed >= 0 and
             fixed + self.B == F(1,64) and fixed + policy_current == total and
             total <= F(1,64), "exact original theta0 radius decomposition")
        gap = F(4) - max(abs(v) for row in self.origin for v in row)
        need(gap > 0 and self.B <= gap*gap,
             "entire original policy ball is within original box4")
        base = geometry.effective_policy(self.origin)
        current = geometry.effective_policy(self.current)
        self.base = np.asarray([[float(v) for v in r] for r in base],
                               dtype=np.float64)
        effective_delta = np.asarray([[float(v-b) for v,b in zip(r,o)]
                                      for r,o in zip(current,base)],dtype=np.float64)
        self.start = effective_delta.copy()
        self.start[:,16] = math.sqrt(6/11)*effective_delta[:,16] + \
                          effective_delta[:,17]/math.sqrt(66)
        self.start[:,17] = effective_delta[:,17]/math.sqrt(6)
        bounded = float(self.B)
        if F.from_float(bounded) > self.B:
            bounded = math.nextafter(bounded,0.0)
        self.R = math.sqrt(bounded)
        if F.from_float(self.R)**2 > self.B:
            self.R = math.nextafter(self.R,0.0)
        need(0 < self.R and F.from_float(self.R)**2 <= self.B,
             "inward represented projection radius")
        nodes=material["nodes"]
        need(len(nodes)==material["node_count"]==72,"whole72 native states")
        features,raw_features,multiplicity,group_options,node_groups = [],[],[],[],[]
        by_feature,by_public,groups = {},{},{}
        for n,(node,cell) in enumerate(zip(nodes,target["cells"])):
            check()
            c,j=divmod(n,9)
            remaining=2 if j==0 else 1
            need(node["context"]==c and node["node"]==j and
                 node["remaining"]==remaining and cell["index"]==n and
                 cell["context"]==c and cell["node"]==j,"whole ordered actual graph")
            hraw=bytes.fromhex(node["state_f32_hex"])
            praw=bytes.fromhex(node["anchor_policy_f32_hex"])
            need(len(hraw)==64,"whole represented16 state")
            h=struct.unpack("<16f",hraw)
            need(all(math.isfinite(v) and abs(v)<=1 for v in h),"original bounded states")
            t=remaining/2
            expected_features=struct.pack("<23f",*(tuple(h)+(t,1-t)+(1.0,)*5))
            need(bytes.fromhex(node["features_23_f32_hex"])==expected_features,
                 "all original23 actual features")
            xf=tuple(F.from_float(v) for v in tuple(h)+(t,1-t)+(1.0,)*5)
            need(self.B*sum((v*v for v in xf),F(0))<=F(49,625),
                 "actual fixed-real-bound shared sphere hypothesis")
            origin_z=[sum((a*b for a,b in zip(row,xf)),F(0)) for row in self.origin]
            need(all(F(-7,1000)<=v<=F(-1,200) for v in origin_z[:4]) and
                 F(1023,1000)<=origin_z[4]<=F(513,500),
                 "actual fixed-real-bound original activation hypotheses")
            self.counts["real_bound_hypothesis_checks"]+=6
            count=represented_counts(praw)
            need(count==tuple(node["anchor_counts"]),"actual anchor Hamilton counts")
            wanted=list(count)
            donor=1 if j==0 else 0
            need(wanted[donor]>=2,"fixed screened winner donor")
            wanted[donor]-=1
            wanted[4]+=1
            need(wanted==cell["counts"] and wanted[4]==7 and
                 sorted(wanted[:4])==[2,2,2,3],"same original full count target")
            legal,kept,removed,options = [],[],[],[]
            for mask in range(1,31):
                floor=[v-1-int(bool(mask&(1<<a))) for a,v in enumerate(wanted)]
                if min(floor)<0:
                    continue
                legal.append(mask)
                witnesses=[a for a in range(4)
                    if F(16,175)>(F(floor[a]+1)-F(1,4096))/11]
                if witnesses:
                    removed.append(dict(mask=mask,contradictory_nonstop_actions=witnesses))
                else:
                    kept.append(mask)
                    options.append((mask,line_rows(dict(floor=floor,award_mask=mask,counts=wanted))))
            need(legal==cell["all_legal_masks"] and kept==cell["retained_real_chart_masks"] and
                 removed==cell["real_chart_removed_masks"] and
                 len(legal)==30 and len(kept)==3,"whole30-to3 exact real union pruning")
            key=(hraw,remaining)
            signature=(praw,tuple(wanted),tuple(legal),tuple(kept))
            need(by_feature.setdefault(key,signature)==signature,
                 "identical actual features have identical entire target unions")
            need(by_public.setdefault(node["public_history_sha256"],praw)==praw,
                 "identical public state has one actual actor")
            if key not in groups:
                groups[key]=len(groups)
                features.append(tuple(h)+(t,1.0))
                raw_features.append(tuple(h)+(t,1-t)+(1.0,)*5)
                multiplicity.append(0)
                group_options.append(options)
            group=groups[key]
            need(node["feature_group"]==cell["feature_group"]==group,
                 "whole exact feature alias numbering")
            multiplicity[group]+=1
            node_groups.append(group)
        self.group_count=len(groups)
        need(self.group_count==material["exact_feature_groups"]==59 and
             multiplicity==target["group_multiplicities"] and sum(multiplicity)==72,
             "whole59 aliases with all72 original multiplicities")
        self.X=np.asarray(features,dtype=np.float64)
        self.X23=np.asarray(raw_features,dtype=np.float64)
        self.Xwhite=self.X.copy()
        self.Xwhite[:,16]=math.sqrt(11/6)*self.X[:,16]
        self.Xwhite[:,17]=math.sqrt(6)-self.X[:,16]/math.sqrt(6)
        self.weights=np.asarray(multiplicity,dtype=np.float64)
        self.node_groups=np.asarray(node_groups,dtype=np.int64)
        self.A=np.zeros((59,3,16,5),dtype=np.float64)
        self.b=np.full((59,3,16),-1.0,dtype=np.float64)
        self.valid=np.zeros((59,3,16),dtype=np.bool_)
        self.masks=np.zeros((59,3),dtype=np.uint8)
        for g,options in enumerate(group_options):
            for k,(mask,lines) in enumerate(options):
                need(len(lines) in (14,16),"all actual union row counts")
                self.masks[g,k]=mask
                for i,(row,lower) in enumerate(lines):
                    self.A[g,k,i]=row
                    self.b[g,k,i]=lower/4096
                    self.valid[g,k,i]=True
        need(self.X.shape==(59,18) and self.X23.shape==(59,23) and
             bool(np.isfinite(self.Xwhite).all()) and
             bool(np.isfinite(self.base).all()) and
             bool(np.isfinite(self.start).all()),"finite complete union arrays")
        self.array_pins={}
        for name,(dtype,size,digest) in ARRAY_PINS.items():
            check()
            raw=np.ascontiguousarray(getattr(self,name),dtype=np.dtype(dtype)).tobytes(order="C")
            need(len(raw)==size and hashlib.sha256(raw).hexdigest()==digest,
                 "independent whole-array reconstruction: "+name)
            self.array_pins[name]=dict(bytes=size,sha256=digest,dtype=dtype)
        self.denominator=1152.0
        self.target=target
        self.start=self.project(self.start)

    def effective(self,q):
        out = self.base.copy()
        out[:,:16] += q[:,:16]
        out[:,16] += math.sqrt(11/6)*q[:,16]-q[:,17]/math.sqrt(6)
        out[:,17] += math.sqrt(6)*q[:,17]
        return out

    def exact_metric(self,q):
        self.check()
        np = self.np
        need(q.shape == (5,18) and bool(np.isfinite(q).all()), "finite90 iterate")
        effective = self.effective(q)
        norm = self.geometry.minimum_original_policy_distance_squared(
            self.origin,effective.tolist())
        self.counts["exact_original_metric_checks"] += 1
        self.maximum_exact_original_policy_norm = max(
            self.maximum_exact_original_policy_norm,norm)
        return norm,effective

    def project(self,q):
        self.check()
        np = self.np
        q = np.asarray(q,dtype=np.float64).reshape(5,18).copy()
        need(bool(np.isfinite(q).all()), "finite projection input")
        length = float(np.linalg.norm(q))
        need(math.isfinite(length), "finite white norm")
        if length > self.R:
            q *= self.R/length
        # Exact represented effective-coordinate metric decides admission.
        # These bounded inward roundoff repairs never enlarge the original ball.
        for attempt in range(3):
            norm,_ = self.exact_metric(q)
            if norm <= self.B:
                self.counts["projected_trials"] += 1
                return q
            q *= 1.0-2.0**-36
        raise ValueError("represented projection failed exact original-metric gate")

    def union_table(self,p):
        np=self.np
        need(p.shape==(59,5) and bool(np.isfinite(p).all()) and
             bool((p>0).all()),"finite positive59-group analytic actor")
        residual=np.einsum("gksa,ga->gks",self.A,p)-self.b
        violation=np.maximum(0.0,EXTRA_NUMERIC_MARGIN-residual)*self.valid
        mask_loss=0.5*np.sum(violation*violation,axis=2)
        mask_min=np.min(np.where(self.valid,residual,np.inf),axis=2)
        need(bool(np.isfinite(mask_loss).all()) and bool(np.isfinite(mask_min).all()),
             "finite whole union table")
        return residual,violation,mask_loss,mask_min

    def chart(self,q,fixed_masks=None,purpose="union"):
        self.check()
        if self.counts["chart_calls"]>=MAX_CHARTS:
            raise NumericalLimit("fixed_chart_cap")
        self.counts["chart_calls"]+=1
        journal_index=len(self.mask_journal)
        self.mask_journal.append(dict(chart=self.counts["chart_calls"],purpose=purpose,
            decision="entered_not_returned",selected_masks_by59_group_hex=None))
        self.counts["full_mask_journal_entries"]=len(self.mask_journal)
        np=self.np
        norm,effective=self.exact_metric(q)
        need(norm<=self.B,"every chart point exact original ball")
        self.maximum_exact_evaluated_policy_norm=max(
            self.maximum_exact_evaluated_policy_norm,norm)
        z=self.X @ effective.T
        tanh=np.tanh(z)
        logits=1.5*tanh
        logits-=logits.max(axis=1,keepdims=True)
        ex=np.exp(logits)
        p=ex/ex.sum(axis=1,keepdims=True)
        residual,violation,mask_loss,mask_min=self.union_table(p)
        index=np.arange(59,dtype=np.int64)
        minimum_indices=np.argmin(mask_loss,axis=1)
        chosen=minimum_indices
        if fixed_masks is not None:
            need(np.asarray(fixed_masks).shape==(59,),"whole fixed smooth-branch mask vector")
            membership=self.masks==np.asarray(fixed_masks)[:,None]
            need(bool((membership.sum(axis=1)==1).all()),"every frozen derivative branch exists")
            chosen=np.argmax(membership,axis=1)
            self.counts["fixed_branch_probe_charts"]+=1
        selected_masks=self.masks[index,chosen].copy()
        selected_violation=violation[index,chosen]
        dp=-np.sum(selected_violation[:,:,None]*self.A[index,chosen],axis=1)
        dp*=self.weights[:,None]/self.denominator
        dz=1.5*(1-tanh*tanh)*p*(dp-(dp*p).sum(axis=1,keepdims=True))
        grad=dz.T @ self.Xwhite
        loss=float(np.dot(self.weights,mask_loss[index,chosen])/self.denominator)
        union_loss=float(np.dot(self.weights,mask_loss[index,minimum_indices])/self.denominator)
        minimum=float(mask_min[index,chosen].min())
        union_margin=float(mask_min.max(axis=1).min())
        need(math.isfinite(loss) and math.isfinite(union_loss) and
             bool(np.isfinite(grad).all()),"finite selected smooth-branch gradient")
        masks_hex=bytes(int(v) for v in selected_masks).hex()
        argmin_hex=bytes(int(v) for v in self.masks[index,minimum_indices]).hex()
        changed=0 if self.last_masks is None else int(np.sum(selected_masks!=self.last_masks))
        entry=dict(chart=self.counts["chart_calls"],purpose=purpose,decision=purpose,
            selected_masks_by59_group_hex=masks_hex,changed_groups_from_previous=changed,
            branch_loss=loss,true_union_loss=union_loss,
            selected_branch_minimum_residual=minimum,best_union_minimum_residual=union_margin,
            exact_original_metric_approx=float(norm),
            fixed_branch_for_derivative=fixed_masks is not None)
        if fixed_masks is not None:
            entry["unfrozen_union_argmin_masks_hex"]=argmin_hex
        self.mask_journal[journal_index].update(entry)
        self.counts["chart_returns"]+=1
        self.last_masks=selected_masks.copy()
        self.counts["full_mask_journal_entries"]=len(self.mask_journal)
        need(len(self.mask_journal)==self.counts["chart_calls"],"every chart has a whole mask record")
        return dict(q=q.copy(),loss=loss,union_loss=union_loss,minimum=minimum,
            union_margin=union_margin,grad=grad,norm=norm,masks=selected_masks,
            journal_index=journal_index)

    def record(self,row,iteration,step):
        key=(row["union_margin"],-row["union_loss"])
        if self.best is None or key>(self.best["union_margin"],-self.best["union_loss"]):
            self.best=row
        if iteration<8 or iteration%64==0:
            self.trace.append([iteration,row["union_loss"],row["union_margin"],step,float(row["norm"])])

    def derivative_check(self):
        np=self.np
        comparisons=[]
        for point in (np.zeros((5,18),dtype=np.float64),0.5*self.start):
            center_norm,_=self.exact_metric(point)
            need(center_norm<=self.B/2,"strict interior derivative center")
            base=self.chart(point,purpose="gradient_center")
            fixed=base["masks"].copy()
            for k in range(4):
                direction=np.zeros((5,18),dtype=np.float64)
                if k<3:
                    direction[k,(0,16,17)[k]]=1.0
                else:
                    direction=np.asarray([((17*i+3)%29-14)/14 for i in range(90)],
                        dtype=np.float64).reshape(5,18)
                    direction/=float(np.linalg.norm(direction))
                eps=self.R*2.0**-18
                plus_q,minus_q=point+eps*direction,point-eps*direction
                plus_norm,_=self.exact_metric(plus_q)
                minus_norm,_=self.exact_metric(minus_q)
                need(plus_norm<=self.B and minus_norm<=self.B,
                     "both unprojected central probes in original ball")
                plus=self.chart(plus_q,fixed,"fixed_branch_plus")
                minus=self.chart(minus_q,fixed,"fixed_branch_minus")
                actual=(plus["loss"]-minus["loss"])/(2*eps)
                expected=float(np.sum(base["grad"]*direction))
                tolerance=5e-7+1e-5*max(abs(actual),abs(expected))
                need(math.isfinite(actual) and abs(actual-expected)<=tolerance,
                     "fixed smooth branch analytic derivative")
                comparisons.append(dict(analytic=expected,central=actual,
                    absolute_error=abs(actual-expected),tolerance=tolerance,
                    fixed_masks_hex=bytes(int(v) for v in fixed).hex(),
                    nonsmooth_union_central_derivative_claimed=False))
                self.counts["derivative_comparisons"]+=1
        return comparisons

    def finalize(self,row):
        self.check()
        np=self.np
        norm,effective=self.exact_metric(row["q"])
        need(norm<=self.B,"final exact minimum original metric")
        exact=self.geometry.minimum_origin_lift(self.origin,effective.tolist())
        policy=[[float(v) for v in r] for r in exact]
        need(all(math.isfinite(v) and abs(v)<=4 for r in policy for v in r),
             "original box after F64 lift")
        represented_norm=sum(((F.from_float(v)-o)**2
            for r,b in zip(policy,self.origin) for v,o in zip(r,b)),F(0))
        need(represented_norm<=self.B,"represented original115-word F64 lift in original ball")
        self.counts["original_F64_final_chart_calls"]+=1
        need(self.counts["original_F64_final_chart_calls"]<=1,"one original115 final chart")
        z=self.X23 @ np.asarray(policy,dtype=np.float64).T
        logits=1.5*np.tanh(z)
        logits-=logits.max(axis=1,keepdims=True)
        p=np.exp(logits)
        p/=p.sum(axis=1,keepdims=True)
        _,_,mask_loss,mask_min=self.union_table(p)
        # Validation maximizes each group's minimum residual across the full
        # sound-pruned real union; smallest integer mask breaks exact ties.
        best=np.argmax(mask_min,axis=1)
        index=np.arange(59,dtype=np.int64)
        chosen=self.masks[index,best]
        min_residual=float(mask_min[index,best].min())
        chart_pass=min_residual>=0
        contiguous=[v for r in policy for v in r[:22]]+[r[22] for r in policy]
        raw=struct.pack("<115f",*contiguous)
        rounded=self.geometry.decode_policy(raw)
        rounded_norm=sum(((a-b)**2 for r,o in zip(rounded,self.origin)
                          for a,b in zip(r,o)),F(0))
        exact_f32_ball=rounded_norm<=self.B
        nonzero=raw!=self.current_raw
        ok=chart_pass and exact_f32_ball and nonzero
        return dict(success=ok,original_F64_minimum_union_residual=min_residual,
            exact_minimum_real_policy_distance_squared=pair(norm),
            represented_original_F64_policy_distance_squared=pair(represented_norm),
            quantized_policy_distance_squared=pair(rounded_norm),
            original_F64_guarded_count_union_pass=chart_pass,
            exact_quantized_policy_ball_pass=exact_f32_ball,
            nonzero_parameter_proposal=nonzero,policy=policy if ok else None,
            final_real_mask_by59_group_hex=bytes(int(v) for v in chosen).hex(),
            final_real_mask_by72_node=[int(chosen[g]) for g in self.node_groups],
            final_mask_rule="maximum minimum original residual; smallest mask tie",
            diagnostic_policy_F32_hex=raw.hex(),
            diagnostic_policy_F32_sha256=hashlib.sha256(raw).hexdigest(),
            parameter_quantization_only_not_actual_actor=True,
            actual_F32_actor_calls=0,actual_original96_pass_claimed=False,
            native_F32_must_check_all30_legal_masks=True,
            real_pruning_not_asserted_for_F32_kernel=True)

def solve_count_union(np,geometry,material,target_raw,check):
    """One finite projected trajectory over a preregistered guarded-cell union."""
    ctx=None
    report=dict(schema=SCHEMA,label=LABEL,status="failed",success=False,policy=None,
        model_calls=0,actual_F32_actor_calls=0,raw_encoder_forwards=0,
        actual_original96_pass_claimed=False,automatic_adoption=False,
        global_optimum_or_infeasibility_claimed=False,
        old_four_target_failures_preserved=True,
        screened_catalogue_common_winner_prioritized=True,
        counts_target_not_conflated_with_a_single_selected_cell=True,
        full_legal_masks_per_node=30,certified_real_remaining_masks_per_node=3,
        native_F32_requires_all_legal_mask_union=True,
        work_clock_owned_by_caller=True,original_provider_limits_not_overridden=True,
        recommended_total_child_CPU_work_deadline_seconds=38,
        original_margin=["1","4096"],extra_numeric_margin=EXTRA_NUMERIC_MARGIN,
        fixed_union_denominator=1152,
        caps=dict(iterations=MAX_ITERATIONS,chart_calls=MAX_CHARTS,
                  backtracks_per_iteration=MAX_BACKTRACKS,final_original_F64_chart_calls=1))
    try:
        ctx=ProjectedUnion(np,geometry,material,target_raw,check)
        report["directional_derivative_checks"]=ctx.derivative_check()
        report["derivative_check_scope"]="fixed smooth active branches; not central derivatives of a nonsmooth min"
        current=ctx.chart(ctx.start,purpose="initial_union")
        step=INITIAL_STEP
        ctx.record(current,0,step)
        reason="iteration_cap"
        for iteration in range(1,MAX_ITERATIONS+1):
            check()
            if current["minimum"]>=EXTRA_NUMERIC_MARGIN:
                reason="guarded_count_union_feasible"
                break
            accepted=None
            for _ in range(MAX_BACKTRACKS):
                check()
                trial_q=ctx.project(current["q"]-step*current["grad"])
                delta=trial_q-current["q"]
                if bool(np.array_equal(trial_q,current["q"])):
                    reason="represented_projected_stationary_without_union_feasibility"
                    break
                descent=float(np.sum(current["grad"]*delta))
                trial=ctx.chart(trial_q,purpose="trial_pending")
                ctx.record(trial,iteration,step)
                if descent<0 and trial["union_loss"]<=current["union_loss"]+ARMIJO*descent:
                    accepted=trial
                    ctx.mask_journal[trial["journal_index"]]["decision"]="accepted_trial"
                    break
                ctx.mask_journal[trial["journal_index"]]["decision"]="rejected_trial"
                ctx.counts["backtracks"]+=1
                step*=0.5
            if accepted is None:
                if reason!="represented_projected_stationary_without_union_feasibility":
                    reason="fixed_backtrack_limit_without_union_feasibility"
                break
            current=accepted
            ctx.counts["accepted_steps"]+=1
            step=min(MAX_STEP,step*2)
        best=ctx.best
        report.update(status="numerical_rejection",termination=reason,
            iterations_entered=iteration,best_original_F64_union_margin=best["union_margin"],
            best_hinge_loss=best["union_loss"],
            best_effective_F64_hex=struct.pack("<90d",*ctx.effective(best["q"]).reshape(-1)).hex(),
            best_white_F64_hex=struct.pack("<90d",*best["q"].reshape(-1)).hex())
        if best["minimum"]>=EXTRA_NUMERIC_MARGIN:
            final=ctx.finalize(best)
            report["final_parameter_guard"]=final
            if final["success"]:
                report.update(status="F64_proposal_pending_original_native_gate",
                              success=True,policy=final["policy"])
            else:
                report["termination"]="original115_union_or_F32_parameter_guard_rejected"
    except Exception as error:
        report.update(status="failed_or_budget_limited",success=False,policy=None,
            error=dict(type=type(error).__name__,message=str(error)[:2048]))
    if ctx is not None:
        report["counters"]=dict(ctx.counts)
        report["maximum_exact_metric_checked"]=pair(ctx.maximum_exact_original_policy_norm)
        report["maximum_exact_evaluated_policy_metric"]=pair(ctx.maximum_exact_evaluated_policy_norm)
        report["every_evaluated_chart_point_exact_original_ball_pass"]=(
            ctx.maximum_exact_evaluated_policy_norm<=ctx.B)
        report["remaining_original_policy_ball_squared"]=pair(ctx.B)
        report["trace_sample"]=ctx.trace
        report["trace_is_not_all_inner_trial_points"]=True
        report["complete_mask_journal"]=ctx.mask_journal
        report["mask_journal_covers_every_entered_chart"]=(
            len(ctx.mask_journal)==ctx.counts["chart_calls"])
        report["feature_groups"]=ctx.group_count
        report["independent_whole_input_array_pins"]=ctx.array_pins
        report["full_original_node_multiplicities"]=ctx.target["group_multiplicities"]
        if ctx.best is not None and "best_original_F64_union_margin" not in report:
            report["best_original_F64_union_margin"]=ctx.best["union_margin"]
            report["best_hinge_loss"]=ctx.best["union_loss"]
    report["independent_all30mask_F32_full96_full_media_and_cold_required"]=True
    report["positive_union_loss_does_not_prove_counts_infeasibility"]=True
    return report
