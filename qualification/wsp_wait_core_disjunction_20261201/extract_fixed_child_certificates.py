"""Exactly two posthoc witness-extraction LPs for already fixed WAIT8 child regions."""
from fractions import Fraction as F
from pathlib import Path
from io import BytesIO
import gzip,hashlib,json,os,sys,time,traceback,types,zipfile
import numpy as np
from scipy import sparse
from scipy.optimize import linprog

EPS,MARGIN=F(1,2**30),F(1,2**20)


def main(root):
    before,wall=time.process_time(),time.monotonic();out=root/"result";out.mkdir(exist_ok=False)
    proto=json.loads((root/"PROTOCOL.json").read_text());parent=root.parent
    helper_raw=(parent/"study.py").read_bytes();assert hashlib.sha256(helper_raw).hexdigest()==proto["inputs"]["helper_sha256"]
    helper=types.ModuleType("checked_exact_definitions");exec(compile(helper_raw,str(parent/"study.py"),"exec"),helper.__dict__)
    sha,write,lower_float,solve_exact=[getattr(helper,n) for n in ("sha","write","lower_float","solve_exact")]
    summaries=[];certs={};calls=0;final=None
    def budget():
        if time.process_time()-before>120 or time.monotonic()-wall>600:raise TimeoutError("frozen certificate CPU/wall budget")
    def exact_certificate(A,b,raw,rate,desc,origins,weights,support,scope):
        assert all(w>=0 for w in weights) and sum(weights,F(0))==1
        normal=[F(0) for _ in range(147)]
        for w,i in zip(weights,support):
            for j,v in zip(A.indices[A.indptr[i]:A.indptr[i+1]],A.data[A.indptr[i]:A.indptr[i+1]]):normal[int(j)]+=w*F(float(v))
        assert all(x==0 for x in normal)
        residuals={
            "construction":sum((w*F(float(b[i])) for w,i in zip(weights,support)),F(0)),
            "margin_free":sum((w*F(float(raw[i])) for w,i in zip(weights,support)),F(0)),
            "roundoff_relaxed":sum((w*(F(float(raw[i]))+int(rate[i])*EPS) for w,i in zip(weights,support)),F(0))}
        assert residuals["construction"]<0
        return {"schema":"hepta-WAIT8-posthoc-exact-Farkas-v1","scope":scope,"lambda_sum":"1","normal_exact":["0"]*147,
            "support":[{"row":int(i),"original_row":int(origins[i]),"descriptor":[int(x) for x in desc[i]],"lambda":str(w),
                "bound_hex":float(b[i]).hex(),"raw_bound_hex":float(raw[i]).hex(),"roundoff_units":int(rate[i])} for w,i in zip(weights,support)],
            "residuals":{k:str(v) for k,v in residuals.items()},"strict_negative":{k:v<0 for k,v in residuals.items()}}
    try:
        original_root=parent/"wait50_disjunction_v1"
        assert sha((original_root/"PROTOCOL.json").read_bytes())==proto["original"]["protocol_sha256"]
        assert sha((original_root/"result/RESULT.json").read_bytes())==proto["original"]["result_sha256"]
        journal=json.loads((original_root/"result/JOURNAL.json").read_text())
        assert len(journal)==3 and journal[0]["LP"]["status"]==1
        assert journal[1]["assignment"]==[1] and journal[2]["assignment"]==[5]
        assert journal[1]["LP"]["status"]==journal[2]["LP"]["status"]==2
        manifest=json.loads((original_root/"result/MANIFEST.json").read_text())
        for name in ("ROOT_SUBSET.private.npz","SELECTED_ACTIONS.private.json","JOURNAL.json","PREPARATION.json"):
            bb=(original_root/"result"/name).read_bytes();pin=manifest[name];assert len(bb)==pin["bytes"] and sha(bb)==pin["sha256"]
        selection=json.loads((original_root/"result/SELECTED_ACTIONS.private.json").read_text())
        first=selection[0];assert first["choices"]==[1,5]
        with np.load(original_root/"result/ROOT_SUBSET.private.npz",allow_pickle=False) as sub:
            keep_rows=sub["original_rows"].copy();selected_ids=sub["selected_global_states"].copy()
        assert [x["global_state"] for x in selection]==selected_ids.tolist()
        qr=parent/"q_stage_v1/result";qm=json.loads((qr/"MANIFEST.json").read_text())
        for name in ("CONSTRAINT_MATRIX.private.npz","CONSTRAINT_META.private.npz","FIXED_POLICY.private.npz","CONTEXTS.private.json"):
            bb=(qr/name).read_bytes();pin=qm[name];assert len(bb)==pin["bytes"] and sha(bb)==pin["sha256"]
        original_A=sparse.load_npz(qr/"CONSTRAINT_MATRIX.private.npz").tocsr()
        meta=np.load(qr/"CONSTRAINT_META.private.npz",allow_pickle=False)
        all_b,all_raw,all_desc,all_rate=[meta[n] for n in ("bounds","margin_free_bounds","descriptors","roundoff_units")]
        assert np.array_equal(keep_rows,np.flatnonzero(~np.isin(all_desc[:,0],selected_ids)))
        A0=original_A[keep_rows];b0=all_b[keep_rows];raw0=all_raw[keep_rows];rate0=all_rate[keep_rows];desc0=all_desc[keep_rows]
        fixed=np.load(qr/"FIXED_POLICY.private.npz",allow_pickle=False)
        source=json.loads((parent/"INPUT_PROVENANCE.private.json").read_text())
        ar=Path(source["archive_path"]).read_bytes();assert sha(ar)==proto["inputs"]["original128_archive_sha256"]
        Bp=(parent/"result/ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz").read_bytes()
        assert sha(Bp)==proto["inputs"]["fixed_B_sha256"]
        Bmodel=json.loads(gzip.decompress(Bp))
        with zipfile.ZipFile(BytesIO(ar)) as archive:
            old=json.loads(gzip.decompress(archive.read("repair/candidates/KEEP.MODEL.json.gz")))
            q0=np.c_[np.asarray(old["network"]["w2"])[:3],np.asarray(old["network"]["b2"])[:3]]
            oldB=np.r_[old["network"]["w2"][3],old["network"]["b2"][3]]
            newB=np.r_[Bmodel["network"]["w2"][3],Bmodel["network"]["b2"][3]]
            R2=sum((F(float(x))**2 for x in q0.flat),F(0))/4
            Bd2=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(newB,oldB)),F(0))
            assert 0<Bd2<R2<1
            gamma=F(100,2**53-100)
            assert gamma*(sum(abs(F(float(x))) for x in q0.flat)+147)+100*(1+gamma)*F(1,2**1074)<EPS
            observations=[json.loads(x) for x in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            prefix=f"repair/confirmation/world_{first['ordinal']:03}/"
            gr=gzip.decompress(archive.read(prefix+"graph.private.json.gz"))
            assert sha(gr)==observations[first["ordinal"]]["graph_sha256"];g=json.loads(gr)
            with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")),allow_pickle=False) as arrays:
                H=arrays["hidden"];assert sha(H.tobytes())==observations[first["ordinal"]]["hidden_sha256"];h=H[first["state"]].copy()
            assert (np.abs(h)<=1).all()
            mask=np.asarray(g["masks"][first["state"]],dtype=bool)
            term=fixed["terminal_scores"][first["global_state"]]
            winner=int(np.asarray([0,4,5])[np.where(mask[[0,4,5]],term,-np.inf).argmax()])
            assert winner==5;T=float(np.where(mask[[0,4,5]],term,-np.inf).max())
        matrices={}
        for action in (1,5):
            rows=[];bounds=[];rates=[];ds=[]
            def add(kind,selected,competitor):
                vector=np.zeros(147)
                if kind==0:vector[(competitor-1)*49:competitor*49]=h;constant=T
                elif kind==1:vector[(selected-1)*49:selected*49]=-h;constant=-T
                else:
                    vector[(selected-1)*49:selected*49]=-h;vector[(competitor-1)*49:competitor*49]=h;constant=0.
                rows.append(vector);bounds.append(constant);rates.append(2 if kind==2 else 1)
                ds.append([first["global_state"],kind,selected,competitor])
            if action==1:
                add(1,1,-1)
                for q in (2,3):
                    if mask[q]:add(2,1,q)
            else:
                for q in (1,2,3):
                    if mask[q]:add(0,-1,q)
            extra=sparse.csr_matrix(np.asarray(rows));er=np.asarray(bounds)
            eb=np.asarray([lower_float(F(float(x))-MARGIN) for x in er])
            matrices[action]=(sparse.vstack((A0,extra),format="csr"),np.r_[b0,eb],np.r_[raw0,er],
                np.r_[rate0,np.asarray(rates,dtype=np.int8)],np.vstack((desc0,np.asarray(ds,dtype=np.int64))),
                np.r_[keep_rows,np.full(len(er),-1,dtype=np.int64)],extra,er)
        write(out/"RECONSTRUCTED_CHILDREN.private.json",{"root_rows":len(b0),"first_state":first,
            "legal_actions":[int(i) for i in np.flatnonzero(mask)],"fixed_terminal_winner":winner,
            "child_extra_rows":{str(a):matrices[a][6].shape[0] for a in (1,5)},
            "joint_radius_squared":str(R2),"remaining_Q_radius_squared":str(R2-Bd2)})
        options={"primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9,"time_limit":30.}
        for action in (1,5):
            budget();folder=out/f"prefix_{action}";folder.mkdir()
            A,b,raw,rate,desc,origins,extra,er=matrices[action]
            t=time.process_time();calls+=1
            sol=linprog(np.r_[np.zeros(147),1.],A_ub=sparse.hstack((A,-np.ones((len(b),1))),format="csr"),
                b_ub=b,bounds=[(None,None)]*147+[(0,None)],method="highs-ds",options=options)
            summary={"prefix":[action],"covered_action_assignments":192,"status":int(sol.status),"success":bool(sol.success),
                "message":str(sol.message),"objective":None if sol.fun is None else float(sol.fun),
                "iterations":int(sol.nit),"LP_cpu_seconds":time.process_time()-t,
                "new_candidate":False,"exact_verified":False,"actual_child_excluded":False}
            if sol.success and sol.fun>0:
                try:
                    support=np.flatnonzero(-sol.ineqlin.marginals>0);assert 0<len(support)<=148
                    dense=A[support].toarray()
                    weights=solve_exact(np.vstack((dense.T,np.ones(len(support)))),[0]*147+[1],budget)
                    cert=exact_certificate(A,b,raw,rate,desc,origins,weights,support,f"fixed prefix[{action}],192 assignments")
                    write(folder/"FARKAS_CERTIFICATE.private.json",cert)
                    np.savez_compressed(folder/"PHASE_I.private.npz",solution=sol.x,support=support,numeric_lambda=-sol.ineqlin.marginals[support])
                    certs[action]=(cert,dict(zip(map(int,support),weights)))
                    summary.update(exact_verified=True,actual_child_excluded=cert["strict_negative"]["roundoff_relaxed"],
                        support=len(support),residuals={k:float(F(v)) for k,v in cert["residuals"].items()},
                        strict_negative=cert["strict_negative"],certificate_sha256=sha((folder/"FARKAS_CERTIFICATE.private.json").read_bytes()))
                except Exception:summary["exact_error"]=traceback.format_exc()
            write(folder/"RESULT.json",summary);summaries.append(summary);print(json.dumps(summary),flush=True)
        algebra={"attempted":False,"root_exact_verified":False,"actual_root_excluded":False}
        if certs:
            # A child with no positive extra-row multiplier is already a root witness.
            rootweights=None
            for action in sorted(certs):
                _,ws=certs[action]
                if all(w==0 for i,w in ws.items() if i>=len(b0)):
                    rootweights={i:w for i,w in ws.items() if i<len(b0)}
                    algebra["construction"]="one child uses only original root rows";break
            if rootweights is None and len(certs)==2:
                e1,e5=matrices[1][6],matrices[5][6];r1,r5=matrices[1][7],matrices[5][7]
                if e1.shape[0]==e5.shape[0]==1 and np.array_equal(e1.toarray(),-e5.toarray()) and F(float(r1[0]))==-F(float(r5[0])):
                    u=certs[1][1].get(len(b0),F(0));w=certs[5][1].get(len(b0),F(0))
                    rootweights={}
                    for i,lam in certs[1][1].items():
                        if i<len(b0):rootweights[i]=rootweights.get(i,F(0))+w*lam
                    for i,lam in certs[5][1].items():
                        if i<len(b0):rootweights[i]=rootweights.get(i,F(0))+u*lam
                    algebra.update(construction="nonnegative exact elimination of opposing singleton rows",
                        child1_extra_multiplier=str(u),child5_extra_multiplier=str(w))
            if rootweights:
                algebra["attempted"]=True
                try:
                    support=sorted(i for i,w in rootweights.items() if w>0);total=sum((rootweights[i] for i in support),F(0));assert total>0
                    weights=[rootweights[i]/total for i in support]
                    cert=exact_certificate(A0,b0,raw0,rate0,desc0,keep_rows,weights,support,"algebraically derived outer root; all8 rows absent")
                    write(out/"ALGEBRAIC_ROOT_CERTIFICATE.private.json",cert)
                    algebra.update(root_exact_verified=True,actual_root_excluded=cert["strict_negative"]["roundoff_relaxed"],
                        support=len(support),residuals={k:float(F(v)) for k,v in cert["residuals"].items()},
                        strict_negative=cert["strict_negative"],certificate_sha256=sha((out/"ALGEBRAIC_ROOT_CERTIFICATE.private.json").read_bytes()))
                except Exception:algebra["error"]=traceback.format_exc()
        write(out/"ALGEBRAIC_ROOT_RESULT.json",algebra)
        complete=all(x["actual_child_excluded"] for x in summaries) or bool(algebra.get("actual_root_excluded"))
        final={"status":"EXACT_CERTIFICATES_EXCLUDE384" if complete else "FIXED_CHILD_CERTIFICATION_PARTIAL_OR_UNPROVEN",
            "children":summaries,"algebraic_root":algebra,"phaseI_LPs":calls,"new_candidate_searches":0,"new_forwards":0,
            "complete384_exclusion_certified":complete,"original_root_timeout_preserved":True,
            "new_worlds":0,"new512_used":False,"cpu_seconds":time.process_time()-before,"wall_seconds":time.monotonic()-wall,
            "protocol_sha256":sha((root/"PROTOCOL.json").read_bytes())}
    except BaseException:
        final={"status":"CERTIFICATE_PREFIX_FAILED_OR_INCOMPLETE","error":traceback.format_exc(),"children":summaries,
            "phaseI_LPs":calls,"new_candidate_searches":0,"new_forwards":0,"complete384_exclusion_certified":False,
            "new_worlds":0,"new512_used":False}
    finally:
        write(out/"RESULT.json",final)
        manifest={str(p.relative_to(out)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in sorted(out.rglob("*")) if p.is_file()}
        write(out/"MANIFEST.json",manifest);print(json.dumps(final),flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]))
