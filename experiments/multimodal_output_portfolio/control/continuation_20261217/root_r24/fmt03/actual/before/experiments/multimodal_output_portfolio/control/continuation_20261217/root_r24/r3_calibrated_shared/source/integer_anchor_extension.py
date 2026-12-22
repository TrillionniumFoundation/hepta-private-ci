
# R3 independent integer-value-anchored shared-audio repair.
# All preceding R1/R2 definitions and registrations remain unchanged.
R3_SCHEMA="hepta.r3.integer-anchored-shared-audio-repair.v1"
R3_BETA=F(1,64)
R3_TRUST=F(1,512)
R3_MSE_GUARD=F(1)
R3_COORDINATE_SWEEPS=64
R3_COORDINATE_BISECTIONS=48
R3_LAMBDA_LIMIT=float(1<<20)
R3_INITIAL_SHA256="730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"
R3_EXPANSION_SHA256="ef31c76962e9fb60e2d1c752e510b5aaaefba32aaad3013d6107a529600dd6a0"

def r3_proxy_context(model,packet,item,family,scale,check,counters):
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
    soft_payoffs=[];losses=[raw_loss]
    for n,sigma in enumerate((-1,1)):
        first,value1,loss1=emit_proxy(pre,sigma,roots,1);losses.append(loss1);soft_payoffs.append(value1)
        obs1=joint.tensor_from_hex(item["child_feedback_f32_hex"][n],16)
        h1=interface.control(model,pre,k0,obs1,2,mask,counters,post=True)
        need(words(h1).hex()==item["nodes"][n+1]["state_f32_hex"],"incumbent public feedback state")
        child=q_policy(h1,1,item["nodes"][n+1]);k1=tuple(item["allocations"][n+1])
        second=interface.control(model,h1,k1,obs1,1,mask,counters)
        need(words(second).hex()==item["controls"][n+1]["pre_state_f32_hex"],"incumbent child control")
        for tau in (-1,1):
            _,value2,loss2=emit_proxy(second,tau,first,2)
            losses.append(loss2);soft_payoffs.append(value2)
    exact_counts={}
    node_laws,_=node_laws_three(item["nodes"],check,exact_counts)
    masses=seven_leaf_laws(node_laws)
    need(len(losses)==7 and len(soft_payoffs)==6 and set(masses)==set(ndu.LAW_NAMES),
         "all original seven leaves and three laws")
    actual_phi=[F(codec.q32(codec.joint_quality([frac(v) for v in row])-fees(scale)[DEPTHS[j]]),1<<32)
                for j,row in enumerate(item["leaf_quality"])]
    need(all(0<=v<=1 for v in actual_phi),"complete actual expansion terminal domain")
    terminal=[torch.tensor(float(actual_phi[0]),dtype=torch.float64)]
    terminal.extend(torch.tensor(float(actual_phi[j+1]),dtype=torch.float64)+(value-value.detach())
                    for j,value in enumerate(soft_payoffs))
    groups={}
    for n,klass in enumerate(item["child_classes"]):
        groups.setdefault(klass,[]).extend(range(1+3*n,4+3*n))
    primary=masses[joint.PRIMARY_LAW];objectives={}
    for objective_arm in joint.ARMS:
        values=[terminal[0]];weights=[torch.tensor(float(primary[0]),dtype=torch.float64)]
        for indices in groups.values():
            ws=[torch.tensor(float(primary[j]),dtype=torch.float64) for j in indices]
            values.append(joint.proxy_ce([terminal[j] for j in indices],ws,objective_arm))
            weights.append(torch.tensor(float(sum((primary[j] for j in indices),F(0))),dtype=torch.float64))
        objectives[objective_arm]=joint.proxy_ce(values,weights,objective_arm)
    denominator=16000*65535**2
    integer_sse=[(1-frac(row[2]))*denominator for row in item["leaf_quality"]]
    need(len(integer_sse)==7 and all(v.denominator==1 and v>=0 for v in integer_sse) and
         integer_sse[0]==raw_sse,"actual complete integer PCM qualities match training raw data")
    margins=[];unrounded=[];exact_margins=[];corrections=[]
    for law in ndu.LAW_NAMES:
        value=sum(losses[j]*float(masses[law][j]) for j in range(7))
        proxy=(raw_loss-value)/8000
        actual=(F(raw_sse)-sum((masses[law][j]*integer_sse[j] for j in range(7)),F(0)))/8000
        anchored=torch.tensor(float(actual),dtype=torch.float64)+(proxy-proxy.detach())
        margins.append(anchored);unrounded.append(float(proxy.detach()))
        exact_margins.append(pair(actual));corrections.append(float(actual)-float(proxy.detach()))
    need(all(bool(torch.isfinite(v)) for v in objectives.values()) and
         all(bool(torch.isfinite(v)) for v in margins),"finite value-anchored proposal and both objectives")
    return objectives,margins,{"video_id":item["video_id"],"raw_audio_SSE":raw_sse,
        "objectives":{a:float(v.detach()) for a,v in objectives.items()},
        "actual_terminal_Q32": [pair(v) for v in actual_phi],
        "objective_terminal_values_anchored":True,"objective_law":joint.PRIMARY_LAW,
        "objective_frozen_actual_leaf_masses":[pair(v) for v in primary],
        "native_MSE_proxy_margins_unrounded":unrounded,
        "actual_integer_MSE_margins":exact_margins,"detached_calibration_offsets":corrections,
        "native_MSE_anchored_values":[float(v.detach()) for v in margins],
        "laws":list(ndu.LAW_NAMES),"raw_samples":16000,"damage_support":8000,
        "proxy_actor_law_reconstruction":exact_counts,
        "frozen_incumbent_public_classes":item["child_classes"],
        "actual_integer_or_new_public_history_derivative_claimed":False,
        "conditional_root_rounding_bounds":rounding_bounds}


def r3_linearization(model,packets,items,family,scale,check):
    need(len(packets)==len(items)==8 and tuple(x["video_id"] for x in items)==joint.TRAIN_IDS and
         all(frac(x["beta"])==R3_BETA for x in items),"all actual positive-gate expansion contexts")
    for p in model.parameters():
        p.requires_grad_(False);p.grad=None
    parameters=(model.weights["head2_w"],model.weights["head2_b"])
    for p in parameters:p.requires_grad_(True)
    def vector(grads):
        need(len(grads)==2 and all(g is not None and bool(torch.isfinite(g).all()) for g in grads),
             "finite shared head derivatives")
        w,b=grads
        need(tuple(w.shape)==(16000,16) and tuple(b.shape)==(16000,) and
             int(torch.count_nonzero(w[:4000]))==int(torch.count_nonzero(w[12000:]))==
             int(torch.count_nonzero(b[:4000]))==int(torch.count_nonzero(b[12000:]))==0,
             "unchanged full head layout and outside-support zeros")
        return torch.cat((w[4000:12000].reshape(-1),b[4000:12000])).detach().to(torch.float64)
    joint.COUNTER_STAGE="proxy";counters={}
    gradients={a:torch.zeros(R2_DIM,dtype=torch.float64) for a in joint.ARMS}
    A=torch.empty((24,R2_DIM),dtype=torch.float64);cvalues=[];records=[];row_index=0
    for packet,item in zip(packets,items):
        check();values,margins,record=r3_proxy_context(model,packet,item,family,scale,check,counters)
        for objective_arm in joint.ARMS:
            joint.bump(counters,"backward")
            gradients[objective_arm]+=vector(torch.autograd.grad(values[objective_arm]/8,parameters,
                                           retain_graph=True,create_graph=False))
        for j,margin in enumerate(margins):
            check();joint.bump(counters,"backward")
            A[row_index].copy_(vector(torch.autograd.grad(margin,parameters,retain_graph=j<2,create_graph=False)))
            cvalues.append(float(margin.detach()));row_index+=1
        records.append(record);del values,margins;check()
    c=torch.tensor(cvalues,dtype=torch.float64)
    need(counters=={"initial":8,"policy":24,"pre_flow":24,"post_flow":16,"head":144,
                    "decode":24,"backward":40} and row_index==24 and
         bool(torch.isfinite(A).all()) and bool(torch.isfinite(c).all()) and
         all(bool(torch.isfinite(v).all()) for v in gradients.values()),"bounded equal two-arm derivative work")
    gm,gn=(gradients[a] for a in joint.ARMS)
    nm,nn=(float(torch.linalg.vector_norm(v)) for v in (gm,gn))
    dot=float(torch.dot(gm,gn));cosine=dot/(nm*nn) if nm and nn else None
    orthogonal=float(torch.linalg.vector_norm(gn-gm*(dot/(nm*nm)))) if nm else nn
    return gradients,A,c,{"schema":R3_SCHEMA,"family":family,"scale":pair(scale),
        "calls":counters,"actual_integer_value_anchored":True,
        "integer_codec_derivative_claimed":False,"context_records":records,
        "objectives":{a:sum(r["objectives"][a] for r in records)/8 for a in joint.ARMS},
        "gradient_norms":{a:float(torch.linalg.vector_norm(v)) for a,v in gradients.items()},
        "gradient_dot":dot,"gradient_cosine_estimated":cosine,
        "NDU_component_orthogonal_to_mean_norm_estimated":orthogonal,
        "NDU_orthogonal_fraction_estimated":orthogonal/nn if nn else None,
        "constraint_gradient_l2":[float(v) for v in torch.linalg.vector_norm(A,dim=1)],
        "shared_subspace_words":R2_DIM,"target_visible_only_to_training_loss":True,
        "same_native_point_for_both_objectives":True,"new_encoder_calls":0,"encoder_VJP_calls":0,
        "scope":"Frozen actual feedback/allocation/history, unrounded gradients, exact actual integer-value offsets. New integer branches and feedback are admitted only by whole actual evaluation."}


def r3_coordinate_dual(g,A,c,radius,check):
    """Bounded full-row numerical proposal, not a feasibility proof."""
    need(tuple(A.shape)==(24,R2_DIM) and tuple(g.shape)==(R2_DIM,) and tuple(c.shape)==(24,) and
         math.isfinite(radius) and radius>0 and bool(torch.isfinite(g).all()) and
         bool(torch.isfinite(A).all()) and bool(torch.isfinite(c).all()),"complete finite shared linearization")
    norms=torch.linalg.vector_norm(A,dim=1)
    scale=torch.where(norms==0,torch.ones_like(norms),norms)
    rows=A;rows.div_(scale[:,None])
    guarded=(c-float(R3_MSE_GUARD))/scale
    norm_g=float(torch.linalg.vector_norm(g))
    u=g*(radius/norm_g) if norm_g else torch.zeros_like(g)
    matrix=rows@rows.T;matrix=(matrix+matrix.T)/2
    need(bool(torch.isfinite(matrix).all()) and float(torch.trace(matrix))<=24+2**-36,
         "finite complete normalized Gram")
    G=[[float(v) for v in row] for row in matrix]
    b=[float(v) for v in rows@u];offset=[float(v) for v in guarded]
    uu=float(torch.dot(u,u));lam=[0.0]*24;best=None;journal=[]
    updates=0;derivatives=0;reason="FIXED_SWEEP_CAP";tolerance=2**-36
    def dot(x,y):return sum(a*b for a,b in zip(x,y))
    def state(multipliers):
        gl=[dot(row,multipliers) for row in G]
        n=uu+2*dot(multipliers,b)+dot(multipliers,gl)
        need(math.isfinite(n) and n>=-2**-36*max(1.0,uu),"bounded finite Gram norm estimate")
        n=max(n,0.0);norm=math.sqrt(n)
        shrink=min(1.0,radius/norm) if norm else 1.0
        res=[offset[j]+shrink*(b[j]+gl[j]) for j in range(24)]
        need(all(math.isfinite(v) for v in res),"finite complete affine residuals")
        utility=shrink*(uu+dot(multipliers,b))
        return gl,n,res,utility,shrink
    def record(sweep):
        nonlocal best
        gl,n,res,utility,shrink=state(lam)
        violation=max(0.0,-min(res))
        complementary=max(abs(min(lam[j],res[j])) for j in range(24))
        key=(violation,-utility,sweep)
        if best is None or key<best[0]:best=(key,list(lam),sweep)
        if sweep<0 or sweep%8==7 or sweep==R3_COORDINATE_SWEEPS-1:
            journal.append({"sweep":sweep,"scaled_max_violation":violation,
                "projected_KKT_residual_estimated":complementary,
                "trust_shrink":shrink,"multiplier_max":max(lam)})
        return violation,complementary
    record(-1);completed_sweeps=0
    for sweep in range(R3_COORDINATE_SWEEPS):
        range_stop=False
        for i in range(24):
            if i%8==0:check()
            gl,n,_,_,_=state(lam)
            old=lam[i];diag=G[i][i]
            need(math.isfinite(diag) and diag>=0,"nonnegative reported coordinate diagonal")
            z=b[i]+gl[i]-old*diag
            n0=n-2*old*(b[i]+gl[i])+old*old*diag
            need(math.isfinite(n0) and n0>=-2**-36*max(1.0,n),"bounded coordinate base-norm estimate")
            n0=max(n0,0.0)
            def derivative(value):
                nonlocal derivatives
                derivatives+=1
                ns=n0+2*value*z+value*value*diag
                need(math.isfinite(ns) and ns>=-2**-36*max(1.0,n0),
                     "finite coordinate trust norm")
                nv=math.sqrt(max(ns,0.0))
                shrink=min(1.0,radius/nv) if nv else 1.0
                answer=offset[i]+shrink*(z+value*diag)
                need(math.isfinite(answer),"finite coordinate dual derivative")
                return answer
            if derivative(0.0)>=0:
                lam[i]=0.0
            else:
                hi=min(R3_LAMBDA_LIMIT,max(radius/32,2*old,2**-40))
                value_hi=derivative(hi);doublings=0
                while value_hi<0 and hi<R3_LAMBDA_LIMIT:
                    hi=min(R3_LAMBDA_LIMIT,2*hi);value_hi=derivative(hi);doublings+=1
                    need(doublings<=64,"bounded coordinate bracketing")
                if value_hi<0:
                    lam[i]=hi;reason="FINITE_MULTIPLIER_RANGE_STOP";range_stop=True
                else:
                    lo=0.0
                    for _ in range(R3_COORDINATE_BISECTIONS):
                        mid=(lo+hi)/2
                        if derivative(mid)<0:lo=mid
                        else:hi=mid
                    lam[i]=hi
            updates+=1
            need(math.isfinite(lam[i]) and 0<=lam[i]<=R3_LAMBDA_LIMIT,"finite nonnegative multiplier")
            if range_stop:break
        completed_sweeps=sweep+1
        violation,complementary=record(sweep)
        if range_stop:break
        if violation<=tolerance and complementary<=tolerance:
            reason="ESTIMATED_KKT_TOLERANCE";break
    check()
    multiplier=torch.tensor(best[1],dtype=torch.float64)
    v=u+rows.T@multiplier;nv=float(torch.linalg.vector_norm(v))
    direction=v*(min(1.0,radius/nv) if nv else 1.0)
    norm_d=float(torch.linalg.vector_norm(direction))
    if norm_d>radius:direction=direction*(radius/norm_d)
    scaled=guarded+rows@direction
    physical_guarded=scale*scaled
    physical=physical_guarded+float(R3_MSE_GUARD)
    need(bool(torch.isfinite(direction).all()) and bool(torch.isfinite(physical).all()) and
         float(torch.linalg.vector_norm(direction))<=radius*(1+2**-48),
         "full-dimensional reconstructed direction and all original rows")
    conjugate=.5*nv*nv if nv<=radius else radius*nv-.5*radius*radius
    dual=-conjugate-float(torch.dot(multiplier,guarded))
    primal=.5*float(torch.dot(direction,direction))-float(torch.dot(u,direction))
    feasible=float(scaled.min())>=-tolerance
    return direction,{"schema":R3_SCHEMA,"method":"bounded cyclic coordinate dual, all24 rows",
        "sweep_cap":R3_COORDINATE_SWEEPS,"completed_sweeps":completed_sweeps,
        "coordinate_bisections":R3_COORDINATE_BISECTIONS,"coordinate_updates":updates,
        "coordinate_derivative_evaluations":derivatives,"chosen_sweep":best[2],
        "stop_reason":reason,"iteration_journal":journal,"rows_removed":0,
        "requested_actual_value_guard_MSE":pair(R3_MSE_GUARD),
        "original_actual_value_offsets":[float(v) for v in c],
        "normalized_guarded_offsets":offset,"native_MSE_row_scales":[float(v) for v in scale],
        "normalized_Gram":G,"normalized_objective_cross":b,"normalized_objective_squared_norm":uu,
        "multipliers":[float(v) for v in multiplier],"scaled_guarded_affine_residuals":[float(v) for v in scaled],
        "native_MSE_affine_residuals":[float(v) for v in physical],
        "native_MSE_guarded_affine_residuals":[float(v) for v in physical_guarded],
        "zero_gradient_rows":[j for j in range(24) if float(norms[j])==0],
        "zero_gradient_negative_guarded_offset_rows":[j for j in range(24) if float(norms[j])==0 and float(guarded[j])<0],
        "direction_l2":float(torch.linalg.vector_norm(direction)),"trust_radius":radius,
        "objective_gradient_l2":norm_g,"predicted_objective_gain":float(torch.dot(g,direction)),
        "estimated_primal":primal,"estimated_dual":dual,
        "estimated_gap_if_estimated_feasible":primal-dual if feasible else None,
        "guarded_affine_feasible_estimated":feasible,
        "strict_infeasibility_proved":False,"actual_feasibility_proved":False,
        "scope":"Finite numerical solution of the guarded value-anchored affine trust model only. Final candidate passes or fails independently under the original integer codec, public histories, all96 constraints and sphere."}


def r3_read_point(bundle,expected_sha,family,beta,scale,require_eligible,check):
    need(bundle["schema"]=="hepta.r1.seven-leaf-baseline.v1" and bundle["family"]==family and
         bundle["checkpoint_sha256"]==expected_sha and bundle["context_ids"]==list(joint.TRAIN_IDS) and
         bundle["price_grid"]==[pair(v) for v in PRICE_GRID] and len(bundle["assessment_hashes"])==3 and
         frac(bundle["beta"])==beta,"complete separately bound original or expansion cohort")
    cohort,counts=restore_compact_residual(bundle["items"],family,beta,scale,check)
    result=assessment_residual(cohort,all(x["controls_distinct"] for x in bundle["items"]),beta,scale,check)
    need(codec.digest(joint.canonical(result))==bundle["assessment_hashes"][PRICE_GRID.index(scale)],
         "whole actual point assessment reconstructed exactly")
    if require_eligible:need(result["eligible"] is True,"original admitted comparator remains eligible")
    need(not result["domain_failures"],"expansion is a complete in-domain actual point, not an admitted update")
    return cohort,result,counts


def r3_cohort_attribution(cohort,scale):
    result={}
    for law in ndu.LAW_NAMES:
        gross=F(0);fee=F(0);audio=F(0)
        for t in cohort:
            gross+=sum((t["laws"][law][j]*codec.joint_quality(t["leaves"][j]["quality"])
                        for j in range(7)),F(0))/8
            fee+=sum((t["laws"][law][j]*fees(scale)[DEPTHS[j]] for j in range(7)),F(0))/8
            audio+=sum((t["laws"][law][j]*t["leaves"][j]["quality"][2] for j in range(7)),F(0))/8
        result[law]={"gross":gross,"fee":fee,"audio_quality":audio}
    return result


def r3_public_point_comparison(before_items,after_items):
    need(len(before_items)==len(after_items)==8,"complete actual before/after public comparison")
    totals={"public_history_changes":0,"state_word_changes":0,"policy_word_changes":0,
            "feedback_word_changes":0,"pre_state_word_changes":0,"allocation_changes":0}
    contexts=[]
    def changed(a,b):
        need(type(a) is str and type(b) is str and len(a)==len(b) and len(a)%8==0,
             "same complete native word field")
        return sum(a[i:i+8]!=b[i:i+8] for i in range(0,len(a),8))
    for old,new in zip(before_items,after_items):
        need(old["video_id"]==new["video_id"],"same training public context")
        row={key:0 for key in totals}
        for i in range(3):
            a,b=old["nodes"][i],new["nodes"][i]
            row["public_history_changes"]+=int(a["public_history_sha256"]!=b["public_history_sha256"])
            row["state_word_changes"]+=changed(a["state_f32_hex"],b["state_f32_hex"])
            row["policy_word_changes"]+=changed(a["policy_f32_hex"],b["policy_f32_hex"])
            row["pre_state_word_changes"]+=changed(old["controls"][i]["pre_state_f32_hex"],
                                                    new["controls"][i]["pre_state_f32_hex"])
            row["allocation_changes"]+=int(old["allocations"][i]!=new["allocations"][i])
        for i in range(2):
            row["feedback_word_changes"]+=changed(old["child_feedback_f32_hex"][i],new["child_feedback_f32_hex"][i])
        for key,value in row.items():totals[key]+=value
        contexts.append({"video_id":old["video_id"],**row})
    return {"totals":totals,"contexts":contexts,
            "scope":"Actual pointwise fields only; future state stability is not assumed."}


def r3_probe(expansion,origin,packets,initial_baseline,expansion_cohort,family,arm,check,
             audit_sink=None,proposal_sink=None):
    """One new fixed shared-head repair; failed expansion is not an incumbent."""
    scale=F(1)
    need(family in interface.FAMILIES and arm in joint.ARMS and
         tuple(interface.FAMILIES)==("adaptive_vertex","simultaneous_dyadic16") and
         tuple(joint.ARMS)==("mean","implicit_cubic_q8over9") and
         codec.digest(expansion)==R3_EXPANSION_SHA256 and R3_BETA==R2_BETA,
         "fixed same expansion point, family, primary price and two equal-work arms")
    before_cohort,before,before_counts=r3_read_point(initial_baseline,R3_INITIAL_SHA256,
                                                   family,F(0),scale,True,check)
    expanded_cohort,expanded,expanded_counts=r3_read_point(expansion_cohort,R3_EXPANSION_SHA256,
                                                         family,R3_BETA,scale,False,check)
    ball=joint.exact_ball(expansion,origin,check)
    need(ball["inside"],"actual rejected expansion still lies in original global sphere")
    radius=min(float(R3_TRUST),max(0.0,1/8-1/(1<<20)-math.sqrt(float(frac(ball["squared_distance"])))))
    need(radius>0,"strict original-ball inscribed local radius")
    model=original.from_checkpoint(expansion,joint.layout_for(expansion))
    gradients,A,c,linearization=r3_linearization(model,packets,expansion_cohort["items"],family,scale,check)
    direction,dual=r3_coordinate_dual(gradients[arm],A,c,radius,check)
    predicted={a:float(torch.dot(g,direction)) for a,g in gradients.items()}
    candidate,proposal=r2_apply_audio_direction(model,expansion,origin,direction,radius,check)
    del gradients,A,c,direction
    if proposal_sink is not None:proposal_sink(candidate,proposal)
    report={"schema":R3_SCHEMA,"family":family,"arm":arm,"scale":pair(scale),
        "initial_admitted_checkpoint_sha256":R3_INITIAL_SHA256,"initial_admitted_beta":["0","1"],
        "expansion_checkpoint_sha256":R3_EXPANSION_SHA256,"expansion_beta":pair(R3_BETA),
        "expansion_is_not_an_accepted_incumbent":True,"candidate_beta":pair(R3_BETA),
        "candidate_checkpoint_sha256":codec.digest(candidate),"linearization":linearization,"dual":dual,
        "predicted_objective_gains_at_expansion":predicted,"proposal":proposal,
        "original_point_counts":before_counts,"expansion_point_counts":expanded_counts,
        "original_point_exact_work":before["exact_work"],"expansion_point_exact_work":expanded["exact_work"],
        "actual_proxy_model_methods":216,"actual_proxy_codec_decodes":24,"actual_backward_calls":40,
        "actual_candidate_evaluation_completed":False,"accepted":False,
        "next_checkpoint_sha256":R3_INITIAL_SHA256,"next_beta":["0","1"],
        "next_cohort_on_HOLD":"original actually eligible theta7 beta0 family cohort",
        "inference_target_free":True,"targets_only_in_training_loss_and_separate_scoring":True,
        "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_parameter_words":0,
        "EVAL_used_for_proposal_or_acceptance":False,"old_R1_and_R2_registrations_changed":False,
        "actual_integer_derivative_claimed":False,"first_generation_supported":False,
        "full_media_cold_pending":True,"unknown_slots_not_closed":True}
    if not proposal["whole_original_sphere"]["inside"]:
        report["status"]="F32_BALL_REJECT";return candidate,None,report
    for parameter in model.parameters():parameter.requires_grad_(False)
    evaluation=evaluate_family_train8(model,packets,family,R3_BETA,check,audit_sink)
    after=evaluation["price_family"][0]["assessment"]
    _,before_hi=joint.objective_interval(before,arm)
    if after["domain_failures"]:
        improvement=None;strict=False
    else:
        after_lo,_=joint.objective_interval(after,arm)
        improvement=after_lo-before_hi;strict=improvement>F(1,1<<32)
    actual_cohort,new_counts=restore_compact_residual(evaluation["items"],family,R3_BETA,scale,check)
    old_attr=r3_cohort_attribution(before_cohort,scale)
    expansion_attr=r3_cohort_attribution(expanded_cohort,scale)
    new_attr=r3_cohort_attribution(actual_cohort,scale)
    gross={law:new_attr[law]["gross"]-old_attr[law]["gross"] for law in ndu.LAW_NAMES}
    changed=sum(p["changed_integer_coordinates"] for item in evaluation["items"] for p in item["residual_ledger"])
    all_eligible=all(row["assessment"]["eligible"] for row in evaluation["price_family"])
    media_improved=changed>0 and gross[joint.PRIMARY_LAW]>0
    accepted=all_eligible and strict and media_improved
    final,_=model.checkpoint();need(final==candidate,"whole candidate preserved by actual evaluation")
    bundle=cohort_bundle(candidate,evaluation)
    def convert(value):return {law:{key:pair(v) for key,v in row.items()} for law,row in value.items()}
    deltas={law:{key:pair(new_attr[law][key]-old_attr[law][key]) for key in ("gross","fee","audio_quality")}
            for law in ndu.LAW_NAMES}
    expansion_deltas={law:{key:pair(new_attr[law][key]-expansion_attr[law][key]) for key in ("gross","fee","audio_quality")}
                      for law in ndu.LAW_NAMES}
    report.update({"status":"ACCEPT" if accepted else "HOLD","accepted":accepted,
        "next_checkpoint_sha256":codec.digest(candidate) if accepted else R3_INITIAL_SHA256,
        "next_beta":pair(R3_BETA) if accepted else ["0","1"],
        "actual_candidate_evaluation_completed":True,"candidate_evaluation":evaluation,
        "actual_all_three_prices_eligible":all_eligible,
        "objective_improvement_lower":None if improvement is None else pair(improvement),
        "strict_objective_margin":pair(F(1,1<<32)),"gross_joint_quality_change":{law:pair(v) for law,v in gross.items()},
        "strict_gross_margin":["0","1"],"actual_changed_integer_coordinate_occurrences":changed,
        "actual_media_improved":media_improved,"original_attribution":convert(old_attr),
        "expansion_attribution":convert(expansion_attr),"candidate_attribution":convert(new_attr),
        "actual_changes_from_original":deltas,"actual_changes_from_rejected_expansion":expansion_deltas,
        "attribution_price":pair(scale),"other_registered_fee_scales_are_linear":True,
        "baseline_objectives":{a:before["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
        "expansion_objectives":{a:expanded["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
        "candidate_objectives":{a:after["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
        "public_field_comparison":r3_public_point_comparison(expansion_cohort["items"],evaluation["items"]),
        "additional_attribution_actor_records":new_counts,
        "gross_media_gain_not_equated_to_fee_or_public_partition_gain":True,
        "all_fully_returned_proposals_offered_to_sink":True})
    check();return candidate,bundle,report
