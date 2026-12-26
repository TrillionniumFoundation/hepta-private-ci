"""Original recorded A word contract; no reference head or value calculation."""
import hashlib,math,struct
from common import need,parse,canonical,identity,gunzip
from audit_view import public_view,state_view,initial_state
from limits import TOTAL_STATES

def word(x):
    need(type(x) in (float,int) and math.isfinite(x),"finite original numeric F64")
    y=float(x);need(type(x) is not int or int(y)==x,"exact integer to F64")
    return struct.pack("<d",y)
def first(scores,mask):
    need(len(scores)==len(mask)==6 and all(type(x) is bool for x in mask) and any(mask),
         "six-action actual mask")
    best=None
    for a in range(6):
        if mask[a] and (best is None or scores[a]>scores[best]):best=a
    return best
def parent(raw,pin,cost):
    cost["parent_gzip_decodes_started"]+=1
    model=parse(gunzip(raw))
    cost["parent_gzip_decodes_completed"]+=1
    need(identity(canonical(model))==pin and model["schema"]=="joint-policy-v1"
         and model["head_dimensions"]==[85,48,4] and model["public_dimensions"]==43
         and model["family"]!="gru" and model["n_grid"]==31,
         "complete fixed non-GRU A canonical identity and layout")
    return model
def load_world(reader,w,cost,check):
    x=reader.take(w+"/INPUTS");old=reader.take(w+"/FORWARD");summary=reader.take(w+"/SUMMARY")
    cost["original_raw_graph_objects_JSON_decoded"]+=2
    n=len(x["states"])
    need(x["schema"]=="additional-frozen-fit53-new-graph-v1" and
         set(x)=={"schema","public","states","masks","raw","state_keys"}
         and 0<n<=1024 and n==len(x["masks"])==len(x["state_keys"])==summary["states"],
         "whole fixed original world extent")
    need(set(x["raw"])=={"learned","independent"}
         and canonical(x["states"][0])==canonical(initial_state()),"original initial state/two retained laws")
    need(identity(canonical(x["public"]))["sha256"]==summary["public_sha256"]
         and identity(canonical(x["state_keys"]))["sha256"]==summary["state_order_sha256"],
         "original public and state order")
    need(old["complete_original_predict_calls"]==4*n and old["first_legal_index_tie"] is True,
         "complete retained original predict owner")
    ss=old["scores"]["A"];aa=old["actions"]["A"]
    need(len(ss)==len(aa)==len(old["returned_belief"]["A"])==len(old["returned_logit"]["A"])==n,
         "complete original A output vectors")
    need(type(old["returned_representation_sha256"]["A"]) is str
         and len(old["returned_representation_sha256"]["A"])==64,"original mass-bank digest")
    score_h=hashlib.sha256();act_h=hashlib.sha256();mask_h=hashlib.sha256()
    pkey=public_view(x["public"])
    for i,s in enumerate(x["states"]):
        if i%16==0:check()
        need(canonical(s).decode()==x["state_keys"][i],"original state-key identity")
        _,mask,_=state_view(x["public"],s,pkey)
        need(list(mask)==x["masks"][i],"source-derived original legal mask")
        need(len(ss[i])==6 and type(aa[i]) is int and 0<=aa[i]<6,"old six-score/action shape")
        words=[word(v) for v in ss[i]]
        need(words[0]==bytes(8) and first(ss[i],mask)==aa[i],"retained first-index A action")
        word(old["returned_belief"]["A"][i]);word(old["returned_logit"]["A"][i])
        need(0<=old["returned_belief"]["A"][i]<=1,"retained belief domain")
        score_h.update(b"".join(words));act_h.update(struct.pack("<q",aa[i]))
        mask_h.update(bytes(mask))
    need(score_h.hexdigest()==summary["full_forward"]["scores_sha256"]["A"]
         and act_h.hexdigest()==summary["full_forward"]["actions_sha256"]["A"]
         and mask_h.hexdigest()==summary["mask_sha256"],"original complete score/action/mask hashes")
    cost["worlds_loaded"]+=1;cost["retained_state_rows_validated"]+=n
    need(cost["retained_state_rows_validated"]<=TOTAL_STATES,"fixed original state count")
    return x,old,summary
def actual_words(np,r,old,index,mask,cost):
    cost["actual_A_row_gate_started"]+=1
    q=np.asarray(r["q"],dtype="<f8")
    need(q.shape==(6,) and np.isfinite(q).all(),"finite complete actual six-score output")
    qb=q.tobytes()
    b=word(r["belief"]);l=word(r["logit"])
    need(0<=float(r["belief"])<=1,"actual belief domain")
    expected=b"".join(word(z) for z in old["scores"]["A"][index])
    a=first(q.tolist(),mask)
    need(qb==expected and a==old["actions"]["A"][index]
         and b==word(old["returned_belief"]["A"][index])
         and l==word(old["returned_logit"]["A"][index]),
         "zero-tolerance actual A score/action/belief/logit word gate")
    cost["actual_A_row_gate_passed"]+=1
    cost["actual_A_score_words_compared"]+=6
    cost["actual_A_belief_logit_words_compared"]+=2
    cost["actual_A_actions_compared"]+=1
    return qb,b,l,a
