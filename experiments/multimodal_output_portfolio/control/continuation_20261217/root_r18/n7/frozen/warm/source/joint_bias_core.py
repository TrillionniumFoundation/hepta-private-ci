"""One joint bias-only video event from thetaF; exact aggregate radius and actual guards.
Only proposal windows use F64; the original complete evaluator decides actual eligibility.
"""
from fractions import Fraction as F
import hashlib, json, math, struct

SEED = "e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1"
ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
VIDEO_LENGTH = 12288
VIDEO_DENOMINATOR = VIDEO_LENGTH*255*255
EARLY = (3,58,67)
VIDEO_IDS = tuple(sorted(EARLY + tuple(11+9*b+t for b in range(8) for t in (0,1))))
RHO = F(84,1024)
PIXEL_GUARD = 1/64
MIN_BIAS_WINDOW = 2**-18
MIN_ROWS = 16
MAX_ROWS = 1024
def need(ok, message):
    if not ok: raise ValueError(message)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def pair(x): return [str(x.numerator),str(x.denominator)]
def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def pixel_range(k,target,strict=False):
    need(type(k) is int and type(target) is int and 0<=k<=255 and 0<=target<=255,"integer RGB byte")
    radius=abs(k-target)-int(strict)
    need(radius>=0,"strict event must have nonzero current error")
    return max(0,target-radius),min(255,target+radius)
def preactivation_bounds(low,high):
    """Conservative interior proposal bins, not an IEEE/tanh correctness certificate."""
    need(0<=low<=high<=255,"contiguous allowed integer pixel interval")
    left=max(0.0,low-0.5+PIXEL_GUARD)
    right=min(255.0,high+0.5-PIXEL_GUARD)
    return (None if left==0 else math.atanh(2*left/255-1),
            None if right==255 else math.atanh(2*right/255-1))
def observation_identity(observations):
    need(len(observations)==152,"8 contexts by19 actual video heads")
    for i,row in enumerate(observations):
        context,ordinal=divmod(i,19)
        need(row["context"]==context and row["payload_id"]==VIDEO_IDS[ordinal],"fixed context/payload order")
        need(row["early"]==(row["payload_id"] in EARLY),"early payload class")
        need(len(row["features"])==17 and row["features"][-1]==1.0
             and all(math.isfinite(v) and abs(v)<=1 for v in row["features"]),"actual bounded private features")
        need(len(row["decoded"])==len(row["target"])==VIDEO_LENGTH,"whole video pixels")
        need(all(type(v) is int and 0<=v<=255 for v in row["decoded"]),"decoded byte values")
        need(all(type(v) is int and 0<=v<=255 for v in row["target"]),"target byte values")
        if not row["early"]:
            need(type(row["leaf_count"]) is int and row["leaf_count"]>0,"positive original terminal leaf")
    return True

def row_slots(layout,pixel):
    blocks={x["name"]:x for x in layout["layout"]}
    w,b=blocks["head3_w"],blocks["head3_b"]
    need(w["shape"]==[VIDEO_LENGTH,16] and b["shape"]==[VIDEO_LENGTH]
         and w["offset"]==2472908 and b["offset"]==3259340
         and w["bytes"]==786432 and b["bytes"]==49152
         and type(pixel) is int and 0<=pixel<VIDEO_LENGTH,"original shared video head byte layout")
    # The original model stores byte offsets; convert once to F32 word indices.
    return [w["offset"]//4+16*pixel+i for i in range(16)]+[b["offset"]//4+pixel]

def at149(value):
    need(type(value) is float and math.isfinite(value), "finite represented F32")
    numerator,denominator=value.as_integer_ratio()
    need((1<<149)%denominator==0, "F32 denominator divides2^149")
    return numerator*((1<<149)//denominator)

def exact_origin_units(seed_raw,origin_raw,check=lambda:None):
    need(type(seed_raw) is bytes and len(seed_raw)==3308492 and sha(seed_raw)==SEED,
         "same complete original thetaF")
    need(type(origin_raw) is bytes and len(origin_raw)==len(seed_raw) and sha(origin_raw)==ORIGIN,
         "same complete original theta0")
    total=0
    for i,((old,),(new,)) in enumerate(zip(struct.iter_unpack("<f",origin_raw),
                                         struct.iter_unpack("<f",seed_raw))):
        if i%4096==0: check()
        need(math.isfinite(old) and math.isfinite(new) and abs(old)<=4 and abs(new)<=4,
             "full represented source box4")
        difference=at149(new)-at149(old);total+=difference*difference
    need(total<=(43*(1<<139))**2, "accepted thetaF exact ceil43/1024")
    return total

def choose_joint_events(observations,pre_chart,bias,seed_raw,origin_raw,layout,check=lambda:None):
    """One finite analytic scan; one best strict-event midpoint per bias coordinate.
    Every score counts only its frozen single terminal event. No LP/model/lambda trials.
    All rows refer to the same thetaF. Actual joint guards, never this chart, decide success.
    """
    observation_identity(observations)
    need(len(pre_chart)==152 and all(len(r)==VIDEO_LENGTH for r in pre_chart)
         and len(bias)==VIDEO_LENGTH, "complete F64 proposal chart")
    row_slots(layout,0)
    baseline_norm=exact_origin_units(seed_raw,origin_raw,check)
    candidates=[];windows=events=rounded_rejections=0
    for pixel in range(VIDEO_LENGTH):
        check()
        slot=row_slots(layout,pixel)[-1]
        before=seed_raw[4*slot:4*slot+4]
        old=struct.unpack("<f",before)[0]
        need(float(bias[pixel])==old, "proposal bias equals actual original F32")
        lower=max(-float(RHO),-4-old);upper=min(float(RHO),4-old)
        for n,obs in enumerate(observations):
            k,t=obs["decoded"][pixel],obs["target"][pixel]
            a=float(pre_chart[n][pixel]);need(math.isfinite(a),"finite proposal chart")
            lo,hi=preactivation_bounds(*((k,k) if obs["early"] else pixel_range(k,t)))
            if lo is not None: lower=max(lower,lo-a)
            if hi is not None: upper=min(upper,hi-a)
            if lower>=upper: break
        if lower>=upper: continue
        windows+=1;best=None
        for n,obs in enumerate(observations):
            if obs["early"]: continue
            k,t=obs["decoded"][pixel],obs["target"][pixel]
            distance=abs(k-t)
            if distance<2: continue
            lo,hi=preactivation_bounds(*pixel_range(k,t,True));a=float(pre_chart[n][pixel])
            left=max(lower,lo-a) if lo is not None else lower
            right=min(upper,hi-a) if hi is not None else upper
            if right-left<MIN_BIAS_WINDOW: continue
            events+=1
            middle=(left+right)/2
            proposal=old+middle
            if not math.isfinite(proposal) or abs(proposal)>4:
                rounded_rejections+=1;continue
            after=struct.pack("<f",proposal);new=struct.unpack("<f",after)[0]
            delta=F.from_float(new)-F.from_float(old)
            if not math.isfinite(new) or abs(new)>4 or not delta or not (
                    F.from_float(left)<=delta<=F.from_float(right)):
                rounded_rejections+=1;continue
            gain=2*distance-1;weighted=obs["leaf_count"]*gain
            score=F(weighted)/(delta*delta)
            rank=(-score,-weighted,abs(delta),pixel,n)
            event=dict(pixel=pixel,observation_index=n,context=obs["context"],
                payload_id=obs["payload_id"],old_integer=k,target_integer=t,
                original_leaf_count=obs["leaf_count"],guaranteed_integer_SSE_drop=gain,
                proposal_weighted_single_event_SSE_drop=weighted,
                proposal_density=pair(score),bias_window=[left,right],bias_witness=middle,
                actual_bias_delta=pair(delta),before_f32_hex=before.hex(),after_f32_hex=after.hex())
            if best is None or rank<best[0]: best=(rank,event)
        if best is not None: candidates.append(best)
    candidates.sort(key=lambda row:row[0])
    selected=[];menu=[];step_norm=0;origin_norm=baseline_norm
    skipped={"maximum_rows":0,"aggregate_step_L2":0,"original_theta0_radius":0}
    for rank,(_,event) in enumerate(candidates):
        check()
        pixel=event["pixel"];slot=row_slots(layout,pixel)[-1]
        old=struct.unpack_from("<f",seed_raw,4*slot)[0]
        origin=struct.unpack_from("<f",origin_raw,4*slot)[0]
        new=struct.unpack("<f",bytes.fromhex(event["after_f32_hex"]))[0]
        delta_units=at149(new)-at149(old)
        increment=2*(at149(old)-at149(origin))*delta_units+delta_units*delta_units
        reason=None
        if len(selected)>=MAX_ROWS: reason="maximum_rows"
        elif step_norm+delta_units*delta_units>(84*(1<<139))**2: reason="aggregate_step_L2"
        elif origin_norm+increment>(1<<298)//64: reason="original_theta0_radius"
        event=dict(event,rank=rank,greedy_decision="selected" if reason is None else "skipped",
                   skip_reason=reason)
        menu.append(event)
        if reason is not None:
            skipped[reason]+=1
            continue
        step_norm+=delta_units*delta_units;origin_norm+=increment;selected.append(event)
        need(origin_norm>=0, "exact aggregate original squared norm")
    selected.sort(key=lambda x:x["pixel"])
    need(len({x["pixel"] for x in selected})==len(selected), "distinct selected bias coordinates")
    return dict(schema="video-bias-joint-frozen-selection.v1",selected=selected,menu=menu,
        selected_count=len(selected),candidate_available=MIN_ROWS<=len(selected)<=MAX_ROWS,
        minimum_rows=MIN_ROWS,maximum_rows=MAX_ROWS,
        scan=dict(rows_scanned=VIDEO_LENGTH,scalar_observations=152,
            nonempty_bias_windows=windows,strict_event_windows=events,
            distinct_rows_with_one_rounded_event=len(candidates),
            rounded_event_rejections=rounded_rejections,greedy_skip_counts=skipped,
            ranking="single_frozen_count_times_SSE_drop_over_actual_delta_squared_then_weighted_drop_then_abs_delta_then_pixel_then_observation",
            all_scores_count_only_one_frozen_event_per_row=True,no_revisit_after_skip=True,
            no_model_trial_or_post_guard_reselection=True,additional_model_calls=0,LP_calls=0,
            adaptive_lambda_trials=0),
        original_theta0_L2_squared_before=pair(F(baseline_norm,1<<298)),
        original_theta0_L2_squared_after=pair(F(origin_norm,1<<298)),
        actual_joint_step_L2_squared=pair(F(step_norm,1<<298)),
        all_deltas_relative_to_same_thetaF=True,proposal_only_actual_joint_guard_required=True)

def write_bias_set(seed_raw,origin_raw,layout,selection,check=lambda:None):
    baseline_norm=exact_origin_units(seed_raw,origin_raw,check)
    events=selection["selected"]
    need(selection["schema"]=="video-bias-joint-frozen-selection.v1" and
         selection["candidate_available"] and MIN_ROWS<=len(events)<=MAX_ROWS and
         selection["selected_count"]==len(events), "one complete frozen joint selection")
    need([e["pixel"] for e in events]==sorted({e["pixel"] for e in events}),
         "strictly ordered distinct bias coordinates")
    out=bytearray(seed_raw);step_norm=0;formula_norm=baseline_norm;slots=[]
    for event in events:
        check()
        pixel=event["pixel"];slot=row_slots(layout,pixel)[-1]
        need(event["greedy_decision"]=="selected" and event["skip_reason"] is None,
             "only once-selected rows; no omitted failure reselection")
        before=seed_raw[4*slot:4*slot+4];after=bytes.fromhex(event["after_f32_hex"])
        need(before.hex()==event["before_f32_hex"] and len(after)==4 and after!=before,
             "same source word and one new represented bias")
        old=struct.unpack("<f",before)[0];new=struct.unpack("<f",after)[0]
        need(math.isfinite(new) and abs(new)<=4, "actual joint parameter box4")
        delta=F.from_float(new)-F.from_float(old)
        need(delta and pair(delta)==event["actual_bias_delta"],"exact frozen represented delta")
        left,right=event["bias_window"]
        need(math.isfinite(left) and math.isfinite(right) and
             right-left>=MIN_BIAS_WINDOW and F.from_float(left)<=delta<=F.from_float(right),
             "rounded delta inside original guarded window")
        middle=event["bias_witness"]
        need(math.isfinite(middle) and middle==(left+right)/2 and
             struct.pack("<f",old+middle)==after,
             "only original once-rounded midpoint, not a new proposal")
        origin=struct.unpack_from("<f",origin_raw,4*slot)[0]
        du=at149(new)-at149(old);d=at149(old)-at149(origin)
        step_norm+=du*du;formula_norm+=2*d*du+du*du
        out[4*slot:4*slot+4]=after;slots.append(slot)
    need(step_norm<=(84*(1<<139))**2,"exact aggregate step L2 cap84/1024")
    need(pair(F(step_norm,1<<298))==selection["actual_joint_step_L2_squared"] and
         pair(F(formula_norm,1<<298))==selection["original_theta0_L2_squared_after"] and
         pair(F(baseline_norm,1<<298))==selection["original_theta0_L2_squared_before"],
         "frozen greedy aggregate and exact cross terms agree")
    result=bytes(out);at=0
    for slot in slots:
        need(result[at:4*slot]==seed_raw[at:4*slot],
             "all bytes between selected biases unchanged")
        at=4*slot+4
    need(result[at:]==seed_raw[at:],"all remaining bytes unchanged")
    full_norm=0
    for i,((origin,),(new,)) in enumerate(zip(struct.iter_unpack("<f",origin_raw),
                                            struct.iter_unpack("<f",result))):
        if i%4096==0: check()
        need(math.isfinite(new) and abs(new)<=4,"complete actual checkpoint box4")
        du=at149(new)-at149(origin);full_norm+=du*du
    need(full_norm==formula_norm and full_norm<=(1<<298)//64,
         "complete actual original theta0 radius1/8 independent of greedy formula")
    return result,dict(schema="video-bias-joint-actual-F32-edit.v1",changed_slots=slots,
        changed_words=len(slots),selected_pixel_indices=[e["pixel"] for e in events],
        actual_joint_step_L2_squared=pair(F(step_norm,1<<298)),
        actual_original_L2_squared=pair(F(full_norm,1<<298)),original_radius_pass=True,
        exact_disjoint_cross_terms_and_full_checkpoint_agree=True,
        outside_selected_bias_words_byte_exact=True,all_head_weights_byte_exact=True,
        adapter_flow_policy_text_unchanged=True,all_deltas_from_same_thetaF=True,box4=True)

def verify_video_probe(observations,candidate,selection):
    """Validate the actual joint F32/codec endpoint, without assuming row independence."""
    need(len(observations)==len(candidate)==152,"complete baseline and joint video probe")
    events=selection["selected"];pixels={e["pixel"] for e in events}
    need(MIN_ROWS<=len(pixels)==len(events)<=MAX_ROWS,"whole frozen joint coordinate set")
    failures=[];terminal=[];strict=[];valid=[]
    for i,(old,new) in enumerate(zip(observations,candidate)):
        need(new["context"]==old["context"] and new["payload_id"]==old["payload_id"],
             "same current baseline head call")
        good=bool(new["decoded_valid"]) and len(new["decoded"])==VIDEO_LENGTH
        valid.append(good)
        issues=[]
        if len(new["raw"])!=len(old["raw"]): issues.append("canonical_payload_length_changed")
        if not good:
            failures.append(dict(index=i,reasons=issues+["invalid_decoder"]))
            continue
        need(all(type(x) is int and 0<=x<=255 for x in new["decoded"]),
             "actual joint decoded integer range")
        if old["early"]:
            if new["raw"]!=old["raw"]: issues.append("whole_early_payload_changed")
        else:
            outside=[];worse=[];outside_count=worse_count=0
            old_sse=new_sse=0
            for pixel,(a,b,t) in enumerate(zip(old["decoded"],new["decoded"],old["target"])):
                oe=(a-t)**2;ne=(b-t)**2;old_sse+=oe;new_sse+=ne
                if pixel not in pixels and a!=b:
                    outside_count+=1
                    if len(outside)<16: outside.append(pixel)
                if pixel in pixels and ne>oe:
                    worse_count+=1
                    if len(worse)<16: worse.append(pixel)
            if outside_count: issues.append("unselected_integer_coordinate_changed")
            if worse_count: issues.append("selected_coordinate_squared_error_increased")
            if new_sse>old_sse: issues.append("whole_terminal_SSE_increased")
            terminal.append(dict(index=i,context=old["context"],payload_id=old["payload_id"],
                leaf_count=old["leaf_count"],SSE_before=old_sse,SSE_after=new_sse,
                unselected_changed_count=outside_count,selected_worse_count=worse_count,
                first16_unselected_changes=outside,first16_selected_worse=worse))
            if new_sse<old_sse:
                strict.append(dict(index=i,context=old["context"],payload_id=old["payload_id"],
                    leaf_count=old["leaf_count"],SSE_drop=old_sse-new_sse))
        if issues: failures.append(dict(index=i,reasons=issues))
    realization=[]
    for event in events:
        n,pixel=event["observation_index"],event["pixel"]
        need(type(n) is int and 0<=n<152 and pixel in pixels,"frozen selected call")
        old,new=observations[n],candidate[n]
        need(not old["early"] and old["context"]==event["context"] and
             old["payload_id"]==event["payload_id"] and
             old["decoded"][pixel]==event["old_integer"] and
             old["target"][pixel]==event["target_integer"] and
             old["leaf_count"]==event["original_leaf_count"],"strict event uses exact original data")
        drop=((old["decoded"][pixel]-old["target"][pixel])**2-
              (new["decoded"][pixel]-old["target"][pixel])**2) if valid[n] else None
        passed=drop is not None and drop>=event["guaranteed_integer_SSE_drop"]
        realization.append(dict(pixel=pixel,index=n,actual_SSE_drop=drop,
            frozen_minimum=event["guaranteed_integer_SSE_drop"],passed=passed))
        if not passed: failures.append(dict(index=n,pixel=pixel,
                                           reasons=["frozen_selected_strict_event_not_realized"]))
    return dict(schema="video-bias-joint-actual-probe-guard.v1",passed=not failures,
        early_payload_calls=24,terminal_calls=128,selected_rows=len(events),
        failures=failures,all_terminal_integer_SSE=terminal,
        strict_terminal_events=strict,frozen_event_realizations=realization,
        all_unselected_coordinates_exact=all(x["unselected_changed_count"]==0 for x in terminal),
        all_selected_coordinate_errors_nonincrease=all(x["selected_worse_count"]==0 for x in terminal),
        all128_terminal_rows_present=len(terminal)==128,
        whole_head_F32_row_separability_assumed=False,
        actual_Q32_and_full96_evaluation_still_required=True)

def verify_full_tree_records(before,after,observations,candidate_probe,pixel):
    """Verify exact state/law/early-public invariants on actual original full-tree outputs."""
    need(len(before)==len(after)==8,"all8 original full actual trees")
    by_call={(r["context"],r["payload_id"]):r for r in candidate_probe}
    strict=[];all_rewards=0
    for context,(old,new) in enumerate(zip(before,after)):
        need(old["schema"]==new["schema"]=="neural-media-actual-tree-text-initial-memory-v1","same original tree semantics")
        for key in ("encoder_memory","initial_public_sha256","root_legal_actions","requested_modalities",
                    "policy_nodes","first_branches","integer_total","failure_probability_count",
                    "decoder_route","all_canonical_paths_constructed"):
            need(old[key]==new[key],"actual fixed state/law/public identity:"+key)
        need(len(old["payloads"])==len(new["payloads"])==76 and len(old["leaves"])==len(new["leaves"])==73,"whole finite tree")
        for pid,(op,np) in enumerate(zip(old["payloads"],new["payloads"])):
            for key in ("mode","emission_public_state_f32_hex","model_head_argument_state_f32_hex",
                        "text_uses_encoder_memory"):
                need(op[key]==np[key],"every actual decoder state/route unchanged")
            if pid not in VIDEO_IDS or pid in EARLY:
                for key in ("mode","bytes","sha256","decoded_valid","structural_complete","feedback_f64_hex","quality"):
                    need(op[key]==np[key],"all early and non-video payloads unchanged")
            else:
                observed=by_call[(context,pid)]
                need(np["sha256"]==sha(observed["raw"]) and np["bytes"]==len(observed["raw"])
                     and np["decoded_valid"] and np["structural_complete"],"full generation equals independently probed terminal bytes")
                oq=F(*map(int,op["quality"]));nq=F(*map(int,np["quality"]))
                need(nq>=oq,"all actual terminal payload quality nondecreasing")
        for i,(ol,nl) in enumerate(zip(old["leaves"],new["leaves"])):
            for key in ("payload_ids","count","depth","path","structural_complete","terminal_status","fee"):
                need(ol[key]==nl[key],"unchanged full canonical leaf/fee/count")
            need(nl["reward_q32_raw"]>=ol["reward_q32_raw"],"actual per-leaf Q32 nondecreasing")
            all_rewards+=1
            if ol["count"]>0 and nl["reward_q32_raw"]>ol["reward_q32_raw"]:
                strict.append(dict(context=context,leaf=i,count=ol["count"],
                    original_q32=ol["reward_q32_raw"],candidate_q32=nl["reward_q32_raw"]))
    need(strict,"one actual positive-probability leaf has strictly larger Q32")
    return dict(schema="video-head-one-row-full-generation-guard.v1",passed=True,
        all8_original_full_trees=True,all584_leaf_Q32_checked=all_rewards==584,
        all96_original_quality_gates_still_required=True,
        all_early_public_payloads_and_policy_nodes_exact=True,
        complete_conditional_laws_and_public_partition_fixed=True,
        strict_positive_probability_Q32_leaves=strict,
        continuous_chart_success_substituted_for_actual_integer_guards=False)

