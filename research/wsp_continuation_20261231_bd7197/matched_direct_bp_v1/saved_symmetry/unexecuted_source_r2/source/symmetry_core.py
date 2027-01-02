"""Saved-input symmetry only. Definition source; no optimizer/score/filter/RNG.
All exact arithmetic is dispatched only by a separately reviewed once owner.
"""
from fractions import Fraction as Q
import struct
from collections import Counter
from . import bounded_io as B
from . import input_adapter as A

SCHEMA = "hepta.fixed-field.saved-symmetry.v1"
MAX_BITS = 16384

def bounded(x):
    B.require(type(x) is Q and max(abs(x.numerator).bit_length(),
              x.denominator.bit_length()) <= MAX_BITS, "SYMMETRY_RATIONAL_BITS")
    return x

def dot(x,y):
    B.require(len(x)==len(y),"EXACT_DOT_SHAPE")
    total=Q()
    for a,b in zip(x,y):
        total=bounded(total+bounded(a*b))
    B.count("symmetry_exact_dot_terms",len(x))
    return total

def peak(xs):
    return max(xs,default=Q())

def positive_counter(key,n=1):
    B.count(key,n)

def audit(raw,emit):
    B.require(not B.COUNTS.get("symmetry_started",0),"NO_PARTIAL_REENTRY")
    B.count("symmetry_started")
    saved=A.archive_inputs(raw)
    train=saved["train"];q=saved["q"]
    group={};meta=[]
    for i,r in enumerate(train):
        B.check_time()
        B.require(type(r.get("scenario_index")) is int and 0<=r["scenario_index"]<3
          and r.get("kind") in ("static","markov","forced")
          and type(r.get("seed")) is int and r["seed"]>=0
          and type(r.get("mirror")) is int and r["mirror"] in (-1,1)
          and type(r.get("label")) is int and r["label"] in (-1,1),
          "ORIGINAL_TYPED_MIRROR_METADATA")
        B.require(r["row_id"]==2*r["seed"]+int(r["mirror"]==-1),"ORIGINAL_ROW_ID_FORMULA")
        key=(r["scenario_index"],r["seed"])
        group.setdefault(key,[]).append(i)
        meta.append({"index":i,"row_id":r["row_id"],"scenario_index":r["scenario_index"],
                     "kind":r["kind"],"seed":r["seed"],"mirror":r["mirror"]})
    B.count("TRAIN_label_values_semantically_used_for_mirror_only",384)
    B.require(len(group)==192,"ORIGINAL_192_SEED_PAIRS")
    pairs=[];partner={}
    for key,ids in sorted(group.items()):
        B.require(len(ids)==2 and {train[i]["mirror"] for i in ids}=={-1,1}
          and len({train[i]["kind"] for i in ids})==1,"COMPLETE_ORIGINAL_PAIR")
        ip=next(i for i in ids if train[i]["mirror"]==1)
        im=next(i for i in ids if train[i]["mirror"]==-1)
        pairs.append((ip,im));partner[ip]=im;partner[im]=ip
    qdiff={};label_ok=True;q_exact=True
    for ordinal,(ip,im) in enumerate(pairs):
        B.check_time()
        eps=tuple(bounded(q[im][j]-q[ip][j^1]) for j in range(24))
        qdiff[ip]=eps
        qdiff[im]=tuple(bounded(-eps[j^1]) for j in range(24))
        label_pair=train[im]["label"]==-train[ip]["label"]
        label_ok &= label_pair
        exact=all(x==0 for x in eps);q_exact &= exact
        emit("Q_PAIRS",{"schema":SCHEMA+".q-pair","ordinal":ordinal,
             "positive":meta[ip],"negative":meta[im],"labels_negate":label_pair,
             "q_negative_minus_positive_swapped":eps,
             "joint_pair_masses_positive":tuple(q[ip][2*k]+q[ip][2*k+1] for k in range(12)),
             "joint_pair_masses_negative":tuple(q[im][2*k]+q[im][2*k+1] for k in range(12)),
             "joint_sum_minus_one_positive":bounded(sum(q[ip],Q())-1),
             "joint_sum_minus_one_negative":bounded(sum(q[im],Q())-1),
             "label_sum":train[ip]["label"]+train[im]["label"],
             "q_swap_real_exact":exact,
             "q_is_joint_not_individually_normalized":True})
        B.count("q_swap_coordinate_comparisons",24)
        B.count("saved_q_pair_records_returned")
    summaries={}
    for rep in ("hcsn","ewma"):
        B.check_time()
        bound=A.representation_inputs(saved,rep)
        _,wv=B.finite_words(bound["current_raw"],32,"field_F32_values_decoded")
        _,pv=B.finite_words(bound["parent_raw"],32,"field_F32_values_decoded")
        w=(wv[:48],wv[48:]);p=(pv[:48],pv[48:])
        B.require(all(w[0][j]==-w[1][j] and p[0][j]==-p[1][j] for j in range(48)),
                  "ORIGINAL_CENTERED_REAL_FIELDS")
        v=tuple(w[1][j]-w[0][j] for j in range(48))
        vp=tuple(p[1][j]-p[0][j] for j in range(48))
        z0=tuple(v[24+j] if j%2==0 else -v[24+j] for j in range(24))
        B.require(all(x>=0 for x in z0) and all(z0[j]==z0[j^1] for j in range(24)),
                  "ORIGINAL_NONNEGATIVE_PAIRED_CURRENT")
        s=bound["rms"];cost_old=dot(s[:24],tuple(abs(v[j]-vp[j]) for j in range(24)))
        remaining=bounded(Q(4)-cost_old)
        B.require(remaining>=0 and dot(s[24:],z0)<=remaining,"CURRENT_SOURCE_BUDGET")
        B.count("current_parent_budget_checks")
        old=[];old_words=[]
        for row in train:
            B.check_time()
            values=row["features"][rep]
            B.require(type(values) is list and len(values)==24
                      and all(type(x) in (int,float) for x in values),"ORIGINAL_OLD24")
            words,vals=B.finite_words(struct.pack("<24d",*map(float,values)),64,
                                     "all_train_old24_F64_values_decoded")
            B.require(all(abs(x)<=B.FEATURE_LIMIT for x in vals),"ORIGINAL_FEATURE_LIMIT")
            old.append(vals);old_words.append(words)
        bias=tuple(dot(h,v[:24]) for h in old)
        amplitude=tuple(dot(tuple(abs(x) for x in h),
                       tuple(abs(w[0][j])+abs(w[1][j]) for j in range(24))) for h in old)
        rms_diff=tuple(bounded(s[24+(j^1)]-s[24+j]) for j in range(24))
        rms_exact=all(x==0 for x in rms_diff)
        B.count("RMS_pair_comparisons",12)
        cost_defect=bounded(remaining*peak(abs(rms_diff[j])/s[24+j] for j in range(24)))
        old_exact=old_bits=True;bias_exact=True;amplitude_exact=True
        loss_bound=Q();score_bounds={}
        for i in range(384):
            j=partner[i];eps=qdiff[i]
            e=bounded(abs(bias[j]+bias[i])+remaining*peak(abs(eps[k])/s[24+k] for k in range(24)))
            score_bounds[i]=e
            residual_bound=bounded(abs(bias[j])+1+remaining*peak(q[j][k]/s[24+k] for k in range(24)))
            er=bounded(abs(bias[j]+bias[i]-train[j]["label"]-train[i]["label"])
                       +remaining*peak(abs(eps[k])/s[24+k] for k in range(24)))
            loss_bound=bounded(loss_bound+bounded(residual_bound*er+er*er/2))
        loss_bound=bounded(loss_bound/384)
        regularizer_bound=bounded(Q(1,512)*sum((abs(s[24+(j^1)]**2-s[24+j]**2)*
                              (remaining/s[24+j]+z0[j])**2 for j in range(24)),Q()))
        for ordinal,(ip,im) in enumerate(pairs):
            B.check_time()
            delta=tuple(bounded(a+b) for a,b in zip(old[ip],old[im]))
            exact=all(x==0 for x in delta)
            bits=all(a==(b^(1<<63)) for a,b in zip(old_words[ip],old_words[im]))
            db=bounded(bias[im]+bias[ip]);da=bounded(amplitude[im]-amplitude[ip])
            old_exact &= exact;old_bits &= bits;bias_exact &= db==0;amplitude_exact &= da==0
            emit("REP_PAIRS",{"schema":SCHEMA+".representation-pair","representation":rep,
                 "ordinal":ordinal,"positive":meta[ip],"negative":meta[im],
                 "old24_real_sum":delta,"old24_negation_bits_exact":bits,
                 "old24_real_odd":exact,"old_score_bias_sum":db,
                 "old_absolute_magnitude_difference":da,
                 "uniform_ideal_score_mirror_bound_positive":score_bounds[ip],
                 "uniform_ideal_score_mirror_bound_negative":score_bounds[im],
                 "original_F64_readout_additional_error_not_evaluated":True})
            B.count("old24_pair_coordinate_comparisons",24)
            B.count("representation_pair_records_returned")
        guards={item["original_index"]:item for item in bound["protected_rows"]}
        B.require(len(guards)==354,"ORIGINAL_PROTECTION_CARDINALITY")
        for i,g in guards.items():
            B.require(g["features"]==old[i]+q[i],"INDEPENDENT_PROTECTED_INPUT_AGREEMENT")
        B.count("protected_input_value_agreements",354*48)
        guard_closed=True;guard_semantic=True;guard_algebra=True
        role_counts=Counter(g["role"] for g in guards.values())
        max_guard_bound=Q()
        for i,g in sorted(guards.items()):
            B.check_time();j=partner[i];other=guards.get(j)
            if other is None:
                guard_closed=guard_semantic=guard_algebra=False
                emit("GUARD_PAIRS",{"schema":SCHEMA+".guard-pair","representation":rep,
                    "index":i,"row_id":g["row_id"],"partner_index":j,"partner_row_id":train[j]["row_id"],
                    "closed":False,"guard_difference":None,"uniform_bound":None})
                B.count("guard_row_records_returned")
                continue
            semantic=(other["role"]==g["role"] and other["sign"]==-g["sign"]
                      and other["required"]==g["required"])
            guard_semantic &= semantic
            c1=g["sign"]*bias[i]-B.GAMMA*amplitude[i]-B.TINY-g["required"]
            c2=other["sign"]*bias[j]-B.GAMMA*amplitude[j]-B.TINY-other["required"]
            coef1=tuple((g["sign"]*(1 if k%2==0 else -1)-B.GAMMA)*q[i][k] for k in range(24))
            coef2=tuple((other["sign"]*(1 if k%2==0 else -1)-B.GAMMA)*q[j][k] for k in range(24))
            dc=bounded(c2-c1);dv=tuple(bounded(coef2[k]-coef1[k^1]) for k in range(24))
            exact=dc==0 and all(x==0 for x in dv);guard_algebra &= exact
            uniform=bounded(abs(dc)+remaining*peak(abs(dv[k])/s[24+k] for k in range(24)))
            max_guard_bound=max(max_guard_bound,uniform)
            emit("GUARD_PAIRS",{"schema":SCHEMA+".guard-pair","representation":rep,
                "index":i,"row_id":g["row_id"],"partner_index":j,"partner_row_id":other["row_id"],
                "role":g["role"],"partner_role":other["role"],"closed":True,
                "signs_opposite":other["sign"]==-g["sign"],"required_exact_equal":other["required"]==g["required"],
                "semantic_match":semantic,"constant_difference":dc,"coefficient_differences":dv,
                "guard_algebra_exact":exact,"uniform_bound":uniform,
                "positive_slack_or_feasibility_transfer_claimed":False})
            B.count("guard_coefficient_comparisons",24);B.count("guard_row_records_returned")
        exact_all=bool(label_ok and q_exact and bias_exact and amplitude_exact and
                       rms_exact and guard_closed and guard_semantic and guard_algebra)
        summaries[rep]={"representation":rep,"current_sha256":A.CURRENT[rep],
            "parent_sha256":A.PARENT[rep],"original_old48_unchanged_by_audit":True,
            "old_cost":cost_old,"remaining_parent_budget":remaining,"RMS_pair_differences":rms_diff,
            "uniform_cost_swap_bound":cost_defect,"uniform_data_objective_swap_bound":loss_bound,
            "data_objective_bound_includes_observed_label_mirror_defect":True,
            "uniform_regularizer_swap_bound":regularizer_bound,
            "uniform_total_objective_swap_bound":bounded(loss_bound+regularizer_bound),
            "maximum_uniform_guard_swap_bound":max_guard_bound if guard_closed else None,
            "labels_negate":label_ok,"q_swap_exact":q_exact,"old_features_real_odd":old_exact,
            "old_features_bit_negation":old_bits,"old_score_bias_odd":bias_exact,
            "old_absolute_magnitude_even":amplitude_exact,"RMS_pair_exact":rms_exact,
            "guard_set_closed":guard_closed,"guard_semantic_mirrors":guard_semantic,
            "guard_coefficients_mirror_exact":guard_algebra,"protection_role_counts":dict(role_counts),
            "exact_symmetry_sufficient_conditions_pass":exact_all,
            "objective_near_symmetry_implies_domain_invariance":False,
            "primary_recommendation":"SAME_12_DOMAIN_DIRECT_BP" if exact_all else "FREEZE_DEFECTS_BEFORE_TRAINING_BRANCH",
            "24_dimension_capacity_gain_proven":False,"function_rank":None}
        emit("REP_SUMMARIES",summaries[rep])
    B.require(B.COUNTS["saved_q_pair_records_returned"]==192
       and B.COUNTS["representation_pair_records_returned"]==384
       and B.COUNTS["guard_row_records_returned"]==708,"COMPLETE_SAVED_AUDIT_COUNTS")
    return {"schema":SCHEMA+".result","status":"SAVED_ONLY_COMPLETE","representations":summaries,
      "q_pair_unit_sum_assumed":False,"function_rank_computed":False,
      "FP_array_library_imports":0,"original_consumer_calls":0,"filter_calls":0,
      "training_calls":0,"solver_calls":0,"new_candidates":0,"algorithmic_RNG_calls":0,
      "new_holdout_rows":0,"actual_BP_design_authorized":False,
      "source_runtime_authentication_belongs_to_owner":True,"counts":dict(B.COUNTS)}
