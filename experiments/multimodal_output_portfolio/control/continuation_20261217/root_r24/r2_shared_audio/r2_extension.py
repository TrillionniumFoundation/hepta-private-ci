
# R2 independent training extension. Original R1 definitions above remain unchanged.
# Inference always uses the original target-free build_tree/evaluate_family_train8.
R2_SCHEMA = "hepta.r2.shared-audio-constrained-probe.v1"
R2_BETA = F(1,64)
R2_TRUST = F(1,256)
R2_SUPPORT = (4000,12000)
R2_DIM = 8000*17
R2_DUAL_STEPS = 512

def r2_proxy_context(model,packet,item,family,scale,arm,check,counters):
    """Training only: targets enter losses, never actor/flow/feedback/allocation."""
    actor=packet["actor"];mask=actor["mask"]
    need(set(actor)=={"inputs","embedding","mask"} and item["family"]==family,
         "strict original target-free actor and same family")
    roots={};targets={};support={}
    for mode in (1,2,3):
        check();joint.bump(counters,"decode")
        decoded=codec.decode(mode,actor["inputs"][mode])
        residual.validate_anchor(mode,actor["inputs"][mode],decoded,residual.TASK_KIND)
        roots[mode]=torch.tensor(decoded[1],dtype=torch.float64)
        targets[mode]=torch.tensor(packet["targets"][mode][1],dtype=torch.float64)
        support[mode]=torch.tensor([residual.damaged_coordinate(mode,j) for j in range(codec.LENGTHS[mode])],
                                  dtype=torch.float64)
    root_audio=tuple(int(v) for v in roots[2].tolist());target_audio=packet["targets"][2][1]
    raw_sse=sum((a-b)**2 for a,b in zip(root_audio,target_audio))
    need(type(raw_sse) is int and raw_sse>=0 and codec.LENGTHS[2]==16000,
         "original full audio SSE and 8000-coordinate update support")
    raw_loss=torch.tensor(float(raw_sse),dtype=torch.float64)
    joint.bump(counters,"initial");h0=model.initial(actor["embedding"],mask)
    need(words(h0).hex()==item["nodes"][0]["state_f32_hex"],"actual incumbent initial state")
    obs0=joint.tensor_from_hex(item["root_feedback_f32_hex"],16)
    def q_policy(h,remaining,node):
        joint.bump(counters,"policy");p=model.policy(h,remaining,mask)
        need(words(p).hex()==node["policy_f32_hex"],"actual incumbent policy replay")
        p=p.to(torch.float64);p=p/p.sum()
        return (1+11*p)/16
    text_quality=float(frac(item["leaf_quality"][0][0]));rounding_bounds=[]
    def emit_proxy(pre,sigma,anchor,depth):
        outputs={};quality=[torch.tensor(text_quality,dtype=torch.float64)]
        for mode in (1,2,3):
            check();joint.bump(counters,"head");head=model.head(pre,mode,sigma)
            need(tuple(head.shape)==(codec.LENGTHS[mode],) and bool(torch.isfinite(head).all())
                 and float(head.detach().abs().max())<=1,"bounded original numeric head")
            if mode==2 and depth==1:
                rounding_bounds.append(r2_exact_audio_rounding_bound(root_audio,target_audio,words(head),check))
            gain=32768 if mode==2 else 127.5
            low,high=(-32768,32767) if mode==2 else (0,255)
            value=torch.clamp(anchor[mode]+float(R2_BETA)*gain*support[mode]*head.to(torch.float64),low,high)
            outputs[mode]=value
            span=65535 if mode==2 else 255
            quality.append(1-(((value-targets[mode])/span)**2).mean())
        qs=torch.stack(quality)
        payoff=qs.sum()/8+qs.min()/2-float(fees(scale)[depth])
        audio_sse=((outputs[2]-targets[2])**2).sum()
        return outputs,payoff,audio_sse
    root_q=q_policy(h0,2,item["nodes"][0]);k0=tuple(item["allocations"][0])
    pre=interface.control(model,h0,k0,obs0,2,mask,counters)
    need(words(pre).hex()==item["controls"][0]["pre_state_f32_hex"],"incumbent root control")
    groups={};losses=[raw_loss]
    for n,sigma in enumerate((-1,1)):
        first,value1,loss1=emit_proxy(pre,sigma,roots,1);losses.append(loss1)
        obs1=joint.tensor_from_hex(item["child_feedback_f32_hex"][n],16)
        h1=interface.control(model,pre,k0,obs1,2,mask,counters,post=True)
        need(words(h1).hex()==item["nodes"][n+1]["state_f32_hex"],"incumbent public feedback state")
        child=q_policy(h1,1,item["nodes"][n+1]);k1=tuple(item["allocations"][n+1])
        second=interface.control(model,h1,k1,obs1,1,mask,counters)
        need(words(second).hex()==item["controls"][n+1]["pre_state_f32_hex"],"incumbent child control")
        reach=(1-root_q[4])/2;values=[value1];weights=[reach*child[4]]
        for tau in (-1,1):
            _,value2,loss2=emit_proxy(second,tau,first,2)
            losses.append(loss2);values.append(value2);weights.append(reach*(1-child[4])/2)
        group=groups.setdefault(item["child_classes"][n],([],[]))
        group[0].extend(values);group[1].extend(weights)
    root_quality=[frac(v) for v in item["leaf_quality"][0]]
    root_phi=F(codec.q32(codec.joint_quality(root_quality)-fees(scale)[0]),1<<32)
    values=[torch.tensor(float(root_phi),dtype=torch.float64)];weights=[root_q[4]]
    for vv,ww in groups.values():
        values.append(joint.proxy_ce(vv,ww,arm));weights.append(torch.stack(ww).sum())
    objective=joint.proxy_ce(values,weights,arm)
    exact_counts={}
    node_laws,_=node_laws_three(item["nodes"],check,exact_counts)
    masses=seven_leaf_laws(node_laws)
    need(len(losses)==7 and set(masses)==set(ndu.LAW_NAMES),"all original seven leaves and three laws")
    margins=[]
    for law in ndu.LAW_NAMES:
        value=sum(losses[j]*float(masses[law][j]) for j in range(7))
        margins.append((raw_loss-value)/8000)
    need(bool(torch.isfinite(objective)) and all(bool(torch.isfinite(v)) for v in margins),
         "finite proposal-only objective and native-unit constraints")
    return objective,margins,{"video_id":item["video_id"],"raw_audio_SSE":raw_sse,
        "objective":float(objective.detach()),"native_MSE_proxy_margins":[float(v.detach()) for v in margins],
        "laws":list(ndu.LAW_NAMES),"raw_samples":16000,"damage_support":8000,
        "proxy_actor_law_reconstruction":exact_counts,
        "frozen_incumbent_public_classes":item["child_classes"],
        "actual_integer_or_new_public_history_derivative_claimed":False,
        "conditional_root_rounding_bounds":rounding_bounds}

def r2_linearization(model,packets,items,family,scale,arm,check):
    need(len(packets)==len(items)==8 and tuple(x["video_id"] for x in items)==joint.TRAIN_IDS,
         "complete original TRAIN8 only")
    for p in model.parameters():
        p.requires_grad_(False);p.grad=None
    parameters=(model.weights["head2_w"],model.weights["head2_b"])
    for p in parameters:
        p.requires_grad_(True)
    def vector(grads):
        need(len(grads)==2 and all(g is not None and bool(torch.isfinite(g).all()) for g in grads),
             "finite full shared audio-head gradients")
        w,b=grads
        need(tuple(w.shape)==(16000,16) and tuple(b.shape)==(16000,),
             "unchanged shared audio-head layout")
        need(int(torch.count_nonzero(w[:4000]))==int(torch.count_nonzero(w[12000:]))==
             int(torch.count_nonzero(b[:4000]))==int(torch.count_nonzero(b[12000:]))==0,
             "outside-support proposal gradient is exactly zero")
        return torch.cat((w[4000:12000].reshape(-1),b[4000:12000])).detach().to(torch.float64)
    joint.COUNTER_STAGE="proxy";counters={};g=torch.zeros(R2_DIM,dtype=torch.float64)
    A=torch.empty((24,R2_DIM),dtype=torch.float64);row_index=0;cvalues=[];records=[]
    for packet,item in zip(packets,items):
        check();value,margins,record=r2_proxy_context(model,packet,item,family,scale,arm,check,counters)
        joint.bump(counters,"backward")
        g+=vector(torch.autograd.grad(value/8,parameters,retain_graph=True,create_graph=False))
        for j,margin in enumerate(margins):
            check();joint.bump(counters,"backward")
            A[row_index].copy_(vector(torch.autograd.grad(margin,parameters,retain_graph=j<2,create_graph=False)))
            row_index+=1
            cvalues.append(float(margin.detach()))
        records.append(record)
        del value,margins
        check()
    c=torch.tensor(cvalues,dtype=torch.float64)
    expected={"initial":8,"policy":24,"pre_flow":24,"post_flow":16,"head":144,"decode":24,"backward":32}
    need(counters==expected and row_index==24 and tuple(A.shape)==(24,R2_DIM) and tuple(g.shape)==(R2_DIM,) and
         bool(torch.isfinite(A).all()) and bool(torch.isfinite(g).all()) and bool(torch.isfinite(c).all()),
         "one common head, all 24 proxy rows, symmetric complete gradient budget")
    return g,A,c,{"schema":R2_SCHEMA,"arm":arm,"family":family,"scale":pair(scale),
       "candidate_beta":pair(R2_BETA),"parameter_subspace":"head2_w/b rows 4000:12000 only",
       "subspace_words":R2_DIM,"shared_across_all_contexts_and_innovations":True,
       "proxy_objective":sum(x["objective"] for x in records)/8,"context_records":records,
       "calls":counters,"objective_gradient_l2":float(torch.linalg.vector_norm(g)),
       "constraint_gradient_l2":[float(v) for v in torch.linalg.vector_norm(A,dim=1)],
       "target_visible_only_to_training_loss":True,"new_encoder_calls":0,"encoder_VJP_calls":0,
       "policy_parameters_frozen":True,"old_R1_registration_modified":False,
       "proxy_scope":"Unrounded PCM/RGB, original incumbent feedback/allocation/history fixed. Exact three original incumbent laws weight 24 audio constraints. Actual candidate uses fresh closed-loop codec, histories and all96 gates."}

def r2_projected_dual(g,A,c,radius,check):
    """Finite proposal search, not a proof of true or affine feasibility."""
    need(tuple(A.shape)==(24,R2_DIM) and tuple(g.shape)==(R2_DIM,) and tuple(c.shape)==(24,) and
         math.isfinite(radius) and radius>0,"bounded declared shared-head trust problem")
    check()
    norms=torch.linalg.vector_norm(A,dim=1)
    zero_rows=norms==0
    scale=torch.where(zero_rows,torch.ones_like(norms),norms)
    rows=A
    rows.div_(scale[:,None])  # Consume the private Jacobian in place; no second 26 MiB copy.
    offset=c/scale
    need(bool(torch.isfinite(rows).all()) and bool(torch.isfinite(offset).all()),"finite positive row scaling")
    norm_g=float(torch.linalg.vector_norm(g))
    u=g*(radius/norm_g) if norm_g else torch.zeros_like(g)
    gram=rows@rows.T;gram=(gram+gram.T)/2
    b=rows@u;uu=float(torch.dot(u,u))
    need(bool(torch.isfinite(gram).all()) and float(torch.trace(gram))<=24+2**-36,
         "finite normalized Gram with fixed projected-gradient Lipschitz bound")
    lam=torch.zeros(24,dtype=torch.float64);best=None;journal=[];reason="FIXED_ITERATION_CAP"
    tolerance=2**-36
    for iteration in range(R2_DUAL_STEPS):
        if iteration%8==0:check()
        gl=gram@lam
        squared=uu+2*float(torch.dot(lam,b))+float(torch.dot(lam,gl))
        need(math.isfinite(squared) and squared>=-2**-36*max(1.0,uu),"finite Gram norm estimate")
        norm_v=math.sqrt(max(0.0,squared))
        shrink=min(1.0,radius/norm_v) if norm_v else 1.0
        residual=offset+shrink*(b+gl)
        violation=max(0.0,-float(residual.min()))
        utility=shrink*(uu+float(torch.dot(lam,b)))
        key=(violation,-utility,iteration)
        if best is None or key<best[0]:
            best=(key,lam.clone(),iteration)
        next_lam=torch.clamp(lam-residual/32,min=0)
        delta=float(torch.linalg.vector_norm(next_lam-lam))
        if iteration%16==0 or iteration==R2_DUAL_STEPS-1:
            journal.append({"iteration":iteration,"scaled_max_violation":violation,
                            "projected_dual_step_l2":delta,"trust_shrink":shrink,
                            "multiplier_max":float(lam.max())})
        if violation<=tolerance and delta<=tolerance:
            reason="ESTIMATED_KKT_TOLERANCE";break
        if not bool(torch.isfinite(next_lam).all()) or float(next_lam.max())>2**20:
            reason="FINITE_MULTIPLIER_RANGE_STOP";break
        lam=next_lam
    check();lam=best[1]
    v=u+rows.T@lam;norm_v=float(torch.linalg.vector_norm(v))
    d=v*(min(1.0,radius/norm_v) if norm_v else 1.0)
    norm_d=float(torch.linalg.vector_norm(d))
    if norm_d>radius:d=d*(radius/norm_d)
    scaled=offset+rows@d
    residual=scale*scaled
    need(bool(torch.isfinite(d).all()) and bool(torch.isfinite(residual).all()) and
         float(torch.linalg.vector_norm(d))<=radius*(1+2**-48),"finite reconstructed bounded proposal")
    conjugate=.5*norm_v**2 if norm_v<=radius else radius*norm_v-.5*radius**2
    dual=-conjugate-float(torch.dot(lam,offset))
    primal=.5*float(torch.dot(d,d))-float(torch.dot(u,d))
    feasible=float(scaled.min())>=-tolerance
    report={"schema":"hepta.r2.projected-dual-proposal.v1","iterations":iteration+1,
        "iteration_cap":R2_DUAL_STEPS,"stop_reason":reason,"chosen_iteration":best[2],
        "unit_metric":"identity in the explicitly frozen 136000-word shared subspace",
        "row_scaling_preserves_declared_affine_halfspaces":True,
        "native_MSE_row_scales":[float(v) for v in scale],
        "normalized_constraint_offsets":[float(v) for v in offset],
        "normalized_objective_cross":[float(v) for v in b],
        "normalized_objective_squared_norm":uu,
        "zero_gradient_rows":[j for j in range(24) if bool(zero_rows[j])],
        "zero_gradient_negative_margin_rows":[j for j in range(24) if bool(zero_rows[j]) and float(c[j])<0],
        "trust_radius":radius,"direction_l2":float(torch.linalg.vector_norm(d)),
        "objective_gradient_l2":norm_g,"predicted_objective_gain":float(torch.dot(g,d)),
        "native_MSE_affine_residuals":[float(v) for v in residual],
        "scaled_affine_residuals":[float(v) for v in scaled],
        "proxy_affine_feasible_estimated":feasible,
        "estimated_primal":primal,"estimated_dual":dual,
        "estimated_gap_if_estimated_feasible":primal-dual if feasible else None,
        "multipliers":[float(v) for v in lam],"normalized_Gram":[[float(v) for v in row] for row in gram],
        "iteration_journal":journal,"strict_infeasibility_proved":False,
        "actual_feasibility_proved":False,"floating_gap_is_estimated_only":True,
        "selection":"lowest observed affine maximum violation, then highest normalized proxy gain, then earliest iteration",
        "scope":"Dual of min .5||d||^2-u.d subject to scaled c+A d>=0 and ||d||<=radius; finite numerical iterates only. No enlarged parameter ball or constraints."}
    return d,report


def r2_exact_audio_rounding_bound(parent,target,head_words,check):
    """Training-only bound conditional on these observed F32 head words.
    No model call, byte serializer or feedback construction occurs here.
    """
    need(len(parent)==len(target)==16000 and type(head_words) is bytes and len(head_words)==64000,
         "complete conditional PCM data and actual observed head words")
    need(all(type(v) is int and -32768<=v<=32767 for v in parent) and
         all(type(v) is int and -32768<=v<=32767 for v in target),"original PCM integer range")
    # F32 = n/2^149; beta*gain=512, hence exact displacement n/2^140.
    den=1<<140;sse_numerator=0;rounded_sse=0;abs_residual_numerator=0;selected=0;changed=0
    for j,(word,) in enumerate(struct.iter_unpack("<I",head_words)):
        if j%512==0:check()
        magnitude=word&0x7fffffff
        need(magnitude<=0x3f800000,"finite observed head in original tanh range")
        old=parent[j]
        if 4000<=j<12000:
            exponent=(magnitude>>23)&255
            mantissa=(magnitude&0x7fffff)|(0x800000 if exponent else 0)
            numerator=mantissa<<(exponent-1 if exponent else 0)
            if word>>31:numerator=-numerator
            z=max(-32768*den,min(32767*den,old*den+numerator))
            rounded=residual.round_even_ratio(z,den)
            selected+=1;abs_residual_numerator+=abs(z-target[j]*den)
        else:
            z=old*den;rounded=old
        r=z-target[j]*den
        sse_numerator+=r*r;rounded_sse+=(rounded-target[j])**2;changed+=int(rounded!=old)
    need(selected==8000,"whole fixed audio damage support")
    difference=abs(rounded_sse*den*den-sse_numerator)
    bound_numerator=abs_residual_numerator*den+selected*(den*den//4)
    need(difference<=bound_numerator,"exact nearest-even conditional SSE error bound")
    return {"observed_head_sha256":codec.digest(head_words),"beta":pair(R2_BETA),
        "conditional_unrounded_SSE":pair(F(sse_numerator,den*den)),
        "conditional_rounded_integer_SSE":rounded_sse,
        "absolute_rounding_SSE_difference":pair(F(difference,den*den)),
        "rounding_SSE_bound":pair(F(bound_numerator,den*den)),
        "quality_error_bound":pair(F(bound_numerator,den*den*16000*65535**2)),
        "changed_integer_coordinates":changed,"native_serializer_calls":0,"new_model_calls":0,
        "scope":"Only these frozen parent/target/observed head words. Bound does not include a changed hidden state, future feedback, alias branch, parameter derivative error or an independently decoded actual byte output."}

def r2_apply_audio_direction(model,current,origin,d,radius,check):
    need(tuple(d.shape)==(R2_DIM,) and bool(torch.isfinite(d).all()) and
         float(torch.linalg.vector_norm(d))<=radius*(1+2**-48),"bounded full shared subspace direction")
    old,layout=model.checkpoint();need(old==current,"unmodified common checkpoint before proposal")
    with torch.no_grad():
        w=model.weights["head2_w"];b=model.weights["head2_b"]
        w[4000:12000].copy_((w[4000:12000].to(torch.float64)+d[:128000].reshape(8000,16)).to(torch.float32))
        b[4000:12000].copy_((b[4000:12000].to(torch.float64)+d[128000:]).to(torch.float32))
    candidate,new_layout=model.checkpoint();check()
    delta={}
    for row in layout["layout"]:
        begin=row["offset"];length=row["bytes"];end=begin+length
        if row["name"] not in ("head2_w","head2_b"):
            need(candidate[begin:end]==old[begin:end],"every nonaudio shared parameter byte frozen")
        else:
            stride=16 if row["name"].endswith("_w") else 1
            need(candidate[begin:begin+4*4000*stride]==old[begin:begin+4*4000*stride] and
                 candidate[begin+4*12000*stride:end]==old[begin+4*12000*stride:end],
                 "audio parameters outside known damage support frozen")
        before=struct.unpack("<%dI"%(length//4),old[begin:end])
        after=struct.unpack("<%dI"%(length//4),candidate[begin:end])
        delta[row["name"]]=sum(a!=b for a,b in zip(before,after))
    ball=joint.exact_ball(candidate,origin,check)
    return candidate,{"proposal_created":candidate!=current,"checkpoint_sha256":new_layout["sha256"],
        "changed_words_by_parameter":delta,"whole_original_sphere":ball,
        "all827123_shared_words_included":True,"new_parameters":0,"trust_radius":radius,
        "F64_direction_l2":float(torch.linalg.vector_norm(d)),"F32_only_after_subspace_update":True,
        "all_nonaudio_and_outside_support_parameters_frozen":True,
        "radial_whole_parameter_projection_performed":False}

def r2_expected_gross(items,family,beta,scale,check):
    cohort,_=restore_compact_residual(items,family,beta,scale,check)
    value={}
    for law in ndu.LAW_NAMES:
        value[law]=sum((sum((t["laws"][law][j]*codec.joint_quality(t["leaves"][j]["quality"])
                               for j in range(7)),F(0)) for t in cohort),F(0))/8
    return value

def r2_probe(current,origin,packets,baseline,family,arm,scale,check,
             audit_sink=None,proposal_sink=None):
    """One bounded preregistered independent probe; no retry or prior replacement."""
    need(family in interface.FAMILIES and arm in joint.ARMS and scale in PRICE_GRID,
         "one fixed R2 family/arm/price")
    before_beta,before,baseline_counts=read_baseline(baseline,current,family,scale,check)
    need(before_beta==0,"R2 first probe starts at the original actual literal-byte anchor")
    original_ball=joint.exact_ball(current,origin,check)
    need(original_ball["inside"],"unchanged original global parameter ball")
    distance=math.sqrt(float(frac(original_ball["squared_distance"])))
    # Inscribed ball only; final exact F32 sphere gate remains mandatory.
    radius=min(float(R2_TRUST),max(0.0,1/8-1/(1<<20)-distance))
    need(radius>0,"strictly positive original-ball inscribed trust radius")
    model=original.from_checkpoint(current,joint.layout_for(current))
    g,A,c,linearization=r2_linearization(model,packets,baseline["items"],family,scale,arm,check)
    direction,dual=r2_projected_dual(g,A,c,radius,check)
    candidate,proposal=r2_apply_audio_direction(model,current,origin,direction,radius,check)
    if proposal_sink is not None:proposal_sink(candidate,proposal)
    report={"schema":R2_SCHEMA,"family":family,"arm":arm,"scale":pair(scale),
        "input_beta":pair(before_beta),"candidate_beta":pair(R2_BETA),"candidate_checkpoint_sha256":codec.digest(candidate),
        "baseline_restored_exact_work":before["exact_work"],"baseline_restored_actor_records":baseline_counts,
        "linearization":linearization,"dual":dual,"proposal":proposal,
        "actual_proxy_model_methods":216,"actual_proxy_codec_decodes":24,"actual_backward_calls":32,
        "conditional_root_rounding_analyses":16,
        "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_parameters":0,
        "actual_candidate_evaluation_completed":False,"accepted":False,
        "next_checkpoint_sha256":codec.digest(current),"next_beta":pair(before_beta),
        "inference_target_free":True,"targets_only_in_training_loss_and_separate_scoring":True,
        "EVAL_used_for_proposal_or_acceptance":False,"zero_beta_numeric_training_claimed":False,
        "first_generation_supported":False,"original_R1_registration_changed":False,
        "whole_actual_F32_and_codec_gates_required":True,"full_media_cold_pending":True,
        "counterfactual_or_proxy_score_is_not_actual_success":True}
    if not proposal["whole_original_sphere"]["inside"]:
        report["status"]="F32_BALL_REJECT"
        return candidate,None,report
    # A finite numerical dual failure is recorded; it does not invent an actual
    # infeasibility theorem or skip the one registered actual candidate check.
    for parameter in model.parameters():parameter.requires_grad_(False)
    evaluation=evaluate_family_train8(model,packets,family,R2_BETA,check,audit_sink)
    after=evaluation["price_family"][PRICE_GRID.index(scale)]["assessment"]
    _,before_hi=joint.objective_interval(before,arm)
    if after["domain_failures"]:
        improvement=None;strict=False
    else:
        after_lo,_=joint.objective_interval(after,arm)
        improvement=after_lo-before_hi;strict=improvement>F(1,1<<32)
    old_gross=r2_expected_gross(baseline["items"],family,before_beta,scale,check)
    new_gross=r2_expected_gross(evaluation["items"],family,R2_BETA,scale,check)
    gross_delta={law:new_gross[law]-old_gross[law] for law in ndu.LAW_NAMES}
    changed=sum(p["changed_integer_coordinates"] for item in evaluation["items"] for p in item["residual_ledger"])
    actual_all_prices_eligible=all(row["assessment"]["eligible"] for row in evaluation["price_family"])
    media_improved=changed>0 and gross_delta[joint.PRIMARY_LAW]>0
    accepted=actual_all_prices_eligible and strict and media_improved
    final,_=model.checkpoint();need(final==candidate,"actual evaluation preserves full candidate bytes")
    bundle=cohort_bundle(candidate,evaluation)
    report.update({"status":"ACCEPT" if accepted else "HOLD","accepted":accepted,
        "next_checkpoint_sha256":codec.digest(candidate if accepted else current),
        "next_beta":pair(R2_BETA if accepted else before_beta),
        "actual_candidate_evaluation_completed":True,"candidate_evaluation":evaluation,
        "actual_all_three_prices_eligible":actual_all_prices_eligible,
        "objective_improvement_lower":None if improvement is None else pair(improvement),
        "strict_objective_margin":pair(F(1,1<<32)),
        "gross_joint_quality_change":{law:pair(v) for law,v in gross_delta.items()},
        "gross_improvement_required_in_this_new_study":True,"strict_gross_margin":["0","1"],
        "actual_changed_integer_coordinate_occurrences":changed,"actual_media_improved":media_improved,
        "baseline_objectives":{a:before["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
        "candidate_objectives":{a:after["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
        "public_history_changes_require_full_actual_repartition":True,
        "additional_gross_attribution_actor_law_reconstructions":48,
        "actual_stopping_fee_change_not_equated_to_media_improvement":True,
        "all_fully_returned_proposals_offered_to_sink":True,"unknown_slots_not_closed":True})
    check()
    return candidate,bundle,report
