"""Pure HOST proposal: rejected edits return the exact original F32 bytes.

Held-out episodes never enter the solver. Their expected actions and retention
checks are supplied before fitting. Episode separation is checked here; truthful
effect labels and independent episode provenance remain the caller's duty.
No file, model owner, phone state or deployment configuration is mutated.
"""
import hashlib
import math
import struct

import masked_readout as m


def propose_edit(original, features, targets, mask, protection, *,
                 training_episode_ids, validation, max_stored_update_norm, ridge=m.RIDGE):
    """Return (selected_bytes, report); rejection selects original byte-for-byte.

    Each validation row has episode_id, features (71), expected_head,
    candidate_heads, minimum_score, minimum_margin, and protected_heads.
    Validation protects stored-F32 CPU scores, not device numerical behavior.
    """
    m.need(type(original) is bytes and len(original)==4*m.HEADS*m.FEATURES,
           "ORIGINAL_READOUT_BYTES")
    flat=struct.unpack("<1988f",original)
    m.need(all(math.isfinite(v) for v in flat),"ORIGINAL_READOUT_FINITE_F32")
    before=[list(flat[i*m.FEATURES:(i+1)*m.FEATURES]) for i in range(m.HEADS)]
    original_sha=hashlib.sha256(original).hexdigest()
    report={"schema":"hepta.phone-stem.checked-host-edit.v2",
      "accepted":False,"original_sha256":original_sha,
      "selected_sha256":original_sha,"candidate_sha256":None,
      "business_adoption_allowed":False,"device_validated":False,
      "phone_calls":0,"writes_applied":0,"heldout_rows_used_for_fit":0,
      "generalization_claimed":False,"max_stored_update_norm":None,
      "stored_update_norm":None,"update_budget_basis":"actual-f32-byte-readback-delta-l2"}
    try:
        m.need(m.finite(max_stored_update_norm) and max_stored_update_norm>0,
               "POSITIVE_FINITE_STORED_UPDATE_BUDGET")
        report["max_stored_update_norm"]=float(max_stored_update_norm)
        m.need(type(training_episode_ids) in (list,tuple)
               and len(training_episode_ids)==len(features)
               and all(type(v) is str and 0<len(v)<=128 for v in training_episode_ids),
               "TRAINING_EPISODE_IDENTITIES")
        training_ids=frozenset(training_episode_ids)
        m.need(type(validation) in (list,tuple) and 1<=len(validation)<=512,
               "BOUNDED_HELDOUT_VALIDATION_REQUIRED")
        frozen=[]
        for row in validation:
            m.need(type(row) is dict,"HELDOUT_ROW")
            episode=row.get("episode_id")
            m.need(type(episode) is str and 0<len(episode)<=128,"HELDOUT_EPISODE_ID")
            m.need(episode not in training_ids,"HELDOUT_EPISODE_OVERLAPS_TRAINING")
            x=row.get("features")
            m.matrix([x],m.FEATURES,"HELDOUT_FEATURES71")
            heads=row.get("candidate_heads")
            m.need(type(heads) in (list,tuple) and 2<=len(heads)<=m.HEADS
                   and all(type(h) is int and 0<=h<m.HEADS for h in heads)
                   and len(set(heads))==len(heads),"HELDOUT_CANDIDATE_HEADS")
            expected=row.get("expected_head")
            m.need(type(expected) is int and expected in heads,"HELDOUT_EXPECTED_HEAD")
            score,margin=row.get("minimum_score"),row.get("minimum_margin")
            m.need(m.finite(score) and score>=0 and m.finite(margin) and margin>0,
                   "HELDOUT_SCORE_AND_MARGIN")
            keep=row.get("protected_heads")
            m.need(type(keep) in (list,tuple) and len(keep)<=m.HEADS
                   and all(type(h) is int and 0<=h<m.HEADS for h in keep)
                   and len(set(keep))==len(keep),"HELDOUT_PROTECTED_HEADS")
            frozen.append((episode,list(x),expected,tuple(heads),score,margin,tuple(keep)))
        report["validation_episode_count"]=len({row[0] for row in frozen})
        report["validation_rows"]=len(frozen)
        after,raw,fit=m.masked_edit(before,features,targets,mask,protection,ridge=ridge)
        report["candidate_sha256"]=hashlib.sha256(raw).hexdigest()
        report["fit"]=fit
        m.need(fit["f32_local_fit_pass"],"LOCAL_F32_FIT_OR_PROTECTION_FAILED")
        m.need(m.as_f32(after)[1]==raw,"CANDIDATE_F32_READBACK")
        stored=struct.unpack("<1988f",raw)
        m.need(all(math.isfinite(value) for value in stored),"CANDIDATE_STORED_FINITE_F32")
        # The actual deployed byte delta after F32 rounding is the budget basis.
        stored_update_norm=math.hypot(*(new-old for new,old in zip(stored,flat)))
        m.need(math.isfinite(stored_update_norm),"FINITE_STORED_UPDATE_NORM")
        report["stored_update_norm"]=stored_update_norm
        m.need(stored_update_norm<=max_stored_update_norm,"STORED_UPDATE_NORM_EXCEEDED")
        for h in range(m.HEADS):
            if h not in m.TRAINABLE_HEADS:
                start=h*m.FEATURES*4
                m.need(raw[start:start+m.FEATURES*4]==original[start:start+m.FEATURES*4],
                       "UNTRAINED_HEAD_BYTES_CHANGED")
        evaluated=[]
        for episode,x,expected,heads,min_score,min_margin,keep in frozen:
            old,new=m.outputs(before,[x])[0],m.outputs(after,[x])[0]
            m.need(all(math.isfinite(v) for v in old+new),"FINITE_HELDOUT_SCORES")
            actual_margin=new[expected]-max(new[h] for h in heads if h!=expected)
            delta=max((abs(new[h]-old[h]) for h in keep),default=0.0)
            evaluated.append({"episode_id":episode,"expected_head":expected,
              "before_scores":old,"after_scores":new,
              "minimum_score":min_score,"minimum_margin":min_margin,
              "actual_margin":actual_margin,"max_protected_score_delta":delta,
              "action_pass":new[expected]>=min_score and actual_margin>=min_margin,
              "protection_pass":delta<=m.PROTECTION_ATOL})
        report["heldout"]=evaluated
        m.need(all(row["protection_pass"] for row in evaluated),"HELDOUT_PROTECTION_FAILED")
        m.need(all(row["action_pass"] for row in evaluated),"HELDOUT_ACTION_FAILED")
        report.update(accepted=True,selected_sha256=report["candidate_sha256"],
                      changed=raw!=original,rejection_code=None,
                      original_preserved_on_rejection=None)
        return raw,report
    except m.EditRefused as exc:
        report["rejection_code"]=str(exc)
    except (ValueError,OverflowError,FloatingPointError) as exc:
        report["rejection_code"]="NUMERICAL_RANGE_REJECTED"
        report["numeric_error_type"]=type(exc).__name__
    report.update(changed=False,original_preserved_on_rejection=True)
    return original,report
