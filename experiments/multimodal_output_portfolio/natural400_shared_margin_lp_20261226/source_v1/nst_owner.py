"""Materialize j=1 ASCII94x17 only; actual hard output still decides."""
import math
import natural400_heads as heads
from nhp_owner import with_head
from npe_restore import prior_change

def materialize(original,proposal,feature_words,labels):
    original.validate()
    if (type(proposal) is not dict or proposal.get("status")!="F64_WORD_PROPOSAL"
            or proposal.get("position")!=1 or proposal.get("source_feature_words")!=feature_words
            or proposal.get("labels")!=labels or proposal.get("parameter_words")!=1598
            or proposal.get("desired_real_winners") is not True):
        raise ValueError("Successful word proposal for the canonical request")
    rows=proposal["edited_rows"]
    if type(rows) is not tuple or len(rows)!=94:raise ValueError("Complete94 rows")
    weights=tuple(a.copy() for a in original.head_owner.weights)
    biases=tuple(a.copy() for a in original.head_owner.biases);edits=[]
    for c,row in enumerate(rows,33):
        if (row.get("ascii")!=c or row.get("flattened_output_row")!=257+c
                or type(row.get("weight16_words")) is not tuple
                or len(row["weight16_words"])!=16):
            raise ValueError("Original exact16+1 ASCII layout")
        values=[]
        for word in (*row["weight16_words"],row["bias_word"]):
            if type(word) is not str or not 0<len(word)<=32:
                raise ValueError("Canonical F64 proposal string")
            x=float.fromhex(word)
            if not math.isfinite(x) or abs(x)>4 or x.hex()!=word:
                raise ValueError("Original F64 head box/canonical word")
            values.append(x)
        weights[0][257+c,:]=values[:16];biases[0][257+c]=values[16]
        if (tuple(float(x).hex() for x in weights[0][257+c])!=row["weight16_words"]
                or float(biases[0][257+c]).hex()!=row["bias_word"]):
            raise ValueError("Stored words including signed zero differ")
        edits.append({"ascii":c,"weight_words":row["weight16_words"],"bias_word":row["bias_word"]})
    candidate=with_head(original,heads.make_owner(weights,biases))
    change=prior_change(original,candidate,1)
    if not change["passed"]:raise ValueError("A word outside1598 authorized slots changed")
    return {"candidate":candidate,"owner_change":change,"edits":tuple(edits),
            "actual_owner_constructed":True,"candidate_not_adopted":True,
            "mathematical_witness_is_not_machine_argmax_guarantee":True}
