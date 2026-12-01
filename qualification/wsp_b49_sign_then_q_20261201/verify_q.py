"""Independent original-source reconstruction of the fixed-B Q147 obstruction."""
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
from collections import Counter
import copy, gzip, hashlib, json, math, os, sys, time, traceback, types, zipfile
import numpy as np
from scipy import sparse


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write(path,obj):
    with path.open("x") as f:
        json.dump(obj,f,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())


def run(root):
    start,wall=time.process_time(),time.monotonic()
    out=root/"independent_q_v1";out.mkdir(exist_ok=False)
    parent=root.parent;counts=dict(worlds=0,states=0,hidden_words=0,score_words=0,
        constraint_rows=0,coefficient_coordinates=0,complete_recursive_DPs=0,exact_normal_coordinates=0)
    final=None
    def budget():
        if time.process_time()-start>300 or time.monotonic()-wall>1500:
            raise TimeoutError("independent verifier bound")
    try:
        assert np.__version__=="2.3.5"
        protocol_bytes=(root/"PROTOCOL.json").read_bytes()
        assert sha(protocol_bytes)=="67566bd0bb7c863b10ea526720faf67efdcb9da1cf02ff1dba48443657218d7f"
        protocol=json.loads(protocol_bytes);result_dir=root/"result"
        manifest=json.loads((result_dir/"MANIFEST.json").read_text())
        assert set(manifest)=={str(p.relative_to(result_dir)) for p in result_dir.rglob("*") if p.is_file() and p.name!="MANIFEST.json"}
        for name,pin in manifest.items():
            raw=(result_dir/name).read_bytes();assert len(raw)==pin["bytes"] and sha(raw)==pin["sha256"]
        assert sha((result_dir/"RESULT.json").read_bytes())=="7ae1c95cf7b4d5419fc32a8f7cf890193aa468d617fb8095d3d92a8c078926c3"
        assert sha((parent/"independent_b_v1/RESULT.json").read_bytes())=="c0e59f0b1a36bc55b6da50a6cbbf969f83905f88d8ac78b3eee60cdffbbd1a51"
        result=json.loads((result_dir/"RESULT.json").read_text())
        assert result["status"]=="COMPLETE_FIXED_B_Q147_COMPILER"
        assert result["counters"]=={"primary_LPs":1,"phaseI_LPs":1}
        assert result["phaseI"]["exact_Farkas_verified"] and not result["candidate_qualified"]
        helper_raw=(parent/"verify_b.py").read_bytes()
        assert sha(helper_raw)=="c77a8420957f16e341bd2c2f98adcdd9d64803b5f511e7ef02d543b8d45a229b"
        helper=types.ModuleType("independent_B_recursive_definitions")
        exec(compile(helper_raw,str(parent/"verify_b.py"),"exec"),helper.__dict__)
        recursive=helper.recursive_values
        original_input=json.loads((parent/"INPUT_PROVENANCE.private.json").read_text())
        original=Path(original_input["source_root"])
        for name,pin in original_input["source_pins"].items():
            raw=(original/name).read_bytes();assert len(raw)==pin["bytes"] and sha(raw)==pin["sha256"]
        sys.path.insert(0,str(original/"authenticated_v1/044/outer/source/reference"))
        import own_context
        import data_contract as dc
        import value_graph as vg
        semantic=original/"authenticated_v1/044/outer/source/semantic"
        ctx=own_context.load({n:dc.pin(semantic/(n+".py")) for n in
            ("checked_replay","legacy_task","joint_task","joint_deploy","run_head_edit","planning")})
        archive_raw=Path(original_input["archive_path"]).read_bytes()
        assert sha(archive_raw)=="5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca"
        A=sparse.load_npz(result_dir/"CONSTRAINT_MATRIX.private.npz").tocsr()
        meta=np.load(result_dir/"CONSTRAINT_META.private.npz",allow_pickle=False)
        b,raw_b,desc,rates=[meta[n] for n in ("bounds","margin_free_bounds","descriptors","roundoff_units")]
        assert A.shape==(44841,147) and A.nnz==2616404
        assert len(b)==len(raw_b)==len(desc)==len(rates)==44841
        assert len({tuple(int(x) for x in d) for d in desc})==len(desc)
        expected_descriptors=set();H_parts=[];masks=[];desired_parts=[];terminal_parts=[]
        ideal_metrics=[];contexts=[];offset=0
        with zipfile.ZipFile(BytesIO(archive_raw)) as archive:
            raw=gzip.decompress(archive.read("repair/candidates/KEEP.MODEL.json.gz"))
            assert sha(raw)=="56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437"
            model=json.loads(raw)
            packed=(parent/"result/ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz").read_bytes()
            assert sha(packed)=="3de3297c4a9832235d278f8394694c3ecec8cbc5e7023695af7b189955b339f1"
            B_model=json.loads(gzip.decompress(packed))
            restored=copy.deepcopy(B_model)
            restored["network"]["w2"][3]=model["network"]["w2"][3]
            restored["network"]["b2"][3]=model["network"]["b2"][3]
            assert restored==model
            base=np.c_[np.asarray(model["network"]["w2"]),model["network"]["b2"]]
            B_head=np.c_[np.asarray(B_model["network"]["w2"]),B_model["network"]["b2"]]
            assert B_head[:3].tobytes()==base[:3].tobytes()
            radius2=sum((F(float(x))**2 for x in base[:3].flat),F(0))/4
            Bdelta=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(B_head[3],base[3])),F(0))
            assert radius2<1 and Bdelta<radius2
            # A deliberately looser, independent common bound for all three Q rows.
            gamma=F(100,2**53-100)
            rb=gamma*(sum(abs(F(float(x))) for x in base[:3].flat)+147)+100*(1+gamma)*F(1,2**1074)
            epsilon=F(1,2**30);assert rb<epsilon
            assert meta["original_Q147"].tobytes()==base[:3].reshape(-1).tobytes()
            policy=ctx.NumpyPolicy(model)
            observations=[json.loads(x) for x in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            saved_policy=np.load(result_dir/"FIXED_POLICY.private.npz",allow_pickle=False)
            for ordinal,obs in enumerate(observations):
                budget();assert obs["ordinal"]==ordinal
                prefix=f"repair/confirmation/world_{ordinal:03}/"
                raw=gzip.decompress(archive.read(prefix+"graph.private.json.gz"))
                assert sha(raw)==obs["graph_sha256"];g=json.loads(raw)
                with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")),allow_pickle=False) as arr:
                    oldH,oldS,oldA=arr["hidden"],arr["KEEP_scores"],arr["KEEP_actions"]
                X,_=vg.semantic_inputs(ctx,g["public"],policy,g["states"],budget)
                H=vg.strict_hidden(model,X);assert H.tobytes()==oldH.tobytes()
                assert sha(H.tobytes())==obs["hidden_sha256"] and (np.abs(H)<=1).all()
                scores,_,_=vg.strict_scores(base,H);assert scores.tobytes()==oldS.tobytes()
                bscores,_,_=vg.strict_scores(B_head,H)
                mask=np.asarray(g["masks"],dtype=bool)
                assert np.array_equal(np.where(mask,scores,-np.inf).argmax(1),oldA)
                terminal=bscores[:,[0,4,5]]
                winner=np.asarray([0,4,5])[np.where(mask[:,[0,4,5]],terminal,-np.inf).argmax(1)]
                desired=np.where(np.isin(oldA,[1,2,3]),oldA,winner)
                for i in range(len(H)):
                    if oldA[i] in (0,4,5) and desired[i]!=oldA[i]:
                        assert helper.terminal_gain_lower(int(desired[i]),int(oldA[i]),X[i,83])>0
                    work=[q for q in (1,2,3) if mask[i,q]]
                    state=offset+i
                    if desired[i] in (0,4,5):
                        expected_descriptors.update((state,0,-1,q) for q in work)
                    else:
                        selected=int(desired[i]);assert selected in work
                        expected_descriptors.add((state,1,selected,-1))
                        expected_descriptors.update((state,2,selected,q) for q in work if q!=selected)
                span=slice(offset,offset+len(H))
                assert np.array_equal(saved_policy["desired"][span],desired)
                assert np.array_equal(saved_policy["original_actions"][span],oldA)
                assert saved_policy["terminal_scores"][span].tobytes()==terminal.tobytes()
                bv=recursive(g,oldA);nv=recursive(g,desired)
                assert all(n>=b0 for n,b0 in zip(nv,bv))
                gain=nv[g["initial"]]-bv[g["initial"]]
                ideal_metrics.append({"ordinal":ordinal,"domain":obs["domain"],"states":len(H),
                    "root_gain_exact":str(gain),"root_gain":float(gain),"changed_actions":int(np.sum(desired!=oldA)),
                    "strictly_improved_states":sum(n>b0 for n,b0 in zip(nv,bv))})
                contexts.append({"ordinal":ordinal,"domain":obs["domain"],"start":offset,"end":offset+len(H)})
                H_parts.append(H);masks.append(mask);desired_parts.append(desired);terminal_parts.append(terminal)
                offset+=len(H);counts["worlds"]+=1;counts["states"]+=len(H);counts["hidden_words"]+=H.size
                counts["score_words"]+=scores.size+bscores.size;counts["complete_recursive_DPs"]+=2
            assert offset==59256 and len(observations)==128
            assert ideal_metrics==json.loads((result_dir/"IDEAL_POLICY_PER_WORLD.private.json").read_text())
            assert contexts==json.loads((result_dir/"CONTEXTS.private.json").read_text())
            assert expected_descriptors=={tuple(int(x) for x in d) for d in desc}
            H=np.concatenate(H_parts);mask=np.concatenate(masks)
            desired=np.concatenate(desired_parts);terminal=np.concatenate(terminal_parts)
            tmax=np.where(mask[:,[0,4,5]],terminal,-np.inf).max(1)
            for row,d in enumerate(desc):
                if row%512==0:budget()
                state,kind,selected,competitor=[int(x) for x in d]
                expected=np.zeros(147)
                if kind==0:
                    expected[(competitor-1)*49:competitor*49]=H[state];constant=float(tmax[state])
                elif kind==1:
                    expected[(selected-1)*49:selected*49]=-H[state];constant=-float(tmax[state])
                else:
                    expected[(selected-1)*49:selected*49]=-H[state]
                    expected[(competitor-1)*49:competitor*49]=H[state];constant=0.
                actual=A.getrow(row).toarray().reshape(-1)
                assert np.array_equal(actual,expected)
                assert F(float(raw_b[row]))==F(constant) and rates[row]==(2 if kind==2 else 1)
                bound=F(constant)-F(1,2**20);f=float(bound)
                if F(f)>bound:f=math.nextafter(f,-math.inf)
                assert F(float(b[row]))==F(f)
                counts["constraint_rows"]+=1;counts["coefficient_coordinates"]+=147
            cert_raw=(result_dir/"FARKAS_CERTIFICATE.private.json").read_bytes()
            assert sha(cert_raw)==result["phaseI"]["certificate_sha256"]
            cert=json.loads(cert_raw);weights=[F(w["lambda"]) for w in cert["support"]]
            assert all(w>=0 for w in weights) and sum(weights,F(0))==1
            normal=[F(0) for _ in range(147)];r0=F(0);r1=F(0);r2=F(0)
            kind_counts=Counter();channel_counts=Counter();worlds=set()
            support_rows=[]
            for item,weight in zip(cert["support"],weights):
                row=item["row"];state,kind,selected,competitor=[int(x) for x in desc[row]]
                assert item["descriptor"]==[state,kind,selected,competitor]
                assert F(float.fromhex(item["bound_hex"]))==F(float(b[row]))
                assert F(float.fromhex(item["raw_bound_hex"]))==F(float(raw_b[row]))
                assert item["roundoff_units"]==int(rates[row])
                for j,v in enumerate(A.getrow(row).toarray().reshape(-1)):normal[j]+=weight*F(float(v))
                r0+=weight*F(float(b[row]));r1+=weight*F(float(raw_b[row]))
                r2+=weight*(F(float(raw_b[row]))+int(rates[row])*epsilon)
                kind_counts[kind]+=1
                for j in range(3):
                    if np.any(A.getrow(row).toarray().reshape(3,49)[j]):channel_counts[j+1]+=1
                context=next(c for c in contexts if c["start"]<=state<c["end"])
                worlds.add(context["ordinal"])
                support_rows.append({"row":row,"ordinal":context["ordinal"],"state":state-context["start"],
                    "descriptor":item["descriptor"],"lambda":str(weight)})
            assert all(v==0 for v in normal)
            assert r0==F(cert["residuals"]["construction"])<0
            assert r1==F(cert["residuals"]["margin_free_fixed_terminal"])<0
            assert r2==F(cert["residuals"]["actual_argmax_roundoff_relaxed"])<0
            assert cert["weighted_normal_exact"]==["0"]*147 and cert["lambda_sum"]=="1"
            counts["exact_normal_coordinates"]=147
            write(out/"WITNESS_SOURCE_BINDING.private.json",support_rows)
            hull=None
            if len(channel_counts)==1 and set(kind_counts)<=set([0,1]):
                positive=sum((w for w,item in zip(weights,cert["support"]) if item["descriptor"][1]==0),F(0))
                negative=sum((w for w,item in zip(weights,cert["support"]) if item["descriptor"][1]==1),F(0))
                assert positive==negative==F(1,2)
                hull={"single_Q_action":next(iter(channel_counts)),"ceiling_mass":"1/2","floor_mass":"1/2",
                    "exact_hidden_centroids_equal":True,"normalized_required_floor_minus_allowed_ceiling":str(-2*r1),
                    "interpretation":"The convex hulls of the represented stop and continue states intersect, but their fixed terminal thresholds demand strictly reversed values from one affine Q."}
            mean=sum((F(x["root_gain_exact"]) for x in ideal_metrics),F(0))/128
            assert mean==F(result["preparation"]["ideal_mean_root_gain_exact"]) and mean>0
            write(out/"IDEAL_POLICY_PER_WORLD.private.json",ideal_metrics)
            final={"status":"INDEPENDENT_FIXED_B_Q147_FARKAS_AND_FULL_POLICY_PASS",
                "counts":counts,"certificate_sha256":sha(cert_raw),"support_rows":len(weights),"support_worlds":len(worlds),
                "support_kind_counts":dict(kind_counts),"support_Q_action_counts":dict(channel_counts),
                "exact_residuals":{"construction":str(r0),"margin_free_fixed_terminal":str(r1),"actual_argmax_roundoff_relaxed":str(r2)},
                "all_three_residuals_strictly_negative":True,"convex_hull_interpretation":hull,
                "ideal_mean_gain":float(mean),"ideal_mean_gain_exact":str(mean),
                "ideal_changed_actions":sum(x["changed_actions"] for x in ideal_metrics),
                "fixed_B_only":True,"no_universal_joint_B_Q_impossibility_claim":True,
                "Q_candidate_generated":False,"new_optimizer_calls":0,"new512_used":False,"new_worlds":0,
                "source_protocol_sha256":sha(protocol_bytes),"source_result_sha256":sha((result_dir/"RESULT.json").read_bytes()),
                "cpu_seconds":time.process_time()-start,"wall_seconds":time.monotonic()-wall}
    except BaseException:
        final={"status":"INDEPENDENT_Q_CHECK_FAILED","error":traceback.format_exc(),"counts":counts,
            "new_optimizer_calls":0,"new512_used":False,"new_worlds":0,"no_global_infeasibility_claim":True}
    finally:
        write(out/"RESULT.json",final)
        manifest={str(p.relative_to(out)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
            for p in sorted(out.rglob("*")) if p.is_file()}
        write(out/"MANIFEST.json",manifest);print(json.dumps(final),flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]))
