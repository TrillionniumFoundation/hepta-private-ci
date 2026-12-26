"""One saved entropy tape per approved phase; duplicates are retained."""
import hashlib
import os
from common import require

class CountedRng:
    def __init__(self, rng):
        self.rng,self.calls=rng,0
    def choice(self,*args,**kwargs):
        self.calls+=1
        return self.rng.choice(*args,**kwargs)

def sample(np,interfaces,phase,namespace,schedule,put,prior_signatures=frozenset()):
    require(phase in ("train","selection","test") and len(namespace)<=96,
            "PREDECLARED_SAMPLING_PHASE")
    require(all(s in ("iid","ood") and type(i) is int and i>=0 for s,i in schedule),
            "FIXED_PROPOSAL_SCHEDULE")
    tape=os.urandom(16*len(schedule))
    tape_pin=put("ENTROPY.private.bin",tape)
    records=[]
    seen=set()
    choices=0
    for position,(split,index) in enumerate(schedule):
        seed=int.from_bytes(tape[position*16:(position+1)*16],"big")
        raw_rng=np.random.default_rng(seed)
        require(type(raw_rng.bit_generator) is np.random.PCG64,"PCG64")
        rng=CountedRng(raw_rng)
        domain=interfaces.ctx.protocol["train_domain" if split=="iid" else "ood_domain"]
        public=interfaces.draw(
            {"namespace":namespace+"/"+phase,"prior_distances":interfaces.ctx.protocol["prior_distances"]},
            interfaces.ctx,domain,rng,split,index)
        require(rng.calls==6,"ORIGINAL_SIX_PROPOSAL_CHOICES")
        choices+=rng.calls
        signature=interfaces.signature(public)
        digest=hashlib.sha256(signature.encode()).hexdigest()
        require(public["id"]==namespace+"/"+phase+"/"+split+"/"+str(index),"PROPOSAL_ID")
        record={"split":split,"index":index,"tape_block":position,
                "pair_id":index if phase=="test" else None,
                "public":public,"signature_sha256":digest,
                "duplicates_earlier_in_this_phase":digest in seen,
                "overlap_with_prior_new_study_phases":digest in prior_signatures}
        records.append(record)
        seen.add(digest)
    return records,{
        "entropy_acquisitions":1,"tape":tape_pin,"tape_bytes":len(tape),
        "proposals":len(schedule),"rng_choice_calls":choices,
        "duplicates_retained":len(schedule)-len(seen),
        "prior_new_study_overlap":sum(r["overlap_with_prior_new_study_phases"] for r in records),
        "no_rejection_no_resampling_no_seed_tuning":True,
        "global_historical_union_not_available":True,
        "claim":"new independent IID draws conditional on the declared entropy/generator assumptions, not guaranteed unseen worlds",
        "randomness_not_proved_by_artifact_hashes":True,
        "proposal_identity":interfaces.proposal_identity,
    }
