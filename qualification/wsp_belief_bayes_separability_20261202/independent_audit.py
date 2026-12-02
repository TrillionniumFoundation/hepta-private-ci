"""Independent exact Belief certificate check and fixed-support terminal relocation."""
from pathlib import Path
from fractions import Fraction as F
from io import BytesIO
import collections,gzip,hashlib,json,math,os,resource,shutil,sys,time,traceback,zipfile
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
def exact(x):return F(*float(x).as_integer_ratio())
def key(h,y):return h.astype("<f8",copy=False).tobytes()+bytes([int(y==1)])
def main(root):
    source=Path(__file__).resolve().parent
    protocol=json.loads((source/"AUDIT_PROTOCOL.json").read_text())
    out=root/"independent_audit_v1";out.mkdir(mode=0o700,exist_ok=False)
    phase="authenticate"
    counts={"solver_calls":0,"exact_RREF_calls":0,"neural_backend_forward_calls":0,
            "new_checkpoints":0,"new_value_DPs":0,"original_support":0,"graphs":0,
            "original_array_rows_scanned":0,"exact_coordinate_checks":0}
    def budget():
        assert time.process_time()-C0<=protocol["resources"]["CPU_seconds"],"CPU bound"
        assert time.monotonic()-W0<=protocol["resources"]["wall_seconds"],"wall bound"
        assert shutil.disk_usage(root).free>=protocol["resources"]["minimum_free_bytes"],"disk reserve"
    try:
        seal=json.loads((root/"AUDIT_SOURCE_FREEZE.json").read_text())
        for name,pin in seal["files"].items():assert file_sha(source/name)==pin,name
        assert np.__version__==protocol["numpy"] and sys.byteorder=="little" and sys.flags.optimize==0
        for rel,pin in protocol["parent_files"].items():
            p=root/rel
            assert p.stat().st_size==pin["bytes"] and file_sha(p)==pin["sha256"],rel
        parent_manifest=json.loads((root/"execution_v1/MANIFEST.json").read_text())
        assert set(parent_manifest)==set(protocol["expected_parent_artifacts"])
        for name,pin in parent_manifest.items():
            assert Path(name).name==name
            p=root/"execution_v1"/name
            assert p.stat().st_size==pin["bytes"] and file_sha(p)==pin["sha256"],name
        capsule=(root/protocol["capsule"]).resolve()
        manifest_path=(root/protocol["input_manifest"]).resolve()
        assert capsule.stat().st_size==protocol["capsule_bytes"]
        assert file_sha(capsule)==protocol["capsule_sha256"]
        assert file_sha(manifest_path)==protocol["input_manifest_sha256"]
        manifest=json.loads(manifest_path.read_text())
        certificate=json.loads((root/"execution_v1/EXACT_DUAL_RECOVERY.private.json").read_text())
        support=certificate["support"]
        assert len(support)==50 and len({r["row"] for r in support})==50
        multipliers=[F(r["lambda_exact"]) for r in support]
        assert all(a>0 for a in multipliers) and sum(multipliers,F(0))==1
        needed={r["row"]:i for i,r in enumerate(support)}
        original=[None]*50;terminal_by_key={};all_label_counts=collections.Counter()
        counts["original_support"]=50
        ordinal=0;ties=0
        phase="reconstruct_original_rows"
        with zipfile.ZipFile(capsule) as z:
            assert len(z.namelist())==len(set(z.namelist()))==257
            assert sorted(z.namelist())==sorted(manifest["members"])
            def member(name):
                b=z.read(name);p=manifest["members"][name]
                assert len(b)==p["bytes"] and sha(b)==p["sha256"],name
                return b
            observations=[json.loads(x) for x in member("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            assert len(observations)==128
            for world in range(128):
                budget()
                prefix=f"repair/confirmation/world_{world:03}/"
                b=gzip.decompress(member(prefix+"graph.private.json.gz"))
                assert sha(b)==observations[world]["graph_sha256"]
                g=json.loads(b);counts["graphs"]+=1
                with np.load(BytesIO(member(prefix+"arrays.private.npz")),allow_pickle=False) as a:
                    H=a["hidden"].copy()
                n=len(g["states"])
                assert H.shape==(n,49) and H.dtype==np.dtype("float64")
                assert np.isfinite(H).all() and (np.abs(H)<=1).all() and np.all(H[:,-1]==1)
                assert n==len(g["posterior"])==len(g["masks"])==len(g["terminal"])
                for state in range(n):
                    counts["original_array_rows_scanned"]+=1
                    p=float(g["posterior"][state])
                    assert math.isfinite(p) and 0<=p<=1
                    if p==0.5:ties+=1;continue
                    y=1 if p>0.5 else -1
                    all_label_counts[y]+=1
                    mask=sum(1<<a for a,v in enumerate(g["masks"][state]) if v)
                    assert mask&49==49
                    terminal_only=mask==49
                    ident={"world":world,"state":state,"y":y,"posterior_hex":p.hex()}
                    item={"identity":ident,"global_label_row":ordinal,"domain":observations[world]["domain"],
                          "legal_mask":mask,"terminal_only":terminal_only,
                          "H_sha256":sha(H[state].astype("<f8",copy=False).tobytes()),
                          "terminal_hex":[float(v).hex() for v in g["terminal"][state]]}
                    if ordinal in needed:
                        i=needed[ordinal]
                        assert ident==support[i]["identity"]
                        original[i]={"item":item,"H":H[state].copy()}
                    if terminal_only:
                        terminal_by_key.setdefault(key(H[state],y),item)
                    ordinal+=1
        assert ordinal==59256 and ties==0 and counts["original_array_rows_scanned"]==59256
        assert all(r is not None for r in original)
        phase="independent_exact_convex_hulls"
        positive_mass=sum((a for a,r in zip(multipliers,original) if r["item"]["identity"]["y"]==1),F(0))
        negative_mass=sum((a for a,r in zip(multipliers,original) if r["item"]["identity"]["y"]==-1),F(0))
        coordinates=[];positive_point=[];negative_point=[]
        for j in range(49):
            budget()
            plus=sum((a*exact(r["H"][j]) for a,r in zip(multipliers,original) if r["item"]["identity"]["y"]==1),F(0))
            minus=sum((a*exact(r["H"][j]) for a,r in zip(multipliers,original) if r["item"]["identity"]["y"]==-1),F(0))
            coordinates.append(plus-minus)
            positive_point.append(2*plus);negative_point.append(2*minus)
            assert plus==minus
            counts["exact_coordinate_checks"]+=1
        assert positive_mass==negative_mass==F(1,2)
        assert positive_point==negative_point and positive_point[-1]==1
        assert certificate["exact_certificate_valid"] is True
        assert list(map(F,certificate["coordinate_sums_exact"]))==coordinates
        assert F(certificate["coefficient_sum_exact"])==1
        # No optimizer, subset change, alternative multipliers, or hidden readout here.
        phase="fixed_support_terminal_relocation"
        relocation=[];selected=[];gaps=[];terminal_contract=True
        for i,r in enumerate(original):
            old=r["item"]
            target=terminal_by_key.get(key(r["H"],old["identity"]["y"]))
            relocation.append({"support_ordinal":i,"original":old,"target":target,
                               "exact_H_words_and_label_preserved":target is not None})
            if target is None:continue
            selected.append(target)
            assert target["terminal_only"] and target["legal_mask"]==49
            t=[F(float.fromhex(x)) for x in target["terminal_hex"]]
            p=F(float.fromhex(target["identity"]["posterior_hex"]))
            y=target["identity"]["y"]
            contract=(len(t)==6 and t[0]==0 and t[4]==-t[5] and y*t[5]>0)
            terminal_contract=terminal_contract and contract
            if contract:gaps.append(abs(t[5]))
        all_mapped=len(selected)==50
        conditional_terminal_obstruction=all_mapped and terminal_contract
        bound=min(gaps) if conditional_terminal_obstruction else None
        if conditional_terminal_obstruction:assert bound>0
        write(out/"EXACT_CONVEX_HULL_WITNESS.private.json",{
            "source_certificate_sha256":protocol["parent_files"]["execution_v1/EXACT_DUAL_RECOVERY.private.json"]["sha256"],
            "support":[dict(r["item"],lambda_exact=str(a)) for r,a in zip(original,multipliers)],
            "positive_mass_exact":str(positive_mass),"negative_mass_exact":str(negative_mass),
            "positive_hull_point_exact":list(map(str,positive_point)),
            "negative_hull_point_exact":list(map(str,negative_point)),
            "signed_coordinate_sums_exact":list(map(str,coordinates)),
            "same_point_in_both_label_convex_hulls":True})
        write(out/"TERMINAL_RELOCATION.private.json",{
            "all_50_original_terms_retained":True,"mapping":relocation,
            "mapped":len(selected),"unmapped":50-len(selected),
            "same_original_multipliers":True,
            "exact_original_H_words_and_y":True,
            "terminal_contract_checked_on_all_mapped":terminal_contract,
            "conditional_obstruction_certified":conditional_terminal_obstruction,
            "conditional_worst_state_loss_lower_exact":None if bound is None else str(bound),
            "scope":protocol["terminal_corollary_scope"]})
        domains=collections.Counter(r["item"]["domain"] for r in original)
        source_status=json.loads((root/"execution_v1/RESULT.json").read_text())["status"]
        assert source_status=="NO_STRICT_REAL_AFFINE_SEPARATOR_CERTIFIED"
        assert file_sha(capsule)==protocol["capsule_sha256"]
        assert sum(p.stat().st_size for p in out.rglob("*") if p.is_file())<=protocol["resources"]["artifact_bytes"]
        budget()
        result={"schema":"hepta.belief-oracle-affine-separability.independent-audit.v1",
                "status":"EXACT_NON_SEPARABILITY_INDEPENDENTLY_VERIFIED",
                "source_commit":seal["commit"],"parent_result_sha256":protocol["parent_files"]["execution_v1/RESULT.json"]["sha256"],
                "all_parent_manifest_artifacts_checked":len(parent_manifest),"all_capsule_members_checked":257,
                "states":59256,"all_positive_labels":all_label_counts[1],"all_negative_labels":all_label_counts[-1],
                "support_positive_labels":sum(r["item"]["identity"]["y"]==1 for r in original),
                "support_negative_labels":sum(r["item"]["identity"]["y"]==-1 for r in original),
                "support_domains":dict(domains),"support_worlds":len(set(r["item"]["identity"]["world"] for r in original)),
                "support_original_terminal_only":sum(r["item"]["terminal_only"] for r in original),
                "positive_mass_exact":"1/2","negative_mass_exact":"1/2",
                "all_49_convex_hull_coordinates_exactly_equal":True,
                "terminal_relocation":{"mapped_support":len(selected),"unmapped_support":50-len(selected),
                    "distinct_terminal_states":len(set((r["identity"]["world"],r["identity"]["state"]) for r in selected)),
                    "conditional_obstruction_certified":conditional_terminal_obstruction,
                    "conditional_worst_state_loss_lower_exact":None if bound is None else str(bound),
                    "conditional_worst_state_loss_lower":None if bound is None else float(bound),
                    "scope":protocol["terminal_corollary_scope"]},
                "counts":counts.copy(),"CPU_seconds":time.process_time()-C0,
                "wall_seconds":time.monotonic()-W0,"numpy_import_CPU_seconds":IC,"numpy_import_wall_seconds":IW,
                "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "universal_F64_program_exclusion":False,"arbitrary_full_policy_exclusion":False,
                "new_worlds":0,"fresh512_accessed":False,"final1024_accessed":False,"production_adoption":False}
        write(out/"RESULT.json",result)
    except BaseException:
        result={"status":"FAILED_PREFIX_PRESERVED","phase":phase,"counts":counts,
                "error":traceback.format_exc(),"CPU_seconds":time.process_time()-C0,"wall_seconds":time.monotonic()-W0}
        write(out/"FAILURE.json",result)
    manifest={str(p.relative_to(out)):{"bytes":p.stat().st_size,"sha256":file_sha(p)}
              for p in sorted(out.rglob("*")) if p.is_file()}
    write(out/"MANIFEST.json",manifest)
    print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    return 1 if result["status"]=="FAILED_PREFIX_PRESERVED" else 0
if __name__=="__main__":
    os.umask(0o077)
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
