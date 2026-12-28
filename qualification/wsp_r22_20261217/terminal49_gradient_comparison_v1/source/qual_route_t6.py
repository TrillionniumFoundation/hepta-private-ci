"""T6-only Belief routing; original Q/STOP and every earlier score remain original."""
import math,struct
from projection import need,fword

DEADLINE_MASK=[True,False,False,False,True,True]
def first_legal(scores,mask):
    need(type(mask) is list and len(mask)==6 and all(type(x) is bool for x in mask)
         and any(mask),"six original legal-mask fields")
    need(type(scores) is list and len(scores)==6,"six original scores")
    for x in scores:fword(x)
    best=next(i for i,v in enumerate(mask) if v)
    for j in range(best+1,6):
        if mask[j] and scores[j]>scores[best]:best=j
    return best
def terminal_pair(p):
    fword(p);need(0<=p<=1,"finite raw probability, no recalibration")
    put=1-2*p;call=2*p-1
    need(math.isfinite(put) and math.isfinite(call) and put==-call,
         "terminal value anti-symmetry")
    # Both zeros are permitted to be +0 at p=1/2. Negated bit strings are not claimed.
    return put,call
def route_t6(original,branch_result,tick,mask):
    need(type(tick) is int and 0<=tick<=6,"fixed original tick")
    q=original["q"];need(type(q) is list and len(q)==6,"complete original score list")
    old=[fword(v) for v in q]
    need(old[0]==bytes(8),"complete original A with +0 STOP")
    original_action=first_legal(q,mask)
    fword(original["belief"]);fword(original["logit"])
    need(0<=original["belief"]<=1,"original belief domain")
    p=branch_result["belief"];fword(p);need(0<=p<=1,"branch probability")
    scores=list(q)
    if tick==6:
        need(mask==DEADLINE_MASK,"unchanged T6 legal mask")
        scores[4],scores[5]=terminal_pair(p)
    need([fword(x) for x in scores[:4]]==old[:4],"original STOP and Q words")
    action=first_legal(scores,mask)
    if tick!=6:
        need([fword(x) for x in scores]==old and action==original_action,
             "every prefix score and action remains A")
    return {"schema":"CB85-independent-Belief-T6-route-v1","mode":branch_result["mode"],
      "scores":scores,"action":action,"original_action":original_action,
      "branch_belief":p,"branch_logit":branch_result["logit"],
      "original_neural_belief":original["belief"],
      "routed_belief":p if tick==6 else original["belief"],
      "routed_logit":branch_result["logit"] if tick==6 else original["logit"],
      "branch_used":tick==6,"original_Q_and_STOP_words_equal":True,
      "prefix_score_action_words_equal":tick!=6,
      "terminal_pair_antisymmetry_checked":tick==6,
      "weight_edit_applied_to_shared_Q":False}
