"""One exact native fixed-support solve and complete original-label alias audit."""
from pathlib import Path
from fractions import Fraction as F
from io import BytesIO
import collections,gzip,hashlib,json,math,os,resource,shutil,struct,sys,time,traceback,zipfile
C0,W0=time.process_time(),time.monotonic()
import numpy as np
IC,IW=time.process_time()-C0,time.monotonic()-W0

def sha(b):return hashlib.sha256(b).hexdigest()
def file_sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def write(p,v):
    b=(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return sha(b)
def xf(v):return F(*float(v).as_integer_ratio())
def approximate(q):
    try:v=float(q)
    except OverflowError:return None
    return v if math.isfinite(v) else None
def solve_once(A,b,budget):
    n=50;rows=[list(row)+[rhs] for row,rhs in zip(A,b)];rank=0;pivots=[]
    for col in range(n):
        budget()
        pivot=next((j for j in range(rank,n) if rows[j][col]),None)
        if pivot is None:continue
        rows[rank],rows[pivot]=rows[pivot],rows[rank]
        v=rows[rank][col];rows[rank]=[x/v for x in rows[rank]]
        for j in range(n):
            if j!=rank and rows[j][col]:
                f=rows[j][col];rows[j]=[u-f*v for u,v in zip(rows[j],rows[rank])]
        pivots.append(col);rank+=1
    consistent=not any(all(x==0 for x in row[:n]) and row[-1]!=0 for row in rows)
    if rank!=n or not consistent:return None,{"rank":rank,"consistent":consistent,"unique":False}
    out=[F(0)]*n
    for row,col in enumerate(pivots):out[col]=rows[row][-1]
    return out,{"rank":rank,"consistent":True,"unique":True}

def main(root):
    src=Path(__file__).resolve().parent
    proto=json.loads((src/"PROTOCOL.json").read_text())
    out=root/"execution_v1";out.mkdir(mode=0o700,exist_ok=False)
    phase="source_and_artifact_authentication"
    counts={"new_neural_backend_forwards":0,"new_readout_evaluations":0,"numerical_LP_calls":0,
            "exact_rational_linear_solves":0,"new_Bellman_DPs":0,"new_checkpoints":0,
            "original_label_rows":0,"fixed_support_rows":50,"original_coordinate_checks":0,
            "native_original_coefficient_checks":0,"native_recovered_coefficient_checks":0}
    def budget():
        assert time.process_time()-C0<=proto["resources"]["CPU_seconds"],"CPU bound"
        assert time.monotonic()-W0<=proto["resources"]["wall_seconds"],"wall bound"
        assert shutil.disk_usage(root).free>=proto["resources"]["minimum_free_bytes"],"disk reserve"
    try:
        freeze=json.loads((root/"SOURCE_FREEZE.json").read_text())
        for name,pin in freeze["files"].items():assert file_sha(src/name)==pin
        assert np.__version__==proto["numpy"] and sys.flags.optimize==0 and sys.byteorder=="little"
        blobs={}
        for name,pin in proto["inputs"].items():
            p=Path(pin["path"]);b=p.read_bytes()
            assert len(b)==pin["bytes"] and sha(b)==pin["sha256"],name
            blobs[name]=b
        cert=json.loads(blobs["old_certificate"])
        assert cert["exact_certificate_valid"] and len(cert["support"])==50
        support=cert["support"];old_lambda=[F(x["lambda_exact"]) for x in support]
        assert len({r["row"] for r in support})==50 and all(x>0 for x in old_lambda)
        assert sum(old_lambda,F(0))==1
        assert json.loads(blobs["old_audit_result"])["status"]=="EXACT_NON_SEPARABILITY_INDEPENDENTLY_VERIFIED"
        partition=json.loads(blobs["partition_result"])
        assert partition["status"]=="COMPLETE_EXACT_PARTITION_AUDIT" and partition["states"]==59256
        pm=json.loads(blobs["partition_manifest"])
        for alias,name in (("keys","PARTITION_KEYS.private.npz"),("assignments","STATE_PARTITIONS.private.npz"),
                           ("partition_result","RESULT.json")):
            p=proto["inputs"][alias];assert pm[name]=={"bytes":p["bytes"],"sha256":p["sha256"]}
        with np.load(BytesIO(blobs["keys"]),allow_pickle=False) as a:
            assert set(a.files)=={"old_keys","native_keys"}
            old_keys=a["old_keys"].copy();native_keys=a["native_keys"].copy()
        with np.load(BytesIO(blobs["assignments"]),allow_pickle=False) as a:
            assignments=a["assignments"].copy()
            assert list(a["columns"])==["world","old_state","native_state","old_group","native_group","legal_mask"]
        assert old_keys.dtype==native_keys.dtype==np.dtype("uint8")
        assert old_keys.shape==(52226,393) and native_keys.shape==(51946,393)
        assert assignments.shape==(59256,6) and assignments.dtype==np.dtype("uint32")
        capsule=Path(proto["capsule"]["path"])
        assert capsule.stat().st_size==proto["capsule"]["bytes"]
        assert file_sha(capsule)==proto["capsule"]["sha256"]
        manifest=json.loads(blobs["capsule_manifest"])
        row_to_support={r["row"]:j for j,r in enumerate(support)}
        old_H=[None]*50;new_H=[None]*50;labels=[None]*50;identities=[None]*50
        label_mask=np.zeros(51946,dtype=np.uint8);all_labels=np.zeros(59256,dtype=np.int8)
        offset=0;ties=0;phase="authenticated_native_rows_and_complete_label_groups"
        with zipfile.ZipFile(capsule) as z:
            assert sorted(z.namelist())==sorted(manifest["members"]) and len(z.namelist())==257
            def member(name):
                b=z.read(name);pin=manifest["members"][name]
                assert len(b)==pin["bytes"] and sha(b)==pin["sha256"]
                return b
            obs=[json.loads(x) for x in member("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            for world in range(128):
                budget();prefix=f"repair/confirmation/world_{world:03}/"
                raw=gzip.decompress(member(prefix+"graph.private.json.gz"))
                assert sha(raw)==obs[world]["graph_sha256"]
                g=json.loads(raw);n=len(g["states"])
                with np.load(BytesIO(member(prefix+"arrays.private.npz")),allow_pickle=False) as a:
                    H=a["hidden"].copy()
                assert H.shape==(n,49) and H.dtype==np.dtype("float64") and np.isfinite(H).all()
                table=assignments[offset:offset+n]
                assert np.all(table[:,0]==world) and np.array_equal(table[:,1],np.arange(n))
                assert len(g["posterior"])==len(g["masks"])==n
                for state,p in enumerate(g["posterior"]):
                    s=offset+state
                    assert math.isfinite(p) and 0<=p<=1
                    if p==0.5:ties+=1;continue
                    y=1 if p>0.5 else -1
                    oi,ni,mask=map(int,table[state,3:6])
                    assert 0<=oi<52226 and 0<=ni<51946
                    actual_mask=sum(1<<j for j,b in enumerate(g["masks"][state]) if b)
                    assert mask==actual_mask==int(old_keys[oi,-1])==int(native_keys[ni,-1])
                    assert H[state].astype("<f8",copy=False).tobytes()==old_keys[oi,:392].tobytes()
                    all_labels[s]=y;label_mask[ni]|=1 if y==1 else 2
                    counts["original_label_rows"]+=1
                    if s in row_to_support:
                        j=row_to_support[s];ident={"world":world,"state":state,"y":y,"posterior_hex":float(p).hex()}
                        assert ident==support[j]["identity"]
                        hn=struct.unpack("<49d",native_keys[ni,:392].tobytes())
                        assert all(math.isfinite(v) and abs(v)<=1 for v in hn) and hn[-1]==1
                        assert H[state,-1]==1
                        old_H[j]=tuple(map(float,H[state]));new_H[j]=hn;labels[j]=y
                        identities[j]={"original":ident,"row":s,"old_group":oi,"native_group":ni,"legal_mask":mask,
                                       "native_feature_sha256":sha(native_keys[ni,:392].tobytes())}
                offset+=n
        assert offset==59256 and ties==0 and all(r is not None for r in new_H)
        assert counts["original_label_rows"]==59256 and np.all(label_mask!=0)
        conflict_ids=list(map(int,np.flatnonzero(label_mask==3)))
        members={i:[] for i in conflict_ids}
        for s,row in enumerate(assignments):
            ni=int(row[4])
            if ni in members:members[ni].append({"row":s,"world":int(row[0]),"state":int(row[1]),"y":int(all_labels[s])})
        write(out/"NATIVE_ORIGINAL_LABEL_GROUPS.private.json",{
            "groups":51946,"conflict_groups":len(conflict_ids),
            "complete_conflicts":[{"native_group":i,"key_hex":native_keys[i].tobytes().hex(),"members":members[i]} for i in conflict_ids],
            "no_witness_truncation":True,"labels":"original stored raw-own-law posterior, not newly normalized native labels"})
        phase="one_fixed_support_exact_system"
        original_sums=[sum((a*y*xf(h[j]) for a,y,h in zip(old_lambda,labels,old_H)),F(0)) for j in range(49)]
        assert all(x==0 for x in original_sums);counts["original_coordinate_checks"]=49
        changed_sums=[sum((a*y*xf(h[j]) for a,y,h in zip(old_lambda,labels,new_H)),F(0)) for j in range(49)]
        counts["native_original_coefficient_checks"]=49
        A=[[F(y)*xf(h[j]) for y,h in zip(labels,new_H)] for j in range(49)]+[[F(1)]*50]
        b=[F(0)]*49+[F(1)]
        counts["exact_rational_linear_solves"]+=1
        recovered,linear=solve_once(A,b,budget)
        valid=False;sums=None;total=None;positive=None;negative=None;drift=None
        if recovered is not None:
            # Rebuild all identities directly from extracted words, not elimination state.
            sums=[sum((a*y*xf(h[j]) for a,y,h in zip(recovered,labels,new_H)),F(0)) for j in range(49)]
            total=sum(recovered,F(0))
            assert all(v==0 for v in sums) and total==1
            counts["native_recovered_coefficient_checks"]=49
            positive=sum((a for a,y in zip(recovered,labels) if y==1),F(0))
            negative=sum((a for a,y in zip(recovered,labels) if y==-1),F(0))
            assert positive==negative==F(1,2)
            valid=all(x>=0 for x in recovered)
            drift=sum((abs(a-b) for a,b in zip(old_lambda,recovered)),F(0))
        np.savez_compressed(out/"FIXED_SUPPORT_WORDS.private.npz",native_H=np.asarray(new_H,dtype="<f8"),
                            original_H=np.asarray(old_H,dtype="<f8"),labels=np.asarray(labels,dtype=np.int8))
        write(out/"FIXED_SUPPORT_RECOVERY.private.json",{
            "complete_50_input_rows":identities,"original_lambda_exact":list(map(str,old_lambda)),
            "original_coordinate_sums_exact":list(map(str,original_sums)),
            "native_sums_using_original_lambda_exact":list(map(str,changed_sums)),
            "recovered_lambda_exact":None if recovered is None else list(map(str,recovered)),
            "recovered_coordinate_sums_exact":None if sums is None else list(map(str,sums)),
            "recovered_total_exact":None if total is None else str(total),
            "positive_mass_exact":None if positive is None else str(positive),
            "negative_mass_exact":None if negative is None else str(negative),
            "lambda_L1_change_exact":None if drift is None else str(drift),
            "linear_system":linear,"valid_nonnegative_certificate":valid})
        assert file_sha(capsule)==proto["capsule"]["sha256"]
        assert sum(p.stat().st_size for p in out.rglob("*") if p.is_file())<=proto["resources"]["artifact_bytes"]
        budget()
        result={"schema":proto["schema"],"status":"NATIVE_CAPTURE_REAL_AFFINE_NONSEPARABILITY_CERTIFIED" if valid else "NATIVE_FIXED_SUPPORT_RECOVERY_UNPROVEN",
                "source_commit":freeze["commit"],"states":59256,"native_groups":51946,"labels_tied":ties,
                "original_label_conflict_groups_in_native_partition":len(conflict_ids),
                "original_label_conflict_states":sum(map(len,members.values())),
                "arbitrary_deterministic_H49_mask_classifier_obstruction":len(conflict_ids)>0,
                "fixed_support_rows":50,"recovered":linear,
                "original_lambda_native_nonzero_coordinates":sum(x!=0 for x in changed_sums),
                "original_lambda_native_max_abs_residual":approximate(max(map(abs,changed_sums))),
                "new_negative_coefficients":None if recovered is None else sum(x<0 for x in recovered),
                "new_zero_coefficients":None if recovered is None else sum(x==0 for x in recovered),
                "new_positive_coefficients":None if recovered is None else sum(x>0 for x in recovered),
                "valid_nonnegative_certificate":valid,"lambda_L1_change":None if drift is None else approximate(drift),
                "scope":proto["scope"],"counts":counts.copy(),"CPU_seconds":time.process_time()-C0,
                "wall_seconds":time.monotonic()-W0,"import_CPU_seconds":IC,"import_wall_seconds":IW,
                "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "new_worlds":0,"fresh512_accessed":False,"final1024_accessed":False,"production_adoption":False}
        write(out/"RESULT.json",result)
    except BaseException:
        result={"status":"FAILED_PREFIX_PRESERVED","phase":phase,"error":traceback.format_exc(),
                "counts":counts,"CPU_seconds":time.process_time()-C0,"wall_seconds":time.monotonic()-W0}
        write(out/"FAILURE.json",result)
    m={str(p.relative_to(out)):{"bytes":p.stat().st_size,"sha256":file_sha(p)} for p in sorted(out.rglob("*")) if p.is_file()}
    write(out/"MANIFEST.json",m)
    print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    return 1 if result["status"]=="FAILED_PREFIX_PRESERVED" else 0
if __name__=="__main__":
    os.umask(0o077)
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
