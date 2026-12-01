"""Bounded eight-state safe-action Q compiler, with an exact outer-relaxation gate."""
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
import copy,gzip,hashlib,json,math,os,sys,time,traceback,types,zipfile
import numpy as np
from scipy import sparse
from scipy.optimize import linprog

EPS, MARGIN=F(1,2**30),F(1,2**20)


def main(root):
    start,wall=time.process_time(),time.monotonic()
    out=root/"result";out.mkdir(exist_ok=False);parent=root.parent
    protocol=json.loads((root/"PROTOCOL.json").read_text())
    raw=(parent/"study.py").read_bytes()
    assert hashlib.sha256(raw).hexdigest()==protocol["inputs"]["original_B_definition_sha256"]
    helper=types.ModuleType("frozen_fraction_definitions")
    exec(compile(raw,str(parent/"study.py"),"exec"),helper.__dict__)
    sha,write,values,lower_float,solve_exact=[getattr(helper,n) for n in ("sha","write","values","lower_float","solve_exact")]
    counters={"nodes":0,"primary_LPs":0,"root_phaseI_LPs":0,"reused_original_certificate_leaves":0,
        "numeric_unproven_subtrees":0,"exact_radius_prunes":0,"full_candidate_checks":0,"preview_rows":0}
    journal=[];final=None;state="admission"

    def budget():
        if time.process_time()-start>300 or time.monotonic()-wall>1500:raise TimeoutError("frozen total search budget")

    def solution_summary(sol,cpu):
        return {"status":int(sol.status),"success":bool(sol.success),"message":str(sol.message),
            "objective":None if sol.fun is None else float(sol.fun),"iterations":int(sol.nit),"cpu_seconds":cpu}

    try:
        assert np.__version__=="2.3.5"
        qroot=parent/"q_stage_v1/result";droot=parent/"wait50_actions_v1/result"
        for path,key in ((qroot/"RESULT.json","original_Q_result_sha256"),
            (parent/"q_stage_v1/independent_q_v1/RESULT.json","original_Q_verified_sha256"),
            (droot/"ALL50_ACTIONS.private.json","all50_actions_sha256"),
            (droot/"DIAGNOSTIC_PRIORITY.private.json","priority_sha256"),
            (qroot/"FARKAS_CERTIFICATE.private.json","original_certificate_sha256")):
            assert sha(path.read_bytes())==protocol["inputs"][key]
        records=json.loads((droot/"ALL50_ACTIONS.private.json").read_text())
        ranked=sorted((r for r in records if r["reserve_alternatives"]),key=lambda r:(-F(r["lambda_exact"]),r["global_state"]))
        priority=json.loads((droot/"DIAGNOSTIC_PRIORITY.private.json").read_text())
        assert [r["global_state"] for r in ranked]==[r["global_state"] for r in priority]
        selected=ranked[:8];assert len(selected)==8 and not any(r["designated_world80_state0"] for r in selected)
        choices=[[r["current_target"]]+sorted(r["reserve_alternatives"]) for r in selected]
        assert [len(c) for c in choices]==[2]*7+[3]
        assert math.prod(map(len,choices))==384
        assert sum(math.prod(len(c) for c in choices[:d]) for d in range(9))==639
        for r,cs in zip(selected,choices):
            for a in cs[1:]:
                row=r["all_legal_actions"][a]
                assert row["legal"] and row["argmax_possible_at_this_state_ignoring_joint_norm"]
                assert F(row["advantage_exact"])>=MARGIN
        selected_ids=np.asarray([r["global_state"] for r in selected],dtype=np.int64)
        qmanifest=json.loads((qroot/"MANIFEST.json").read_text())
        for name in ("CONSTRAINT_MATRIX.private.npz","CONSTRAINT_META.private.npz","FIXED_POLICY.private.npz","CONTEXTS.private.json"):
            b=(qroot/name).read_bytes();pin=qmanifest[name];assert len(b)==pin["bytes"] and sha(b)==pin["sha256"]
        original_A=sparse.load_npz(qroot/"CONSTRAINT_MATRIX.private.npz").tocsr()
        meta=np.load(qroot/"CONSTRAINT_META.private.npz",allow_pickle=False)
        original_b,original_raw,original_desc,original_rate=[meta[n] for n in ("bounds","margin_free_bounds","descriptors","roundoff_units")]
        fixed=np.load(qroot/"FIXED_POLICY.private.npz",allow_pickle=False)
        desired=fixed["desired"].copy();all_terminal=fixed["terminal_scores"].copy()
        contexts=json.loads((qroot/"CONTEXTS.private.json").read_text())
        keep_rows=np.flatnonzero(~np.isin(original_desc[:,0],selected_ids))
        A0=original_A[keep_rows];b0=original_b[keep_rows];raw0=original_raw[keep_rows];rate0=original_rate[keep_rows]
        desc0=original_desc[keep_rows]
        np.savez_compressed(out/"ROOT_SUBSET.private.npz",original_rows=keep_rows,selected_global_states=selected_ids)
        write(out/"SELECTED_ACTIONS.private.json",[{"global_state":r["global_state"],"ordinal":r["ordinal"],"state":r["state"],
            "lambda_exact":r["lambda_exact"],"choices":cs,"old_action":r["old_action"],
            "current_target":r["current_target"],"reserve_advantages":{str(a):r["all_legal_actions"][a]["advantage_exact"] for a in cs[1:]}}
            for r,cs in zip(selected,choices)])
        source_input=json.loads((parent/"INPUT_PROVENANCE.private.json").read_text())
        original=Path(source_input["source_root"])
        for name,pin in source_input["source_pins"].items():
            raw=(original/name).read_bytes();assert len(raw)==pin["bytes"] and sha(raw)==pin["sha256"]
        archive_bytes=Path(source_input["archive_path"]).read_bytes()
        assert sha(archive_bytes)==protocol["inputs"]["original128_archive_sha256"]
        Bpacked=(parent/"result/ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz").read_bytes()
        assert sha(Bpacked)==protocol["inputs"]["fixed_B_sha256"]
        Bmodel=json.loads(gzip.decompress(Bpacked))
        with zipfile.ZipFile(BytesIO(archive_bytes)) as archive:
            model=json.loads(gzip.decompress(archive.read("repair/candidates/KEEP.MODEL.json.gz")))
            old=np.c_[np.asarray(model["network"]["w2"]),model["network"]["b2"]]
            Bhead=np.c_[np.asarray(Bmodel["network"]["w2"]),Bmodel["network"]["b2"]]
            reverted=copy.deepcopy(Bmodel);reverted["network"]["w2"][3]=model["network"]["w2"][3];reverted["network"]["b2"][3]=model["network"]["b2"][3]
            assert reverted==model and old[:3].tobytes()==Bhead[:3].tobytes()
            q0=old[:3].reshape(-1)
            R2=sum((F(float(x))**2 for x in q0),F(0))/4
            Bd2=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(Bhead[3],old[3])),F(0))
            remaining=R2-Bd2;assert remaining>0 and R2<1
            gamma=F(100,2**53-100)
            error=gamma*(sum(abs(F(float(x))) for x in q0)+147)+100*(1+gamma)*F(1,2**1074)
            assert error<EPS
            obs=[json.loads(x) for x in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            H8=[];masks8=[];t8=[]
            for r in selected:
                prefix=f"repair/confirmation/world_{r['ordinal']:03}/"
                raw=gzip.decompress(archive.read(prefix+"graph.private.json.gz"));assert sha(raw)==obs[r["ordinal"]]["graph_sha256"]
                g=json.loads(raw)
                with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")),allow_pickle=False) as ar:
                    H=ar["hidden"];assert sha(H.tobytes())==obs[r["ordinal"]]["hidden_sha256"]
                    H8.append(H[r["state"]].copy())
                masks8.append(g["masks"][r["state"]])
                t8.append(all_terminal[r["global_state"]].copy())
            H8=np.asarray(H8);masks8=np.asarray(masks8,dtype=bool);t8=np.asarray(t8)
            assert (np.abs(H8)<=1).all()
            region={}
            for pos,cs in enumerate(choices):
                T=float(np.where(masks8[pos,[0,4,5]],t8[pos],-np.inf).max())
                winner=int(np.asarray([0,4,5])[np.where(masks8[pos,[0,4,5]],t8[pos],-np.inf).argmax()])
                for action in cs:
                    rs=[];rb=[];rates=[];ds=[]
                    def add(kind,chosen,other):
                        vector=np.zeros(147)
                        if kind==0:vector[(other-1)*49:other*49]=H8[pos];constant=T
                        elif kind==1:vector[(chosen-1)*49:chosen*49]=-H8[pos];constant=-T
                        else:
                            vector[(chosen-1)*49:chosen*49]=-H8[pos]
                            vector[(other-1)*49:other*49]=H8[pos];constant=0.
                        rs.append(vector);rb.append(constant);rates.append(2 if kind==2 else 1)
                        ds.append([int(selected_ids[pos]),kind,chosen,other])
                    if action in (0,4,5):
                        assert action==winner
                        for q in (1,2,3):
                            if masks8[pos,q]:add(0,-1,q)
                    else:
                        assert masks8[pos,action]
                        add(1,action,-1)
                        for q in (1,2,3):
                            if q!=action and masks8[pos,q]:add(2,action,q)
                    aa=sparse.csr_matrix(np.asarray(rs).reshape(-1,147))
                    rr=np.asarray(rb);bb=np.asarray([lower_float(F(float(x))-MARGIN) for x in rr])
                    dd=np.asarray(ds,dtype=np.int64).reshape(-1,4);ee=np.asarray(rates,dtype=np.int8)
                    region[pos,action]=(aa,bb,rr,ee,dd)
                    if action==cs[0]:
                        rows=np.flatnonzero(original_desc[:,0]==selected_ids[pos]);assert len(rows)==len(bb)
                        for local,descriptor in enumerate(dd):
                            matches=[j for j in rows if np.array_equal(original_desc[j],descriptor)];assert len(matches)==1
                            j=matches[0]
                            assert np.array_equal(original_A.getrow(j).toarray(),aa.getrow(local).toarray())
                            assert original_b[j]==bb[local] and original_raw[j]==rr[local] and original_rate[j]==ee[local]
            write(out/"PREPARATION.json",{"original_constraint_rows":len(original_b),"root_rows":len(b0),
                "removed_rows":len(original_b)-len(b0),"selected_states":8,"action_assignments":384,"max_ordered_nodes":639,
                "original_joint_radius_squared":str(R2),"fixed_B_squared_update":str(Bd2),"remaining_Q_radius_squared":str(remaining),
                "roundoff_bound":str(error),"old_all_current_leaf_exactly_equivalent":True})
            options={"primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9,"time_limit":30.}
            eye=sparse.eye(147,format="csr")
            candidates={};lazy=None

            def node_constraints(assignment):
                blocks=[A0];bs=[b0];raws=[raw0];rates=[rate0];descs=[desc0];origins=[keep_rows]
                for pos,a in enumerate(assignment):
                    aa,bb,rr,ee,dd=region[pos,a]
                    blocks.append(aa);bs.append(bb);raws.append(rr);rates.append(ee);descs.append(dd)
                    origins.append(np.full(len(bb),-1,dtype=np.int64))
                return (sparse.vstack(blocks,format="csr"),np.concatenate(bs),np.concatenate(raws),
                    np.concatenate(rates),np.concatenate(descs),np.concatenate(origins))

            def exact_radius(A,b,raw,rate,dual,folder):
                support=np.flatnonzero(dual>0)
                if not len(support):return {"available":False}
                normal=[F(0) for _ in range(147)];bound=F(0);relaxed=F(0);weights=[]
                for count,i in enumerate(support):
                    if count%16==0:budget()
                    lam=F(float(dual[i]));weights.append(lam)
                    for j,v in zip(A.indices[A.indptr[i]:A.indptr[i+1]],A.data[A.indptr[i]:A.indptr[i+1]]):normal[int(j)]+=lam*F(float(v))
                    bound+=lam*F(float(b[i]));relaxed+=lam*(F(float(raw[i]))+int(rate[i])*EPS)
                olddot=sum((x*F(float(y)) for x,y in zip(normal,q0)),F(0));n2=sum((x*x for x in normal),F(0))
                gap=olddot-bound;rgap=olddot-relaxed
                cert={"support":[int(i) for i in support],"lambda":[str(x) for x in weights],
                    "normal":[str(x) for x in normal],"normal_squared":str(n2),"remaining_Q_radius_squared":str(remaining),
                    "construction_gap":str(gap),"roundoff_relaxed_gap":str(rgap),
                    "construction_excluded":gap>0 and gap*gap>remaining*n2,
                    "actual_action_node_excluded":rgap>0 and rgap*rgap>remaining*n2}
                write(folder/"RADIUS_CERTIFICATE.private.json",cert)
                return {"available":True,"construction_excluded":cert["construction_excluded"],
                    "actual_action_node_excluded":cert["actual_action_node_excluded"]}

            def root_certificate(A,b,raw,rate,desc,origins,folder):
                before=time.process_time();counters["root_phaseI_LPs"]+=1;budget()
                sol=linprog(np.r_[np.zeros(147),1.],A_ub=sparse.hstack((A,-np.ones((len(b),1))),format="csr"),
                    b_ub=b,bounds=[(None,None)]*147+[(0,None)],method="highs-ds",options=options)
                summary=solution_summary(sol,time.process_time()-before)
                summary.update(model_candidate_generated=False,exact_Farkas_verified=False,actual_384_family_excluded=False)
                if sol.success and sol.fun>0:
                    try:
                        support=np.flatnonzero(-sol.ineqlin.marginals>0);assert 0<len(support)<=148
                        dense=A[support].toarray()
                        weights=solve_exact(np.vstack((dense.T,np.ones(len(support)))),[0]*147+[1],budget)
                        assert all(x>=0 for x in weights) and sum(weights,F(0))==1
                        assert all(sum((w*F(float(x)) for w,x in zip(weights,dense[:,j])),F(0))==0 for j in range(147))
                        r0=sum((w*F(float(b[i])) for w,i in zip(weights,support)),F(0))
                        r1=sum((w*F(float(raw[i])) for w,i in zip(weights,support)),F(0))
                        r2=sum((w*(F(float(raw[i]))+int(rate[i])*EPS) for w,i in zip(weights,support)),F(0))
                        assert r0<0
                        cert={"schema":"hepta-WAIT8-root-exact-Farkas-v1","lambda_sum":"1","normal_exact":["0"]*147,
                            "support":[{"root_row":int(i),"original_row":int(origins[i]),"descriptor":[int(v) for v in desc[i]],
                                "lambda":str(w),"bound_hex":float(b[i]).hex(),"raw_bound_hex":float(raw[i]).hex(),
                                "roundoff_units":int(rate[i])} for w,i in zip(weights,support)],
                            "residuals":{"construction":str(r0),"margin_free":str(r1),"roundoff_relaxed":str(r2)},
                            "strict_negative":{"construction":r0<0,"margin_free":r1<0,"roundoff_relaxed":r2<0},
                            "scope":"All384 action assignments are contained in the root with all8 state rows removed; no claim about remaining16 original-core alternatives or other states."}
                        write(folder/"FARKAS_CERTIFICATE.private.json",cert)
                        np.savez_compressed(folder/"PHASE_I.private.npz",solution=sol.x,support=support,numeric_lambda=-sol.ineqlin.marginals[support])
                        summary.update(exact_Farkas_verified=True,support=len(support),
                            residuals={k:float(F(v)) for k,v in cert["residuals"].items()},
                            strict_negative=cert["strict_negative"],actual_384_family_excluded=r2<0,
                            certificate_sha256=sha((folder/"FARKAS_CERTIFICATE.private.json").read_bytes()))
                    except Exception:summary["exact_reconstruction_error"]=traceback.format_exc()
                write(folder/"PHASE_I_RESULT.json",summary);return summary

            def full_check(head,folder):
                nonlocal lazy
                budget()
                candidate=copy.deepcopy(Bmodel)
                candidate["network"]["w2"][:3]=head[:3,:48].tolist();candidate["network"]["b2"][:3]=head[:3,48].tolist()
                raw=(json.dumps(candidate,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
                packed=gzip.compress(raw,mtime=0);key=sha(packed)
                if key in candidates:return {**candidates[key],"reused_identical_candidate_check":True}
                with (folder/"CANDIDATE.MODEL.json.gz").open("xb") as f:f.write(packed);f.flush();os.fsync(f.fileno())
                candidate=json.loads(gzip.decompress((folder/"CANDIDATE.MODEL.json.gz").read_bytes()))
                restored=copy.deepcopy(candidate);restored["network"]["w2"][:3]=Bmodel["network"]["w2"][:3];restored["network"]["b2"][:3]=Bmodel["network"]["b2"][:3]
                assert restored==Bmodel
                actual_head=np.c_[np.asarray(candidate["network"]["w2"]),candidate["network"]["b2"]]
                assert actual_head[3].tobytes()==Bhead[3].tobytes()
                d2=sum(((F(float(a))-F(float(b)))**2 for a,b in zip(actual_head.flat,old.flat)),F(0));assert d2<=R2
                if lazy is None:
                    sys.path.insert(0,str(original/"authenticated_v1/044/outer/source/reference"))
                    import data_contract as dc
                    import own_context
                    import value_graph as vg
                    semantic=original/"authenticated_v1/044/outer/source/semantic"
                    ctx=own_context.load({n:dc.pin(semantic/(n+".py")) for n in
                        ("checked_replay","legacy_task","joint_task","joint_deploy","run_head_edit","planning")})
                    lazy=(ctx,vg)
                ctx,vg=lazy;policy=ctx.NumpyPolicy(candidate)
                metrics=[];violations=0;negative=0
                for context,ob in zip(contexts,obs):
                    budget();ordinal=context["ordinal"];lo,hi=context["start"],context["end"]
                    prefix=f"repair/confirmation/world_{ordinal:03}/"
                    raw=gzip.decompress(archive.read(prefix+"graph.private.json.gz"));assert sha(raw)==ob["graph_sha256"]
                    g=json.loads(raw)
                    with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")),allow_pickle=False) as ar:
                        oldH,oldA=ar["hidden"],ar["KEEP_actions"]
                    X,_=vg.semantic_inputs(ctx,g["public"],policy,g["states"],budget)
                    H=vg.strict_hidden(candidate,X);assert H.tobytes()==oldH.tobytes()
                    scores,_,_=vg.strict_scores(actual_head,H);assert scores[:,[0,4,5]].tobytes()==all_terminal[lo:hi].tobytes()
                    mask=np.asarray(g["masks"],dtype=bool);actions=np.where(mask,scores,-np.inf).argmax(1)
                    bad=0
                    for i,a in enumerate(actions):
                        global_state=lo+i
                        if global_state in selected_ids:
                            pos=int(np.flatnonzero(selected_ids==global_state)[0]);bad+=int(int(a) not in choices[pos])
                        else:bad+=int(a!=desired[global_state])
                    bv=values(g,oldA);nv=values(g,actions);gain=nv[g["initial"]]-bv[g["initial"]]
                    worse=sum(n<b for n,b in zip(nv,bv));negative+=worse;violations+=bad
                    metrics.append({"ordinal":ordinal,"domain":ob["domain"],"root_gain_exact":str(gain),"root_gain":float(gain),
                        "contract_violations":bad,"worse_value_states":worse})
                    np.savez_compressed(folder/f"world_{ordinal:03}.private.npz",scores=scores,actions=actions,values=np.asarray([float(v) for v in nv]))
                mean=sum((F(r["root_gain_exact"]) for r in metrics),F(0))/128
                gate=violations==0 and negative==0 and mean>0
                answer={"candidate_sha256":key,"candidate_bytes":len(packed),"accepted":gate,
                    "exact_joint_squared_update":str(d2),"joint_norm":math.sqrt(float(d2)),
                    "contract_violations":violations,"worse_value_states":negative,
                    "mean_gain_exact":str(mean),"mean_gain":float(mean),"production_adoption":False}
                write(folder/"PER_WORLD.private.json",metrics);write(folder/"CANDIDATE_RESULT.json",answer)
                candidates[key]=answer;counters["full_candidate_checks"]+=1;return answer

            pending=[()];accepted=None;root_proof=None;certified_subtrees=0;unresolved_leaves=0
            state="bounded_disjunctive_search"
            while pending:
                budget()
                if counters["nodes"]>=639:raise RuntimeError("fixed tree node bound")
                assignment=pending.pop();node_id=counters["nodes"];counters["nodes"]+=1
                folder=out/f"node_{node_id:03}";folder.mkdir()
                record={"node":node_id,"assignment":[int(a) for a in assignment],"depth":len(assignment)}
                if len(assignment)==8 and list(assignment)==[c[0] for c in choices]:
                    record["status"]="REUSED_ORIGINAL_EXACT_EXCLUSION";record["certificate_sha256"]=protocol["inputs"]["original_certificate_sha256"]
                    counters["reused_original_certificate_leaves"]+=1;certified_subtrees+=1
                    write(folder/"NODE.json",record);journal.append(record);continue
                A,b,raw,rate,desc,origins=node_constraints(assignment)
                matrix=sparse.vstack((sparse.hstack((A,sparse.csr_matrix((len(b),147))),format="csr"),
                    sparse.hstack((eye,-eye),format="csr"),sparse.hstack((-eye,-eye),format="csr")),format="csr")
                rhs=np.r_[b,q0,-q0];before=time.process_time();counters["primary_LPs"]+=1
                sol=linprog(np.r_[np.zeros(147),np.ones(147)],A_ub=matrix,b_ub=rhs,
                    bounds=[(None,None)]*147+[(0,None)]*147,method="highs-ds",options=options)
                record["LP"]=solution_summary(sol,time.process_time()-before)
                if sol.status==2:
                    if node_id==0:
                        root_proof=root_certificate(A,b,raw,rate,desc,origins,folder)
                        record["root_certificate"]=root_proof
                        if root_proof["actual_384_family_excluded"]:record["status"]="EXACT_ROOT_EXCLUDES_ALL384"
                        else:record["status"]="ROOT_NOT_CERTIFIED_FOR_ACTUAL_ACTION_FAMILY";counters["numeric_unproven_subtrees"]+=1
                    else:
                        record["status"]="NUMERIC_INFEASIBLE_SUBTREE_UNPROVEN";counters["numeric_unproven_subtrees"]+=1
                    write(folder/"NODE.json",record);journal.append(record)
                    if node_id==0:break
                    continue
                prune=False
                if sol.x is not None and len(sol.x)==294 and np.isfinite(sol.x).all():
                    np.savez_compressed(folder/"SOLUTION.private.npz",solution=sol.x,
                        inequality_marginals=np.asarray([]) if sol.ineqlin.marginals is None else sol.ineqlin.marginals)
                    head=Bhead.copy();head[:3]=sol.x[:147].reshape(3,49)
                    d2=sum(((F(float(a))-F(float(b0)))**2 for a,b0 in zip(head.flat,old.flat)),F(0))
                    preview=(H8[:,None,:]*head[None,:3,:]).sum(-1);counters["preview_rows"]+=8
                    ps=np.column_stack((np.zeros(8),preview,t8[:,1:]))
                    pa=np.where(masks8,ps,-np.inf).argmax(1)
                    screen=all(int(a) in c for a,c in zip(pa,choices))
                    record["point_joint_squared_update"]=str(d2);record["screen_all_selected_actions_safe"]=screen
                    if d2<=R2 and screen:
                        record["candidate"]=full_check(head,folder)
                        if record["candidate"]["accepted"]:
                            accepted=record["candidate"];record["status"]="FIRST_FULLY_VERIFIED_CANDIDATE"
                            write(folder/"NODE.json",record);journal.append(record);break
                    if sol.ineqlin.marginals is not None:
                        radius=exact_radius(A,b,raw,rate,np.maximum(0.,-sol.ineqlin.marginals[:len(b)]),folder)
                        record["exact_radius"]=radius
                        if radius.get("actual_action_node_excluded"):
                            prune=True;counters["exact_radius_prunes"]+=1;certified_subtrees+=1;record["status"]="EXACT_RADIUS_EXCLUDES_NODE"
                if not prune:
                    if len(assignment)<8:
                        for a in reversed(choices[len(assignment)]):pending.append(assignment+(int(a),))
                        record["status"]="BRANCHED_FIXED_NEXT_STATE"
                    else:record["status"]="LEAF_UNRESOLVED_NO_ACCEPTED_POINT";unresolved_leaves+=1
                write(folder/"NODE.json",record);journal.append(record)
            excluded=bool(root_proof and root_proof.get("actual_384_family_excluded"))
            if not pending and accepted is None and counters["numeric_unproven_subtrees"]==0 and unresolved_leaves==0 and not excluded:
                excluded=certified_subtrees>0
            final={"status":"EXACT_384_FAMILY_EXCLUDED" if excluded else "VERIFIED_RESEARCH_CANDIDATE" if accepted else "BOUNDED_SEARCH_NO_VERIFIED_CANDIDATE",
                "counters":counters,"selected_states":8,"action_assignments":384,"max_ordered_tree_nodes":639,
                "root_certificate":root_proof,"accepted_candidate":accepted,
                "actual_family_exclusion_certified":excluded,"pending_nodes":len(pending),
                "unresolved_leaves":unresolved_leaves,"new_worlds":0,"new512_used":False,"new_B_proposals":0,
                "production_adoption":False,"scope":protocol["proof"]["scope"],
                "protocol_sha256":sha((root/"PROTOCOL.json").read_bytes()),
                "cpu_seconds":time.process_time()-start,"wall_seconds":time.monotonic()-wall}
    except BaseException:
        final={"status":"BOUNDED_SEARCH_INCOMPLETE_PREFIX_PRESERVED","phase":state,"error":traceback.format_exc(),
            "counters":counters,"completed_nodes":len(journal),"actual_family_exclusion_certified":False,
            "new_worlds":0,"new512_used":False,"new_B_proposals":0,"production_adoption":False,
            "cpu_seconds":time.process_time()-start,"wall_seconds":time.monotonic()-wall}
    finally:
        write(out/"JOURNAL.json",journal);write(out/"RESULT.json",final)
        manifest={str(p.relative_to(out)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in sorted(out.rglob("*")) if p.is_file()}
        write(out/"MANIFEST.json",manifest);print(json.dumps(final),flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]))
