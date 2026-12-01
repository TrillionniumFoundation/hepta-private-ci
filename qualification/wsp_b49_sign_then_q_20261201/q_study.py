"""One Q147 synthesis for the already fixed eligible B49, old128 only."""
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
import copy, gzip, hashlib, json, math, os, sys, time, traceback, types, zipfile
import numpy as np
from scipy import sparse
from scipy.optimize import linprog

TAU, EPSILON, PE = F(1,2**20), F(1,2**30), F(1,2**41)


def main(root):
    start, wall = time.process_time(), time.monotonic()
    output=root/"result"; output.mkdir(exist_ok=False)
    protocol=json.loads((root/"PROTOCOL.json").read_text())
    parent=root.parent
    source=(parent/"study.py").read_bytes()
    assert hashlib.sha256(source).hexdigest()==protocol["dependencies"]["frozen_B_definitions_sha256"]
    mod=types.ModuleType("checked_B_definitions")
    exec(compile(source,str(parent/"study.py"),"exec"),mod.__dict__)
    sha,write,values,lower_float,solve_exact = [getattr(mod,n) for n in
        ("sha","write","values","lower_float","solve_exact")]
    counters={"primary_LPs":0,"phaseI_LPs":0}
    state="source_admission"
    final=None

    def budget():
        if time.process_time()-start > protocol["resources"]["self_cpu_seconds"]:
            raise TimeoutError("frozen total CPU bound")
        if time.monotonic()-wall > protocol["resources"]["wall_seconds"]:
            raise TimeoutError("frozen total wall bound")

    def summarize(sol,cpu,kind):
        return {"kind":kind,"status":int(sol.status),"success":bool(sol.success),
            "message":str(sol.message),"iterations":int(sol.nit),
            "objective":None if sol.fun is None else float(sol.fun),"cpu_seconds":cpu}

    def weighted_norm_witness(A,b,raw_b,rates,original_q,remaining,dual):
        support=np.flatnonzero(dual>0)
        if not len(support): return {"available":False}
        n=[F(0) for _ in range(147)]
        bound=F(0); relaxed=F(0)
        weights=[]
        for k,i in enumerate(support):
            if k%16==0: budget()
            lam=F(float(dual[i]));weights.append(lam)
            for j,v in zip(A.indices[A.indptr[i]:A.indptr[i+1]],A.data[A.indptr[i]:A.indptr[i+1]]):
                n[int(j)]+=lam*F(float(v))
            bound+=lam*F(float(b[i]))
            relaxed+=lam*(F(float(raw_b[i]))+int(rates[i])*EPSILON)
        old=sum((v*F(float(q)) for v,q in zip(n,original_q)),F(0))
        n2=sum((v*v for v in n),F(0));gap=old-bound;relaxed_gap=old-relaxed
        return {"available":True,"support":[int(i) for i in support],"lambda":[str(v) for v in weights],
            "weighted_normal":[str(v) for v in n],"normal_squared":str(n2),
            "remaining_radius_squared":str(remaining),"construction_separation":str(gap),
            "roundoff_relaxed_separation":str(relaxed_gap),
            "construction_ball_excluded":gap>0 and gap*gap>remaining*n2,
            "actual_action_family_ball_excluded":relaxed_gap>0 and relaxed_gap*relaxed_gap>remaining*n2}

    def exact_phaseI(A,b,raw_b,rates,desc,options):
        budget(); before=time.process_time()
        matrix=sparse.hstack((A,-np.ones((len(b),1))),format="csr")
        counters["phaseI_LPs"]+=1
        sol=linprog(np.r_[np.zeros(147),1.],A_ub=matrix,b_ub=b,
            bounds=[(None,None)]*147+[(0,None)],method="highs-ds",options=options)
        row=summarize(sol,time.process_time()-before,"single_uniform_slack_certificate_only")
        row["model_candidate_generated"]=False;row["exact_Farkas_verified"]=False
        if sol.success and sol.fun>0:
            try:
                support=np.flatnonzero(-sol.ineqlin.marginals>0)
                assert 0<len(support)<=148
                selected=A[support].toarray()
                weights=solve_exact(np.vstack((selected.T,np.ones(len(support)))),[0]*147+[1],budget)
                assert all(w>=0 for w in weights) and sum(weights,F(0))==1
                normal=[sum((w*F(float(v)) for w,v in zip(weights,selected[:,j])),F(0)) for j in range(147)]
                assert all(x==0 for x in normal)
                construction=sum((w*F(float(b[i])) for w,i in zip(weights,support)),F(0))
                no_margin=sum((w*F(float(raw_b[i])) for w,i in zip(weights,support)),F(0))
                relaxed=sum((w*(F(float(raw_b[i]))+int(rates[i])*EPSILON) for w,i in zip(weights,support)),F(0))
                assert construction<0
                residuals={"construction":str(construction),"margin_free_fixed_terminal":str(no_margin),
                    "actual_argmax_roundoff_relaxed":str(relaxed)}
                cert={"schema":"hepta-fixed-B-Q147-exact-Farkas-v1","lambda_sum":"1",
                    "weighted_normal_exact":["0"]*147,
                    "support":[{"row":int(i),"descriptor":[int(x) for x in desc[i]],"lambda":str(w),
                        "bound_hex":float(b[i]).hex(),"raw_bound_hex":float(raw_b[i]).hex(),"roundoff_units":int(rates[i])}
                        for w,i in zip(weights,support)],
                    "residuals":residuals,
                    "strict_negative":{k:F(v)<0 for k,v in residuals.items()},
                    "scope":"Fixed B and prescribed policy on the old finite graph. Actual-action exclusion uses the original remaining norm and fixed forward contract."}
                write(output/"FARKAS_CERTIFICATE.private.json",cert)
                np.savez_compressed(output/"PHASE_I.private.npz",support=support,numeric_lambda=-sol.ineqlin.marginals[support],solution=sol.x)
                row.update(exact_Farkas_verified=True,support=len(support),residuals={k:float(F(v)) for k,v in residuals.items()},
                    strict_negative=cert["strict_negative"],certificate_sha256=sha((output/"FARKAS_CERTIFICATE.private.json").read_bytes()))
            except Exception:
                row["exact_reconstruction_error"]=traceback.format_exc()
        write(output/"PHASE_I_RESULT.json",row)
        return row

    try:
        assert np.__version__=="2.3.5"
        B_protocol=(parent/"PROTOCOL.json").read_bytes()
        assert sha(B_protocol)==protocol["B_stage"]["protocol_sha256"]
        verified=(parent/"independent_b_v1/RESULT.json").read_bytes()
        assert sha(verified)==protocol["B_stage"]["independent_result_sha256"]
        verification=json.loads(verified)
        assert verification["status"]=="INDEPENDENT_B_READBACK_AND_RECURSIVE_VALUES_PASS"
        family=protocol["B_stage"]["eligible_family"]
        assert verification["families"][family]["eligible_for_frozen_continuation_preserving_Q_family"]
        assert verification["families"]["DEADLINE_CORRECT"]["incompatible_original_terminal_states"]==25
        source_input=json.loads((parent/"INPUT_PROVENANCE.private.json").read_text())
        B_spec=json.loads(B_protocol)
        original=Path(source_input["source_root"])
        for name,pin in B_spec["input_pins"]["source_pins"].items():
            raw=(original/name).read_bytes()
            assert len(raw)==pin["bytes"] and sha(raw)==pin["sha256"]
        sys.path.insert(0,str(original/"authenticated_v1/044/outer/source/reference"))
        import data_contract as dc
        import own_context
        import value_graph as vg
        semantic=original/"authenticated_v1/044/outer/source/semantic"
        ctx=own_context.load({n:dc.pin(semantic/(n+".py")) for n in
            ("checked_replay","legacy_task","joint_task","joint_deploy","run_head_edit","planning")})
        archive_raw=Path(source_input["archive_path"]).read_bytes()
        assert sha(archive_raw)==protocol["domain"]["archive_sha256"]
        B_packed=(parent/"result"/family/"PROPOSED_B49.MODEL.json.gz").read_bytes()
        assert sha(B_packed)==protocol["B_stage"]["eligible_checkpoint_sha256"]
        B_model=json.loads(gzip.decompress(B_packed))
        with zipfile.ZipFile(BytesIO(archive_raw)) as archive:
            keep_packed=archive.read("repair/candidates/KEEP.MODEL.json.gz")
            assert sha(keep_packed)==B_spec["input_pins"]["checkpoint_gzip_sha256"]
            model=json.loads(gzip.decompress(keep_packed))
            old=np.c_[np.asarray(model["network"]["w2"]),model["network"]["b2"]]
            B_head=np.c_[np.asarray(B_model["network"]["w2"]),B_model["network"]["b2"]]
            restored=copy.deepcopy(B_model)
            restored["network"]["w2"][3]=model["network"]["w2"][3]
            restored["network"]["b2"][3]=model["network"]["b2"][3]
            assert restored==model and B_head[:3].tobytes()==old[:3].tobytes()
            radius2=sum((F(float(x))**2 for x in old[:3].flat),F(0))/4
            B_delta2=sum(((F(float(a))-F(float(b)))**2 for a,b in zip(B_head[3],old[3])),F(0))
            remaining=radius2-B_delta2
            assert remaining>0 and radius2<1
            gamma=F(100,2**53-100)
            error_bound=gamma*(max(sum(abs(F(float(x))) for x in r) for r in old[:3])+49)+100*(1+gamma)*F(1,2**1074)
            assert error_bound<EPSILON
            policy=ctx.NumpyPolicy(model)
            observations=[json.loads(x) for x in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            Hs=[];masks=[];desireds=[];terminals=[];oldscore=[];oldactions=[]
            contexts=[];oldvalues=[];idealmetrics=[];offset=0
            state="reconstruct_and_freeze_desired_policy"
            slopes={0:(F(0),F(0)),4:(F(-2),F(1)),5:(F(2),F(-1))}
            for ordinal,obs in enumerate(observations):
                budget()
                assert obs["ordinal"]==ordinal
                prefix=f"repair/confirmation/world_{ordinal:03}/"
                raw=gzip.decompress(archive.read(prefix+"graph.private.json.gz"));assert sha(raw)==obs["graph_sha256"]
                g=json.loads(raw)
                with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")),allow_pickle=False) as ar:
                    H0=ar["hidden"].copy();S0=ar["KEEP_scores"].copy();a0=ar["KEEP_actions"].copy()
                X,_=vg.semantic_inputs(ctx,g["public"],policy,g["states"],budget)
                H=vg.strict_hidden(model,X);assert H.tobytes()==H0.tobytes() and np.max(np.abs(H))<=1
                S,_,_=vg.strict_scores(old,H);assert S.tobytes()==S0.tobytes()
                mask=np.asarray(g["masks"],dtype=bool)
                assert np.array_equal(np.where(mask,S,-np.inf).argmax(1),a0)
                B_scores,_,_=vg.strict_scores(B_head,H)
                with np.load(parent/"result"/family/f"world_{ordinal:03}.B_only.private.npz",allow_pickle=False) as ba:
                    assert B_scores[:,4:6].tobytes()==ba["terminal_scores"].tobytes()
                t=np.asarray([0,4,5])[np.where(mask[:,[0,4,5]],B_scores[:,[0,4,5]],-np.inf).argmax(1)]
                desired=np.where(np.isin(a0,[1,2,3]),a0,t)
                for i in np.flatnonzero(np.isin(a0,[0,4,5]) & (desired!=a0)):
                    newa,olda=int(desired[i]),int(a0[i])
                    aa,bb=slopes[newa][0]-slopes[olda][0],slopes[newa][1]-slopes[olda][1]
                    lo,hi=F(float(X[i,83]))-PE,F(float(X[i,83]))+PE
                    assert aa*(lo if aa>=0 else hi)+bb>0
                basev=values(g,a0);ideal=values(g,desired)
                assert all(n>=b for n,b in zip(ideal,basev))
                gain=ideal[g["initial"]]-basev[g["initial"]]
                if ordinal==80:assert g["initial"]==0 and offset==37424 and desired[0]==5 and gain>0
                idealmetrics.append({"ordinal":ordinal,"domain":obs["domain"],"states":len(H),
                    "root_gain_exact":str(gain),"root_gain":float(gain),
                    "changed_actions":int(np.sum(desired!=a0)),"strictly_improved_states":sum(n>b for n,b in zip(ideal,basev))})
                contexts.append({"ordinal":ordinal,"domain":obs["domain"],"start":offset,"end":offset+len(H)})
                Hs.append(H);masks.append(mask);desireds.append(desired);terminals.append(B_scores[:,[0,4,5]])
                oldscore.append(S);oldactions.append(a0);oldvalues.append(basev);offset+=len(H)
            assert len(observations)==128 and offset==59256
            H=np.concatenate(Hs);mask=np.concatenate(masks);desired=np.concatenate(desireds)
            terminal=np.concatenate(terminals);baseline_scores=np.concatenate(oldscore);a0=np.concatenate(oldactions)
            del Hs,masks,desireds,terminals,oldscore,oldactions
            tmax=np.where(mask[:,[0,4,5]],terminal,-np.inf).max(1)
            write(output/"IDEAL_POLICY_PER_WORLD.private.json",idealmetrics)
            write(output/"CONTEXTS.private.json",contexts)
            np.savez_compressed(output/"FIXED_POLICY.private.npz",desired=desired,original_actions=a0,terminal_scores=terminal)
            blocks=[];bounds=[];raw_bounds=[];descs=[];rates=[]
            def add_rows(ids,kind,selected,competitor):
                if not len(ids):return
                hh=sparse.csr_matrix(H[ids]);zero=sparse.csr_matrix((len(ids),49))
                columns=[zero,zero,zero]
                if kind==0:
                    columns[competitor-1]=hh;raw_b=tmax[ids]
                elif kind==1:
                    columns[selected-1]=-hh;raw_b=-tmax[ids]
                else:
                    columns[selected-1]=-hh;columns[competitor-1]=hh;raw_b=np.zeros(len(ids))
                block=sparse.hstack(columns,format="csr")
                blocks.append(block);raw_bounds.append(raw_b.copy())
                bounds.append(np.asarray([lower_float(F(float(v))-TAU) for v in raw_b]))
                descs.append(np.c_[ids,np.full(len(ids),kind),np.full(len(ids),selected),np.full(len(ids),competitor)])
                rates.append(np.full(len(ids),2 if kind==2 else 1,dtype=np.int8))
            for q in (1,2,3):
                ids=np.flatnonzero(np.isin(desired,[0,4,5]) & mask[:,q]);add_rows(ids,0,-1,q)
            for selected in (1,2,3):
                ids=np.flatnonzero(desired==selected);add_rows(ids,1,selected,-1)
                for competitor in (1,2,3):
                    if competitor!=selected:
                        ids=np.flatnonzero((desired==selected)&mask[:,competitor]);add_rows(ids,2,selected,competitor)
            A=sparse.vstack(blocks,format="csr");b=np.concatenate(bounds);raw_b=np.concatenate(raw_bounds)
            desc=np.concatenate(descs).astype(np.int64);rate=np.concatenate(rates)
            del blocks,bounds,raw_bounds,descs,rates
            assert len(b)<=protocol["resources"]["constraint_rows_max"] and A.nnz<=protocol["resources"]["constraint_nonzero_max"]
            sparse.save_npz(output/"CONSTRAINT_MATRIX.private.npz",A)
            np.savez_compressed(output/"CONSTRAINT_META.private.npz",bounds=b,margin_free_bounds=raw_b,
                descriptors=desc,roundoff_units=rate,original_Q147=old[:3].reshape(-1))
            prep={"states":59256,"worlds":128,"constraint_rows":len(b),"nonzero_coefficients":A.nnz,
                "fixed_B_sha256":sha(B_packed),"B_squared_update":str(B_delta2),"remaining_Q_radius_squared":str(remaining),
                "joint_radius_squared":str(radius2),"logit_roundoff_bound":str(error_bound),
                "ideal_all_state_noninferiority":True,"ideal_mean_root_gain_exact":str(sum((F(x["root_gain_exact"]) for x in idealmetrics),F(0))/128),
                "ideal_changed_actions":sum(x["changed_actions"] for x in idealmetrics)}
            write(output/"PREPARATION.json",prep);print(json.dumps({"preparation":prep}),flush=True)
            budget();state="single_Q147_proposal"
            eye=sparse.eye(147,format="csr")
            matrix=sparse.vstack((sparse.hstack((A,sparse.csr_matrix((len(b),147))),format="csr"),
                sparse.hstack((eye,-eye),format="csr"),sparse.hstack((-eye,-eye),format="csr")),format="csr")
            q0=old[:3].reshape(-1);rhs=np.r_[b,q0,-q0]
            options={"primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9,"time_limit":120.}
            before=time.process_time();counters["primary_LPs"]+=1
            proposal=linprog(np.r_[np.zeros(147),np.ones(147)],A_ub=matrix,b_ub=rhs,
                bounds=[(None,None)]*147+[(0,None)]*147,method="highs-ds",options=options)
            summary=summarize(proposal,time.process_time()-before,"single_minimum_L1_Q147")
            write(output/"PRIMARY_SOLVER_RESULT.json",summary)
            final={"status":"COMPLETE_FIXED_B_Q147_COMPILER","primary":summary,"candidate_qualified":False,
                "production_adoption":False,"new512_used":False,"new_worlds":0}
            if proposal.x is not None and len(proposal.x)==294 and np.isfinite(proposal.x).all():
                state="serialized_actual_checkpoint_evaluation"
                head=B_head.copy();head[:3]=proposal.x[:147].reshape(3,49)
                candidate=copy.deepcopy(B_model)
                candidate["network"]["w2"][:3]=head[:3,:48].tolist()
                candidate["network"]["b2"][:3]=head[:3,48].tolist()
                raw=(json.dumps(candidate,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
                packed=gzip.compress(raw,mtime=0)
                with (output/"PROPOSED_JOINT.MODEL.json.gz").open("xb") as f:f.write(packed);f.flush();os.fsync(f.fileno())
                candidate=json.loads(gzip.decompress((output/"PROPOSED_JOINT.MODEL.json.gz").read_bytes()))
                patched=np.c_[np.asarray(candidate["network"]["w2"]),candidate["network"]["b2"]]
                assert patched[3].tobytes()==B_head[3].tobytes()
                reverted=copy.deepcopy(candidate)
                reverted["network"]["w2"][:3]=B_model["network"]["w2"][:3]
                reverted["network"]["b2"][:3]=B_model["network"]["b2"][:3]
                assert reverted==B_model
                d2=sum(((F(float(a))-F(float(b0)))**2 for a,b0 in zip(patched.flat,old.flat)),F(0))
                metrics=[];action_mismatch=0;worse=0;baseline_gains=[]
                candidate_policy=ctx.NumpyPolicy(candidate)
                for context,obs in zip(contexts,observations):
                    budget();lo,hi=context["start"],context["end"]
                    prefix=f"repair/confirmation/world_{context['ordinal']:03}/"
                    g=json.loads(gzip.decompress(archive.read(prefix+"graph.private.json.gz")))
                    X,_=vg.semantic_inputs(ctx,g["public"],candidate_policy,g["states"],budget)
                    reconstructed=vg.strict_hidden(candidate,X);assert reconstructed.tobytes()==H[lo:hi].tobytes()
                    scores,_,_=vg.strict_scores(patched,reconstructed)
                    assert scores[:,[0,4,5]].tobytes()==terminal[lo:hi].tobytes()
                    actual=np.where(mask[lo:hi],scores,-np.inf).argmax(1)
                    vv=values(g,actual);bb=oldvalues[context["ordinal"]]
                    gain=vv[g["initial"]]-bb[g["initial"]]
                    mismatch=int(np.sum(actual!=desired[lo:hi]));negative=sum(n<b0 for n,b0 in zip(vv,bb))
                    action_mismatch+=mismatch;worse+=negative;baseline_gains.append(gain)
                    first=next((i for i,(n,b0) in enumerate(zip(vv,bb)) if n<b0),None)
                    metrics.append({"ordinal":context["ordinal"],"domain":context["domain"],"root_gain_exact":str(gain),
                        "root_gain":float(gain),"action_mismatch":mismatch,"worse_value_states":negative,
                        "first_negative_state":first,"first_negative_delta_exact":None if first is None else str(vv[first]-bb[first])})
                    np.savez_compressed(output/f"world_{context['ordinal']:03}.candidate.private.npz",
                        scores=scores,actions=actual,values=np.asarray([float(v) for v in vv]))
                mean=sum(baseline_gains,F(0))/128
                gate=d2<=radius2 and action_mismatch==0 and worse==0 and mean>0
                write(output/"ACTUAL_PER_WORLD.private.json",metrics)
                stats={}
                for domain in ("IID","OOD"):
                    subset=[x for x in metrics if x["domain"]==domain];gs=[F(x["root_gain_exact"]) for x in subset]
                    stats[domain]={"mean_gain":float(sum(gs,F(0))/64),"mean_gain_exact":str(sum(gs,F(0))/64),
                        "wins":sum(g>0 for g in gs),"ties":sum(g==0 for g in gs),"losses":sum(g<0 for g in gs),
                        "minimum_gain":float(min(gs)),"worse_value_states":sum(x["worse_value_states"] for x in subset)}
                np.savez_compressed(output/"PRIMARY_SOLUTION.private.npz",solution=proposal.x,
                    inequality_marginals=np.asarray([]) if proposal.ineqlin.marginals is None else proposal.ineqlin.marginals)
                final.update(candidate_qualified=gate,candidate_sha256=sha(packed),candidate_bytes=len(packed),
                    exact_joint_squared_update=str(d2),joint_norm=math.sqrt(float(d2)),norm_gate=d2<=radius2,
                    all_frozen_terminal_score_words_preserved=True,desired_action_mismatches=action_mismatch,
                    worse_value_states=worse,all_state_noninferiority=worse==0,
                    mean_root_gain_exact=str(mean),actual=stats,
                    numeric_maximum_constraint_violation=float(np.max(matrix@proposal.x-rhs)))
                write(output/"ACTUAL_CANDIDATE_RESULT.json",final)
                if proposal.ineqlin.marginals is not None:
                    witness=weighted_norm_witness(A,b,raw_b,rate,q0,remaining,np.maximum(0.,-proposal.ineqlin.marginals[:len(b)]))
                    write(output/"EXACT_RADIUS_WITNESS.private.json",witness)
                    final["exact_radius_witness"]={k:witness[k] for k in ("available","construction_ball_excluded","actual_action_family_ball_excluded") if k in witness}
                    if witness.get("actual_action_family_ball_excluded"):assert not gate
            if proposal.status==2:
                state="single_phaseI_exact_certificate"
                final["phaseI"]=exact_phaseI(A,b,raw_b,rate,desc,options)
            final.update(counters=counters,source_protocol_sha256=sha((root/"PROTOCOL.json").read_bytes()),
                cpu_seconds=time.process_time()-start,wall_seconds=time.monotonic()-wall,
                scope=protocol["scope"],preparation=prep)
    except BaseException:
        final={"status":"FAILED_OR_INCOMPLETE_PREFIX_PRESERVED","phase":state,"counters":counters,
            "error":traceback.format_exc(),"new512_used":False,"new_worlds":0,"no_global_infeasibility_claim":True,
            "production_adoption":False,"cpu_seconds":time.process_time()-start,"wall_seconds":time.monotonic()-wall}
    finally:
        write(output/"RESULT.json",final)
        manifest={str(p.relative_to(output)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
            for p in sorted(output.rglob("*")) if p.is_file()}
        write(output/"MANIFEST.json",manifest);print(json.dumps(final),flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]))
