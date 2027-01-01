"""One pre-data prior-only edit in the unchanged stored F32 mass schema."""
from fractions import Fraction
import hashlib
import numpy as np
from quality_contract import require
P_Q16=(39322,49152,58982)
H_Q16=(0,1311,6554,19661)
def ratio(value):
    return Fraction.from_float(float(value))
def exact_json(value):
    return [str(value.numerator),str(value.denominator)]
def derive_prior(parent):
    a=parent.arrays()
    require(float(a["reset"][0])==0. and a["prior"].shape==(12,2),"rho0 parent")
    require(np.all(a["prior"]==a["prior"][0,0]),"original balanced uniform joint prior")
    ps=tuple(Fraction(x,65536) for x in P_Q16)
    hs=tuple(Fraction(x,65536) for x in H_Q16)
    coordinates=[]
    for i,(p,h) in enumerate((p,h) for p in ps for h in hs):
        require([[ratio(x) for x in r] for r in a["transition"][i]]==[[1-h,h],[h,1-h]],"original F32 hazard support")
        require([[ratio(x) for x in r] for r in a["emission"][i]]==[[1-p,p],[p,1-p]],"original F32 emission support")
        coordinates.append((p,h))
    def intervals(nodes,lo,hi):
        b=(lo,)+tuple((x+y)/2 for x,y in zip(nodes,nodes[1:]))+(hi,)
        require(all(x<y for x,y in zip(b,b[1:])),"nonempty Voronoi cells")
        return tuple((b[i],b[i+1],(b[i+1]-b[i])/(hi-lo)) for i in range(len(nodes)))
    pc=intervals(ps,Fraction(1,2),Fraction(1))
    hc=intervals(hs,Fraction(0),Fraction(1,2))
    weights=tuple(pc[i][2]*hc[j][2] for i in range(3) for j in range(4))
    require(sum(weights,Fraction())==1 and all(w>0 for w in weights),"exact pushforward probability")
    targets=tuple(w/2 for w in weights)
    require(all(ratio(float(v))==v for v in targets),"exact F64 staging before one F32 rounding")
    prior=np.asarray([[float(v),float(v)] for v in targets],dtype="<f4")
    stored=tuple(ratio(v) for v in prior[:,0])
    normalizer=2*sum(stored,Fraction())
    marginal=tuple(2*v/normalizer for v in stored)
    tv=sum(abs(x-y) for x,y in zip(marginal,weights))/2
    max_abs=max(abs(x-y) for x,y in zip(stored,targets))
    certificate={"schema":"hepta.continuous-prior.prior-only-mass-edit.v1","parent_model_id":parent.identity,
      "changed_tensor":"prior","stored_shape":[12,2],"stored_dtype":"<f4","independent_hypothesis_mass_controls":12,
      "stored_words":24,"no_stored_log_weights_tensor":True,"log_transform":"unchanged original initial(): F64 log(prior), then original log_total normalization",
      "quantizer":"coordinatewise nearest actual Q16/F32 support; exact midpoint Voronoi cells clipped to [1/2,1] x [0,1/2]; midpoint ties are measure zero",
      "prior_law":"independent continuous uniforms; latent initial plus/minus each 1/2","true_parameters_or_data_used":False,
      "p_cells":[[exact_json(v) for v in cell] for cell in pc],"h_cells":[[exact_json(v) for v in cell] for cell in hc],
      "hypothesis_order":[[exact_json(p),exact_json(h)] for p,h in coordinates],"exact_hypothesis_masses":[exact_json(v) for v in weights],
      "ideal_joint_mass_each_sign":[exact_json(v) for v in targets],"stored_joint_mass_each_sign":[exact_json(v) for v in stored],
      "stored_prior_bytes_sha256":hashlib.sha256(prior.tobytes()).hexdigest(),"stored_prior_normalizer":exact_json(normalizer),
      "exact_normalized_stored_mass_TV_to_pushforward":exact_json(tv),"maximum_stored_mass_absolute_rounding_error":exact_json(max_abs),
      "TV_scope":"exact rational normalization of stored F32 mass; excludes original F64 log/exp normalization error",
      "data_examples":0,"fit_steps":0,"candidate_selection":0,"transition_emission_readout_regime_prior_reset_changed":False}
    return prior,certificate

def construct_prior_edit(parent,RegimeBelief):
    prior,certificate=derive_prior(parent)
    a=parent.arrays()
    edited=RegimeBelief(prior,a["transition"],a["emission"],a["readout"],a["regime_prior"],a["reset"],parent=parent.identity)
    for name in a:
        if name!="prior":require(edited.arrays()[name].tobytes()==a[name].tobytes(),"only stored prior changed")
    require(edited.identity!=parent.identity,"distinct prior-only model identity")
    certificate["edited_model_id"]=edited.identity
    certificate["changed_words"]=[{"tensor":"prior","flat_index":i,"index":[i//2,i%2],"parent_u32":int(a),"edited_u32":int(b)} for i,(a,b) in enumerate(zip(parent.bank.prior.ravel().view("<u4"),edited.bank.prior.ravel().view("<u4"))) if int(a)!=int(b)]
    certificate["changed_word_count"]=len(certificate["changed_words"])
    return edited,certificate

def initial_mass_certificate(state,certificate):
    joint=state.joint
    require(joint.shape==(12,2) and np.isfinite(joint).all() and np.all(joint>0),"actual initial mass domain")
    actual=tuple(ratio(x) for x in joint.ravel())
    targets=tuple(Fraction(*map(int,v)) for v in certificate["ideal_joint_mass_each_sign"])
    target_joint=tuple(v for v in targets for _ in range(2))
    total=sum(actual,Fraction())
    certificate["actual_F64_initial_log_joint"]=state.log_joint.tolist()
    certificate["actual_F64_initial_joint"]=joint.tolist()
    certificate["actual_F64_initial_joint_sha256"]=hashlib.sha256(joint.tobytes()).hexdigest()
    certificate["actual_F64_initial_mass_sum_exact"]=exact_json(total)
    certificate["actual_F64_initial_raw_L1_discrepancy_to_ideal"]=exact_json(sum(abs(x-y) for x,y in zip(actual,target_joint)))
    certificate["exact_normalized_actual_F64_initial_TV_to_ideal"]=exact_json(sum(abs(x/total-y) for x,y in zip(actual,target_joint))/2)
    certificate["actual_initial_TV_note"]="Raw F64 masses may sum a few ulps away from one; raw L1 and exact renormalized TV are distinct."
    return certificate
