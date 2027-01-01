"""Independent saved-only verification of the pre-data prior mass edit."""
from fractions import Fraction
import hashlib,json
import numpy as np
from quality_contract import ARTIFACTS,require,digest
def verify_prior(root,out,weights):
    parent=weights[1];edited=weights[2]
    cert=json.loads((out/"PRIOR_EDIT_CERTIFICATE.json").read_bytes())
    rollback=json.loads((out/"PRIOR_EDIT_ROLLBACK.json").read_bytes())
    parent_raw=(root/"weights"/ARTIFACTS[1][0]).read_bytes()
    edit_raw=(out/"PRIOR_EDIT.npz").read_bytes()
    require(digest(parent_raw)==ARTIFACTS[1][1] and cert["parent_npz_sha256"]==digest(parent_raw) and cert["derived_npz_sha256"]==digest(edit_raw),"edit file provenance")
    require((out/"PRIOR_EDIT_TRANSACTION_RESTORED.npz").read_bytes()==parent_raw,"exact file rollback")
    require(all(rollback[k] is True for k in ("staged","stage_loaded","restored","restore_loaded")) and rollback["parent_sha256"]==digest(parent_raw) and rollback["edited_sha256"]==digest(edit_raw),"saved rollback receipt")
    for key in parent:
        require(parent[key].shape==edited[key].shape,"shape unchanged")
        if key!="prior":require(parent[key].tobytes()==edited[key].tobytes(),"non-prior arrays unchanged")
    require(float(edited["reset"][0])==0 and edited["prior"].shape==(12,2),"prior-only rho0 shape")
    Q=lambda x:Fraction.from_float(float(x))
    J=lambda q:[str(q.numerator),str(q.denominator)]
    ps=sorted(set(Q(e[1,0]) for e in parent["emission"]))
    hs=sorted(set(Q(t[1,0]) for t in parent["transition"]))
    require(len(ps)==3 and len(hs)==4,"fixed Cartesian support")
    weights_exact=[];expected_words=[]
    for i in range(12):
        p=Q(parent["emission"][i,1,0]);h=Q(parent["transition"][i,1,0])
        pi=ps.index(p);hi=hs.index(h)
        p_lo=Fraction(1,2) if pi==0 else (ps[pi-1]+p)/2
        p_hi=Fraction(1) if pi==2 else (p+ps[pi+1])/2
        h_lo=Fraction(0) if hi==0 else (hs[hi-1]+h)/2
        h_hi=Fraction(1,2) if hi==3 else (h+hs[hi+1])/2
        mass=4*(p_hi-p_lo)*(h_hi-h_lo)
        weights_exact.append(mass)
        expected=np.float32(float(mass/2))
        require(all(Q(x)==Q(expected) for x in edited["prior"][i]),"exact F32 prior derivation")
        expected_words.extend((expected,expected))
    require(sum(weights_exact,Fraction())==1 and cert["exact_hypothesis_masses"]==[J(w) for w in weights_exact],"independent Voronoi areas")
    ideal=tuple(w/2 for w in weights_exact for _ in range(2))
    stored=tuple(Q(x) for x in edited["prior"].ravel())
    total=sum(stored,Fraction())
    require(cert["ideal_joint_mass_each_sign"]==[J(w/2) for w in weights_exact] and cert["stored_joint_mass_each_sign"]==[J(Q(x)) for x in edited["prior"][:,0]],"stored/ideal mass identities")
    require(cert["stored_prior_normalizer"]==J(total) and cert["exact_normalized_stored_mass_TV_to_pushforward"]==J(sum(abs(x/total-y) for x,y in zip(stored,ideal))/2),"exact stored prior TV")
    require(cert["maximum_stored_mass_absolute_rounding_error"]==J(max(abs(x-y) for x,y in zip(stored,ideal))),"F32 prior rounding")
    old32=parent["prior"].astype("<f4");new32=edited["prior"].astype("<f4")
    changes=[{"tensor":"prior","flat_index":i,"index":[i//2,i%2],"parent_u32":int(a),"edited_u32":int(b)} for i,(a,b) in enumerate(zip(old32.ravel().view("<u4"),new32.ravel().view("<u4"))) if int(a)!=int(b)]
    require(cert["changed_words"]==changes and cert["changed_word_count"]==len(changes)<=24 and digest(new32.tobytes())==cert["stored_prior_bytes_sha256"],"changed F32 word certificate")
    with np.load(out/"PRIOR_EDIT.npz",allow_pickle=False) as f:
        meta=json.loads(f["metadata"].tobytes())
        require(meta["identity"]==cert["edited_model_id"] and meta["parent"]==ARTIFACTS[1][2],"new research lineage")
        require(set(f.files)==set(parent)|{"metadata"} and all(f[k].dtype==np.dtype("<f4") for k in parent),"unchanged original schema")
        identity=hashlib.sha256(b"hepta.regime-belief-weights.v1")
        for name in ("prior","transition","emission","readout","regime_prior","reset"):
            array=f[name];identity.update(name.encode()+str((array.shape,array.dtype.str)).encode()+array.tobytes())
        require(meta["schema"]=="hepta.regime-belief-weights.v1" and identity.hexdigest()==meta["identity"],"independent edited model identity")
    log=np.log(edited["prior"]);log-=float(np.logaddexp.reduce(log.ravel()))
    joint=np.exp(log)
    require(np.array_equal(log,np.asarray(cert["actual_F64_initial_log_joint"])) and np.array_equal(joint,np.asarray(cert["actual_F64_initial_joint"])) and digest(joint.tobytes())==cert["actual_F64_initial_joint_sha256"],"actual F64 initial normalization")
    actual=tuple(Q(x) for x in joint.ravel());actual_total=sum(actual,Fraction())
    require(cert["actual_F64_initial_mass_sum_exact"]==J(actual_total),"actual F64 sum")
    require(cert["actual_F64_initial_raw_L1_discrepancy_to_ideal"]==J(sum(abs(x-y) for x,y in zip(actual,ideal))),"actual raw L1")
    require(cert["exact_normalized_actual_F64_initial_TV_to_ideal"]==J(sum(abs(x/actual_total-y) for x,y in zip(actual,ideal))/2),"actual normalized TV")
    return {"accepted":True,"exact_pushforward_weights":12,"stored_prior_words":24,"changed_word_count":len(changes),"other_tensors_unchanged":True,"derived_research_npz_sha256":digest(edit_raw),"exact_parent_file_restore":True,"actual_initial_log_joint":log.tolist(),"no_inputs_or_labels_read_by_edit_check":True}
