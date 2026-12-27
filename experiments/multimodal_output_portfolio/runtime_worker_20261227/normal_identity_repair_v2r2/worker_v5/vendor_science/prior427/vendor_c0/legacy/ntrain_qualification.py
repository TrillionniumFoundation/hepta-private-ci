"""Six small new aggregation/menu/report cases; zero owner/model/bank construction."""
from fractions import Fraction as Q
import json
import struct
import numpy as np
import natural400_objective as objective
import hard_acceptance as hard
import ntrain_menu as menu
from ntrain_receipts import json_words
from n4_fraction import decode

NAMES=("pooled_context_value_and_tilt","below_B_checkpoint_not_deployment",
 "matched_static_survives_dynamic_refusal","proposal_and_owner_mismatch_refused",
 "exact_report_Fraction_and_signed_zero","unsupported_report_values_refused")

def fake(ce,ndu,owner,role):
    # Explicit scalar contract fixtures, never tree/owner provenance.
    return hard.report({"scope":"actual_hard","arithmetic":"reported_binary64_values",
        "comparison_contract":"synthetic-scalar-contract-only",
        "deployment_contract":"synthetic-"+role,"generator_identity":owner,
        "payload_manifest":"synthetic-fixture-not-an-emission","role":role,
        "ce":(Q(ce),)*2,"ndu":(Q(ndu),)*2})

def run(m):
    cases=[]
    def retain(name,value,passed):
        capture=m.keep("new_pure_"+name,value)
        row={"case":name,"passed":bool(passed),"returned_evidence":capture}
        m.store.event("pure_training_case",row);cases.append(row)
        if not passed:raise AssertionError("New pure training case failed: "+name)
    def refused(fn):
        try:fn()
        except (ValueError,TypeError,OverflowError) as e:
            return {"type":type(e).__name__,"message":str(e)}
        return None
    values=np.array([-.12,.21,.03,.54,.18,-.07,.63,.31],dtype="<f8")
    locals_=[objective._context(values[2*i:2*i+2]) for i in range(4)]
    root,outer=objective._context(np.array([a for a,b in locals_],dtype="<f8"))
    direct,tilt=objective._context(values)
    chain=np.concatenate([outer[i]*locals_[i][1] for i in range(4)])
    error=float(np.max(np.abs(chain-tilt)))
    retain(NAMES[0],{"eight":values,"local":locals_,"root":root,"direct":direct,
        "chain":chain,"direct_tilt":tilt,"bound":1e-13,"actual_context_calls":6},
        abs(root-direct)<=1e-13 and error<=1e-13)
    B=fake(Q(1,2),Q(1,2),"old","static")
    inc={"static":B,"dynamic":fake(Q(2,5),Q(2,5),"old","dynamic")}
    trials=tuple({"static":fake(Q(1,2),Q(1,2),"t"+str(i),"static"),
                  "dynamic":fake(Q(41+i,100),Q(41+i,100),"t"+str(i),"dynamic")} for i in range(3))
    r=menu.menu(B,inc,trials)
    retain(NAMES[1],r,r["training_trial"]==2 and r["selected_name"]=="historical_static_B"
        and not r["rows"][8]["historical_feasible"])
    other=tuple({"static":fake(Q(3,5) if i==0 else Q(1,2),Q(3,5) if i==0 else Q(1,2),"s"+str(i),"static"),
                  "dynamic":fake(Q(39,100),Q(39,100),"s"+str(i),"dynamic")} for i in range(3))
    r=menu.menu(B,inc,other)
    retain(NAMES[2],r,r["training_trial"]==0 and r["selected_name"]=="trial0_static"
        and r["selected_role"]=="static")
    a=refused(lambda:hard.report({**B,"scope":"gaussian_proposal"}))
    broken=[dict(x) for x in trials];broken[0]["static"]={**broken[0]["static"],"generator_identity":"wrong"}
    b=refused(lambda:menu.menu(B,inc,broken))
    retain(NAMES[3],{"proposal":a,"owner":b},a is not None and b is not None)
    words={"positive":Q(17,31),"negative":Q(-7,19),"zero":Q(0),"pluszero":0.0,"minuszero":-0.0}
    raw=json.dumps(json_words(words),sort_keys=True,allow_nan=False).encode()
    parsed=json.loads(raw);restored={k:decode(parsed[k]) for k in ("positive","negative","zero")}
    retain(NAMES[4],{"original":words,"raw":raw,"decoded":parsed},
        all(restored[k]==words[k] for k in restored)
        and struct.pack("<d",parsed["pluszero"])==struct.pack("<d",0.0)
        and struct.pack("<d",parsed["minuszero"])==struct.pack("<d",-0.0))
    errors=tuple(refused(lambda value=v:json_words(value)) for v in
        (np.zeros(2,dtype="<f8"),{():Q(1)},float("inf"),Q(1<<4096)))
    retain(NAMES[5],{"errors":errors,"attempts":4},all(x is not None for x in errors))
    return {"passed":True,"case_names":list(NAMES),"cases":cases,"groups":6,
        "actual_context_calls":6,"menu_attempted":3,"menu_returned":2,"menu_refusal_attempts":1,
        "report_refusal_attempts":5,"models":0,"bank_reads":0,"Gaussian_draws":0,
        "old_storage_qualification_replays":0}
