"""Independent WAIT8 root obstruction and causal-input feature-moment diagnosis."""
from fractions import Fraction as F
from functools import lru_cache
from collections import Counter
from io import BytesIO
from pathlib import Path
import ast,copy,gzip,hashlib,json,math,os,sys,time,traceback,zipfile
import numpy as np

TAU,EPS,ETA=F(1,2**20),F(1,2**30),F(1,2**1074)
NAMES={0:"STOP",1:"WAIT",2:"READ",3:"REPAIR",4:"SUBMIT0",5:"SUBMIT1"}
PUBLIC_NAMES=["tick_fraction","budget_fraction","elapsed_over_9","charges","broken",
    "pending","pending_slots_over_2","last_symbol","last_reliability","latency_price",
    "repair_price","failure_probability"]
PUBLIC_NAMES += [f"slot_{i}_{name}" for i in range(6)
    for name in ("duration_over_2","reliability","read_price","delay_over_2")]
PUBLIC_NAMES += [f"drive_{i}" for i in range(6)]+["prior_distance"]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write(path,obj):
    with path.open("x") as f:
        json.dump(obj,f,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())


def lower_word(x):
    y=float(x)
    return math.nextafter(y,-math.inf) if F(y)>x else y


def checked(path,expected=None):
    raw=path.read_bytes()
    if expected is not None:assert sha(raw)==expected
    return raw


def main(root):
    before,wall=time.process_time(),time.monotonic()
    out=root/"result";out.mkdir(exist_ok=False);parent=root.parent
    proto=json.loads((root/"PROTOCOL.json").read_text());pin=proto["input"]
    counts=dict(new_solver_calls=0,new_neural_forward_calls=0,source_bound_worlds=0,
        captured_hidden_words=0,certificate_rows=0,normal_coordinates=0,
        recursive_values=0,reverse_values=0,legal_advantages=0,public_feature_rows=0)
    final=None
    def budget():
        if time.process_time()-before>300 or time.monotonic()-wall>1500:
            raise TimeoutError("frozen independent verification bound")
    def load_manifest(folder,expected):
        return json.loads(checked(folder/"MANIFEST.json",expected))
    def read_pinned(folder,manifest,name):
        raw=checked(folder/name,manifest[name]["sha256"]);assert len(raw)==manifest[name]["bytes"]
        return raw
    try:
        assert np.__version__=="2.3.5"
        cr=parent/"wait50_child_certificates_v1/result"
        br=parent/"wait50_disjunction_v1/result";qr=parent/"q_stage_v1/result";bd=parent/"result"
        cm=load_manifest(cr,pin["child_manifest_sha256"])
        bm=load_manifest(br,pin["original_search_manifest_sha256"])
        qm=load_manifest(qr,pin["Q_manifest_sha256"]);bmanifest=load_manifest(bd,pin["B_manifest_sha256"])
        extraction=json.loads(checked(cr/"RESULT.json",pin["child_result_sha256"]))
        assert extraction["status"]=="EXACT_CERTIFICATES_EXCLUDE384" and extraction["phaseI_LPs"]==2
        original=json.loads(checked(br/"RESULT.json",pin["original_search_result_sha256"]))
        journal=json.loads(read_pinned(br,bm,"JOURNAL.json"))
        assert len(journal)==3 and [x["LP"]["status"] for x in journal]==[1,2,2]
        assert [x["assignment"] for x in journal]==[[],[1],[5]]
        assert original["status"]=="BOUNDED_SEARCH_NO_VERIFIED_CANDIDATE"
        prior=json.loads(checked(parent/"q_stage_v1/independent_q_v1/RESULT.json",pin["Q_independent_result_sha256"]))
        assert prior["status"]=="INDEPENDENT_FIXED_B_Q147_FARKAS_AND_FULL_POLICY_PASS"
        selection=json.loads(read_pinned(br,bm,"SELECTED_ACTIONS.private.json"))
        choices=[r["choices"] for r in selection]
        assert len(selection)==8 and choices[0]==[1,5]
        assert [len(c) for c in choices]==[2]*7+[3]
        leaves=math.prod(map(len,choices));nodes=1;layer=1
        for c in choices:layer*=len(c);nodes+=layer
        assert (leaves,nodes)==(384,639)
        with np.load(BytesIO(read_pinned(br,bm,"ROOT_SUBSET.private.npz")),allow_pickle=False) as sub:
            keep_rows=sub["original_rows"].copy();selected=sub["selected_global_states"].copy()
        assert selected.tolist()==[r["global_state"] for r in selection]
        meta=np.load(BytesIO(read_pinned(qr,qm,"CONSTRAINT_META.private.npz")),allow_pickle=False)
        bounds,raw_bounds,descs,rates=[meta[n] for n in ("bounds","margin_free_bounds","descriptors","roundoff_units")]
        assert len(descs)==44841
        assert np.array_equal(keep_rows,np.flatnonzero(~np.isin(descs[:,0],selected)))
        assert len(keep_rows)==44828
        matrix=np.load(BytesIO(read_pinned(qr,qm,"CONSTRAINT_MATRIX.private.npz")),allow_pickle=False)
        assert tuple(matrix["shape"])==(44841,147)
        matrix={k:matrix[k].copy() for k in ("shape","indptr","indices","data")}
        with np.load(BytesIO(read_pinned(qr,qm,"FIXED_POLICY.private.npz")),allow_pickle=False) as f:
            fixed={k:f[k].copy() for k in f.files}
        contexts=json.loads(read_pinned(qr,qm,"CONTEXTS.private.json"))
        src=json.loads((parent/"INPUT_PROVENANCE.private.json").read_text())
        for name,p in src["source_pins"].items():
            raw=checked(Path(src["source_root"])/name,p["sha256"]);assert len(raw)==p["bytes"]
        # Extract only pure public-feature definitions, with their original AST unchanged.
        semantic=Path(src["source_root"])/"authenticated_v1/044/outer/source/semantic"
        functions={}
        for name in ("legacy_task.py","joint_task.py"):
            raw=checked(semantic/name,pin["public_feature_sources"][name])
            tree=ast.parse(raw,filename=name)
            fn=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="public_features"]
            assert len(fn)==1
            env={"np":np}
            if name=="joint_task.py":env["legacy_public_features"]=functions["legacy_task.py"]
            exec(compile(ast.Module(body=fn,type_ignores=[]),name,"exec"),env)
            functions[name]=env["public_features"]
        public_features=functions["joint_task.py"];assert len(PUBLIC_NAMES)==43
        source_probs=np.load(BytesIO(read_pinned(bd,bmanifest,"SIGN_SOURCE.private.npz")),allow_pickle=False)["analytic_probability"]
        assert source_probs.shape==(59256,) and np.isfinite(source_probs).all()
        packed=checked(bd/"ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz",pin["fixed_B_sha256"])
        Bmodel=json.loads(gzip.decompress(packed))
        ar=checked(Path(src["archive_path"]),pin["original128_archive_sha256"])
        cert_paths={
            "prefix1":("prefix_1/FARKAS_CERTIFICATE.private.json",pin["prefix1_certificate_sha256"]),
            "prefix5":("prefix_5/FARKAS_CERTIFICATE.private.json",pin["prefix5_certificate_sha256"]),
            "root":("ALGEBRAIC_ROOT_CERTIFICATE.private.json",pin["root_certificate_sha256"])}
        certs={}
        for name,(path,digest) in cert_paths.items():
            raw=read_pinned(cr,cm,path);assert sha(raw)==digest;certs[name]=json.loads(raw)
        reports={};verified_weights={}
        with zipfile.ZipFile(BytesIO(ar)) as archive:
            raw=gzip.decompress(archive.read("repair/candidates/KEEP.MODEL.json.gz"))
            assert sha(raw)==pin["KEEP_raw_sha256"];model=json.loads(raw)
            restored=copy.deepcopy(Bmodel)
            restored["network"]["w2"][3]=model["network"]["w2"][3]
            restored["network"]["b2"][3]=model["network"]["b2"][3]
            assert restored==model
            head=np.c_[np.asarray(model["network"]["w2"]),model["network"]["b2"]]
            bhead=np.c_[np.asarray(Bmodel["network"]["w2"]),Bmodel["network"]["b2"]]
            assert head[:3].tobytes()==bhead[:3].tobytes()
            R2=sum((F(float(x))**2 for x in head[:3].flat),F(0))/4
            Bd2=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(bhead[3],head[3])),F(0))
            assert 0<Bd2<R2<1
            gamma=F(100,2**53-100)
            error=gamma*(sum(abs(F(float(x))) for x in head[:3].flat)+147)+100*(1+gamma)*ETA
            assert error<EPS
            observations=[json.loads(x) for x in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            assert len(observations)==len(contexts)==128 and contexts[-1]["end"]==59256
            worlds={}
            def load_world(ordinal):
                if ordinal in worlds:return worlds[ordinal]
                budget();context=contexts[ordinal];assert context["ordinal"]==ordinal
                prefix=f"repair/confirmation/world_{ordinal:03}/"
                raw=gzip.decompress(archive.read(prefix+"graph.private.json.gz"))
                assert sha(raw)==observations[ordinal]["graph_sha256"];g=json.loads(raw)
                with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")),allow_pickle=False) as arr:
                    H,oldS,oldA=arr["hidden"].copy(),arr["KEEP_scores"].copy(),arr["KEEP_actions"].copy()
                assert H.shape==(len(oldA),49) and np.isfinite(H).all() and (np.abs(H)<=1).all()
                assert (H[:,48]==1).all() and sha(H.tobytes())==observations[ordinal]["hidden_sha256"]
                masks=np.asarray(g["masks"],dtype=bool)
                assert np.array_equal(np.where(masks,oldS,-np.inf).argmax(1),oldA)
                n=context["end"]-context["start"];assert n==len(H)==len(g["states"])
                braw=read_pinned(bd,bmanifest,f"ALL_CORRECT_TERMINAL/world_{ordinal:03}.B_only.private.npz")
                with np.load(BytesIO(braw),allow_pickle=False) as ba:
                    terminal=np.column_stack((np.zeros(n),ba["terminal_scores"]))
                    winner=np.asarray([0,4,5])[np.where(masks[:,[0,4,5]],terminal,-np.inf).argmax(1)]
                    assert np.array_equal(winner,ba["winner"])
                span=slice(context["start"],context["end"])
                assert terminal.tobytes()==fixed["terminal_scores"][span].tobytes()
                assert np.array_equal(oldA,fixed["original_actions"][span])
                desired=np.where(np.isin(oldA,[1,2,3]),oldA,winner)
                assert np.array_equal(desired,fixed["desired"][span])
                worlds[ordinal]=dict(graph=g,H=H,old_scores=oldS,old_actions=oldA,
                    masks=masks,terminal=terminal,winner=winner,desired=desired,context=context)
                counts["source_bound_worlds"]+=1;counts["captured_hidden_words"]+=H.size
                return worlds[ordinal]
            def locate(global_state):
                c=next(c for c in contexts if c["start"]<=global_state<c["end"])
                w=load_world(c["ordinal"]);return w,global_state-c["start"]
            def expected_descriptors(state,action):
                w,i=locate(state);work=[a for a in (1,2,3) if w["masks"][i,a]]
                assert w["masks"][i,action]
                if action in (0,4,5):
                    assert action==int(w["winner"][i])
                    return [(state,0,-1,q) for q in work]
                return [(state,1,action,-1)]+[(state,2,action,q) for q in work if q!=action]
            first=int(selected[0]);extras={a:expected_descriptors(first,a) for a in (1,5)}
            rootpos={int(r):i for i,r in enumerate(keep_rows)}
            def derive(descriptor):
                state,kind,selected_action,competitor=descriptor;w,i=locate(state)
                h=[F(float(x)) for x in w["H"][i]];row=[F(0)]*147;sign=[0]*3
                T=F(float(np.where(w["masks"][i,[0,4,5]],w["terminal"][i],-np.inf).max()))
                if kind==0:assert competitor in (1,2,3);sign[competitor-1]=1;raw=T
                elif kind==1:assert selected_action in (1,2,3);sign[selected_action-1]=-1;raw=-T
                else:
                    assert kind==2 and selected_action!=competitor
                    assert selected_action in (1,2,3) and competitor in (1,2,3)
                    sign[selected_action-1]=-1;sign[competitor-1]=1;raw=F(0)
                for j,s in enumerate(sign):
                    if s:row[j*49:(j+1)*49]=[s*x for x in h]
                return row,raw,2 if kind==2 else 1,sign
            for name,cert in certs.items():
                budget();normal=[F(0)]*147;residuals={k:F(0) for k in ("construction","margin_free","roundoff_relaxed")}
                total=F(0);ws={};source_states=set()
                for item in cert["support"]:
                    descriptor=tuple(item["descriptor"]);state=descriptor[0]
                    weight=F(item["lambda"]);assert weight>0
                    total+=weight;source_states.add(state)
                    original_row=item["original_row"];local_row=item["row"]
                    if original_row>=0:
                        assert original_row in rootpos and local_row==rootpos[original_row]
                        assert descriptor==tuple(int(x) for x in descs[original_row])
                        w,i=locate(state)
                        assert descriptor in expected_descriptors(state,int(w["desired"][i]))
                        assert state not in selected
                    else:
                        assert name in ("prefix1","prefix5")
                        action=1 if name=="prefix1" else 5
                        assert descriptor==extras[action][local_row-len(keep_rows)]
                        assert state==first
                    row,raw,rate,sign=derive(descriptor)
                    construction=F(lower_word(raw-TAU))
                    assert F(float.fromhex(item["raw_bound_hex"]))==raw
                    assert F(float.fromhex(item["bound_hex"]))==construction
                    assert item["roundoff_units"]==rate
                    if original_row>=0:
                        lo,hi=matrix["indptr"][original_row:original_row+2]
                        sparse={int(j):F(float(x)) for j,x in zip(matrix["indices"][lo:hi],matrix["data"][lo:hi])}
                        assert all(sparse.get(j,F(0))==value for j,value in enumerate(row))
                        assert F(float(raw_bounds[original_row]))==raw
                        assert F(float(bounds[original_row]))==construction and int(rates[original_row])==rate
                    for j,value in enumerate(row):normal[j]+=weight*value
                    residuals["construction"]+=weight*construction
                    residuals["margin_free"]+=weight*raw
                    residuals["roundoff_relaxed"]+=weight*(raw+rate*EPS)
                    key=(original_row,descriptor);assert key not in ws;ws[key]=weight
                    counts["certificate_rows"]+=1
                assert total==1 and all(x==0 for x in normal)
                assert cert["lambda_sum"]=="1" and cert["normal_exact"]==["0"]*147
                assert all(residuals[k]==F(cert["residuals"][k])<0 for k in residuals)
                assert all(cert["strict_negative"].values())
                counts["normal_coordinates"]+=147
                verified_weights[name]=ws
                reports[name]={"support_rows":len(ws),"unique_states":len(source_states),
                    "lambda_sum_exact":"1","normal_all_zero":True,
                    "residuals_exact":{k:str(v) for k,v in residuals.items()},
                    "residuals":{k:float(v) for k,v in residuals.items()},
                    "strictly_negative_all_three":True}
            # Independent algebra: the second child's positive support is entirely root rows.
            assert all(k[0]>=0 for k in verified_weights["prefix5"])
            assert verified_weights["root"]==verified_weights["prefix5"]
            assert all(key[1][0] not in selected for key in verified_weights["root"])
            write(out/"EXACT_CERTIFICATE_CHECKS.private.json",reports)
            rootcert=certs["root"];rootstates=sorted({x["descriptor"][0] for x in rootcert["support"]})
            assert len(rootstates)==len(rootcert["support"])==50
            bystate={x["descriptor"][0]:x for x in rootcert["support"]}
            records=[];feature_values={}
            for ordinal in sorted({locate(s)[0]["context"]["ordinal"] for s in rootstates}):
                budget();w=load_world(ordinal);g=w["graph"];actions=w["old_actions"];mask=w["masks"]
                @lru_cache(None)
                def value(i):
                    a=int(actions[i])
                    if a in (0,4,5):return F(g["terminal"][i][a])
                    total=F(0)
                    for p,j,fee in g["edges"][i][a-1]:
                        assert g["states"][j]["tick"]==g["states"][i]["tick"]+1 and p>=0
                        total+=F(p)*(value(j)-F(fee))
                    return total
                vals=[value(i) for i in range(len(actions))]
                reverse=[F(0)]*len(actions)
                for i in sorted(range(len(actions)),key=lambda i:(-g["states"][i]["tick"],-i)):
                    a=int(actions[i])
                    reverse[i]=F(g["terminal"][i][a]) if a in (0,4,5) else sum(
                        (F(p)*(reverse[j]-F(fee)) for p,j,fee in g["edges"][i][a-1]),F(0))
                assert vals==reverse
                counts["recursive_values"]+=len(vals);counts["reverse_values"]+=len(vals)
                occ=[F(0)]*len(actions);occ[g["initial"]]=F(1)
                for i in sorted(range(len(actions)),key=lambda i:(g["states"][i]["tick"],i)):
                    a=int(actions[i])
                    if a in (1,2,3):
                        for p,j,fee in g["edges"][i][a-1]:occ[j]+=occ[i]*F(p)
                for global_state in [s for s in rootstates if w["context"]["start"]<=s<w["context"]["end"]]:
                    i=global_state-w["context"]["start"];target=int(w["desired"][i]);win=int(w["winner"][i])
                    actions_info=[]
                    for a in range(6):
                        if not mask[i,a]:actions_info.append({"action":a,"name":NAMES[a],"legal":False});continue
                        q=F(g["terminal"][i][a]) if a in (0,4,5) else sum(
                            (F(p)*(vals[j]-F(fee)) for p,j,fee in g["edges"][i][a-1]),F(0))
                        advantage=q-vals[i];possible=a in (1,2,3) or a==win
                        actions_info.append({"action":a,"name":NAMES[a],"legal":True,
                            "locally_argmax_possible_ignoring_joint_norm":possible,
                            "advantage_exact":str(advantage),"advantage":float(advantage),
                            "nonnegative":advantage>=0,"reserve_at_least_2pow_minus20":advantage>=TAU})
                        counts["legal_advantages"]+=1
                    assert F(actions_info[int(actions[i])]["advantage_exact"])==0
                    assert F(actions_info[target]["advantage_exact"])>=0
                    safe=[x["action"] for x in actions_info if x.get("legal") and x.get("locally_argmax_possible_ignoring_joint_norm")
                        and x["action"]!=target and x["nonnegative"]]
                    robust=[a for a in safe if F(actions_info[a]["advantage_exact"])>=TAU]
                    f=public_features(g["public"],g["states"][i])
                    assert f.shape==(43,) and np.isfinite(f).all()
                    assert F(float(f[3]))==F(g["states"][i]["charges"])
                    features={f"X{k:02}_{name}":F(float(x)) for k,(name,x) in enumerate(zip(PUBLIC_NAMES,f))}
                    features["X83_analytic_endpoint_probability"]=F(float(source_probs[global_state]))
                    old_conf=F(float(np.where(mask[i,[0,4,5]],w["old_scores"][i,[0,4,5]],-np.inf).max()))
                    new_conf=F(float(np.where(mask[i,[0,4,5]],w["terminal"][i],-np.inf).max()))
                    features["derived_OLD_terminal_confidence"]=old_conf
                    features["derived_FIXED_B_terminal_confidence"]=new_conf
                    features["derived_exact_confidence_change"]=new_conf-old_conf
                    feature_values[global_state]=features
                    counts["public_feature_rows"]+=1
                    item=bystate[global_state]
                    records.append({"global_state":global_state,"ordinal":ordinal,"state":i,
                        "original_constraint_row":item["original_row"],"descriptor":item["descriptor"],"lambda_exact":item["lambda"],
                        "old_action":int(actions[i]),"desired_action":target,"fixed_B_terminal_winner":win,
                        "all_legal_actions":actions_info,"nonnegative_alternatives":safe,"reserved_alternatives":robust,
                        "KEEP_occupancy_exact":str(occ[i]),"KEEP_occupancy":float(occ[i]),
                        "STOP_blocked_by_positive_fixed_terminal_confidence":bool(mask[i,0] and win!=0),
                        "source_input_features_exact":{k:str(v) for k,v in features.items()}})
            records.sort(key=lambda r:r["global_state"])
            write(out/"ROOT50_SAFE_ACTIONS_AND_FEATURES.private.json",records)
            root_signs={item["descriptor"][0]:derive(tuple(item["descriptor"]))[3] for item in rootcert["support"]}
            byfeature={};gap=-F(rootcert["residuals"]["margin_free"])
            relaxed_gap=-F(rootcert["residuals"]["roundoff_relaxed"])
            for feature in next(iter(feature_values.values())):
                moment=[F(0)]*3
                for item in rootcert["support"]:
                    state=item["descriptor"][0];weight=F(item["lambda"])
                    sign=root_signs[state]
                    for j,s in enumerate(sign):moment[j]+=weight*s*feature_values[state][feature]
                norm2=sum((x*x for x in moment),F(0))
                vals=[feature_values[s][feature] for s in rootstates]
                row={"moment_exact":[str(x) for x in moment],"moment":[float(x) for x in moment],
                    "nonzero":norm2>0,"moment_norm_squared_exact":str(norm2),
                    "support_range_exact":[str(min(vals)),str(max(vals))],
                    "outside_captured_H49_span_on_this_witness":norm2>0}
                if norm2:
                    length=math.sqrt(float(norm2))
                    row.update(reporting_only_negative_unit_direction=[-float(x)/length for x in moment],
                        necessary_new_coefficient_L2_squared_exact=str(gap*gap/norm2),
                        necessary_new_coefficient_L2_lower=math.sqrt(float(gap*gap/norm2)),
                        rounded_Q_relaxed_L2_squared_exact=str(relaxed_gap*relaxed_gap/norm2),
                        rounded_Q_relaxed_L2_lower=math.sqrt(float(relaxed_gap*relaxed_gap/norm2)),
                        single_channel_bounds=[{"channel":j+1,"required_sign":-1 if x>0 else 1,
                            "minimum_abs_exact":str(gap/abs(x)),"minimum_abs":float(gap/abs(x))}
                            for j,x in enumerate(moment) if x])
                byfeature[feature]=row
            causal=[name for name in byfeature if name.startswith("X")]
            assert len(causal)==44
            causal_norm2=sum((F(byfeature[name]["moment_norm_squared_exact"]) for name in causal),F(0))
            block={"names":causal,"moment_norm_squared_exact":str(causal_norm2),"nonzero":causal_norm2>0}
            if causal_norm2:
                block.update(necessary_added_3x44_coefficients_L2_squared_exact=str(gap*gap/causal_norm2),
                    necessary_added_3x44_coefficients_L2_lower=math.sqrt(float(gap*gap/causal_norm2)),
                    rounded_Q_relaxed_L2_squared_exact=str(relaxed_gap*relaxed_gap/causal_norm2))
            write(out/"FEATURE_MOMENTS.private.json",{"gap_exact":str(gap),"roundoff_relaxed_gap_exact":str(relaxed_gap),
                "features":byfeature,"causal44_block":block,"interpretation":proto["features"]})
            ranked=sorted((r for r in records if r["reserved_alternatives"]),
                key=lambda r:(-F(r["lambda_exact"]),r["global_state"]))
            write(out/"ROOT50_PRIORITY.private.json",[{"global_state":r["global_state"],
                "ordinal":r["ordinal"],"state":r["state"],"lambda":float(F(r["lambda_exact"])),
                "desired_action":r["desired_action"],"reserved_alternatives":r["reserved_alternatives"],
                "KEEP_occupancy":r["KEEP_occupancy"]} for r in ranked])
            alternative_counts=Counter(a for r in records for a in r["reserved_alternatives"])
            feature_summary={k:{"moment":v["moment"],"nonzero":v["nonzero"],
                "necessary_single_feature_L2_lower":v.get("necessary_new_coefficient_L2_lower"),
                "rounded_Q_relaxed_L2_lower":v.get("rounded_Q_relaxed_L2_lower")} for k,v in byfeature.items()}
            final={"status":"INDEPENDENT_ROOT_AND_TWO_CHILD_FARKAS_PASS",
                "certificates":{name:{"support":r["support_rows"],"residuals":r["residuals"],
                    "all147_normal_coordinates_exact_zero":True} for name,r in reports.items()},
                "original_root_timeout_and_numeric_children_preserved":True,
                "child_assignments_covered":[192,192],"all384_assignments_excluded":True,
                "stronger_all8_states_unconstrained_root_excluded":True,
                "root_certificate_exactly_prefix5_with_no_added_constraint":True,
                "root_core_states":len(records),"root_core_worlds":len({r["ordinal"] for r in records}),
                "root_core_states_with_nonnegative_alternative":sum(bool(r["nonnegative_alternatives"]) for r in records),
                "root_core_states_with_reserved_alternative":len(ranked),
                "reserved_action_counts":{NAMES[a]:n for a,n in sorted(alternative_counts.items())},
                "reserved_states_positive_KEEP_occupancy":sum(F(r["KEEP_occupancy_exact"])>0 for r in ranked),
                "all_STOP_unselectable":all(r["STOP_blocked_by_positive_fixed_terminal_confidence"] for r in records),
                "root_core_disjoint_from_original8":all(r["global_state"] not in selected for r in records),
                "feature_summary":feature_summary,"causal44_norm_lower":block.get("necessary_added_3x44_coefficients_L2_lower"),
                "causal44_nonzero_moments":sum(byfeature[n]["nonzero"] for n in causal),
                "counts":counts,"new_worlds":0,"new512_used":False,
                "candidate_proposed":False,"scope":proto["scope"],
                "cpu_seconds":time.process_time()-before,"wall_seconds":time.monotonic()-wall,
                "protocol_sha256":sha((root/"PROTOCOL.json").read_bytes())}
    except BaseException:
        final={"status":"INDEPENDENT_VERIFICATION_FAILED_PREFIX_PRESERVED","error":traceback.format_exc(),
            "counts":counts,"new_worlds":0,"new512_used":False,"candidate_proposed":False}
    finally:
        write(out/"RESULT.json",final)
        manifest={str(p.relative_to(out)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
            for p in sorted(out.rglob("*")) if p.is_file()}
        write(out/"MANIFEST.json",manifest);print(json.dumps(final),flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]))
