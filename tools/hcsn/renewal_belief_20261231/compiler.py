"""One fixed directly authored construction; accepts only the pinned base bytes."""
import hashlib
import numpy as np

from .model import RenewalBelief, BASE_ID, BASE_NPZ_SHA, ARRAYS


def compile_profile(base_raw):
    if hashlib.sha256(base_raw).hexdigest() != BASE_NPZ_SHA:
        raise ValueError("exact preserved original base file required")
    reset = np.full(128,1/128,dtype="<f4")
    clock = np.array([2.**(-m) for j in range(8) for m in range(8) for s in range(2)],dtype="<f4")
    p = np.array([(17+2*j)/32 for j in range(8) for m in range(8) for s in range(2)],dtype="<f4")
    emission = np.zeros((2,128),dtype="<f4")
    emission[1,::2],emission[1,1::2] = p[::2],1-p[1::2]
    emission[0] = 1-emission[1]
    transition = (np.outer(reset.astype(np.float64),clock.astype(np.float64))
                  + np.diag(1-clock.astype(np.float64))).astype("<f4")
    readout = np.zeros((2,128),dtype="<f4")
    readout[0,::2],readout[1,1::2] = 1,1
    model = RenewalBelief(base_raw,branch_prior=np.array([.5,.5],dtype="<f4"),
        reset=reset,clock=clock,transition=transition,emission=emission,readout=readout)
    new_words = sum(getattr(model,name).size for name in ARRAYS)
    base_words = sum(getattr(model.base,name).size for name in ("prior","transition","emission","readout"))
    specification = dict(schema="hepta.fixed-base-renewal-construction.v1",parent_model=BASE_ID,
        base_file_preserved_sha256=BASE_NPZ_SHA,model_id=model.identity,
        direct_construction="p=(17+2*j)/32; r=2^-m; j,m=0..7; uniform128 reset; outer prior=(1/2,1/2)",
        transition="T[u,v]=(1-r[v])*I[u=v]+r[v]*reset[u]",
        state_order="base24 first; renewal j then m then sign(+,-)",
        joint_states=152,renewal_states=128,base_states=24,
        archived_new_f32_words=new_words,preserved_base_f32_words=base_words,
        complete_f32_word_count=new_words+base_words,
        posterior_storage="complete independent normalized branch logs and normalized two-way log mass",
        first_observation_transition=False,terminal_query_advances_clock=False,
        branch_mass_uses_shared_observation_evidence=True,
        raw_new_f32_sha256=hashlib.sha256(b"".join(getattr(model,n).tobytes() for n in ARRAYS)).hexdigest(),
        no_old_hia_coverage_inherited=True,new_native_execution_claim=False,
        architecture_is_posthoc_response=True,parameter_selection_on_previous_panel=False,
        compiler_receives_observations_or_labels=False,task_examples_used_for_weight_fitting=0,
        gradient_steps=0,optimizer_steps=0,gpu_training=False,
        posterior_update_is_gene_edit=False,production_adoption=False)
    return model,specification
