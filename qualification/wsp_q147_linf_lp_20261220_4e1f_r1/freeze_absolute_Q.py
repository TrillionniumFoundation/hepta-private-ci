"""Freeze exactly the returned absolute Q words; do not add a rounded parent step."""
import copy
from event_io import need,canonical,write_json,read_json,save_npz

def freeze_absolute_Q(np,jc,base,q,private,cost):
    q=np.asarray(q,dtype=np.float64);need(q.shape==(147,) and np.isfinite(q).all(),'Finite absolute Q147')
    candidate=copy.deepcopy(base);theta0=jc.head(base);rows=q.reshape(3,49)
    for j in range(3):candidate['network']['w2'][j]=rows[j,:48].tolist();candidate['network']['b2'][j]=float(rows[j,48])
    restored=copy.deepcopy(candidate)
    for j in range(3):restored['network']['w2'][j]=copy.deepcopy(base['network']['w2'][j]);restored['network']['b2'][j]=base['network']['b2'][j]
    need(canonical(restored)==canonical(base),'Non-Q literal fields changed')
    theta=jc.head(candidate);need(np.array_equal(theta[:147].view(np.uint64),q.view(np.uint64)),'Exactly the returned absolute Q words')
    need(np.array_equal(theta[147:].view(np.uint64),theta0[147:].view(np.uint64)),'Frozen R3 Belief words changed')
    cost['new_parameter_candidates']+=1;need(cost['new_parameter_candidates']==1,'Unique candidate cap')
    model_id=write_json(private/'CANDIDATE_FROZEN.private.json.gz',candidate,True);reloaded=read_json(private/'CANDIDATE_FROZEN.private.json.gz');checked=jc.head(reloaded)
    need(np.array_equal(checked.view(np.uint64),theta.view(np.uint64)),'Saved/reloaded F64 head words changed')
    head_id=save_npz(np,private/'CANDIDATE_HEAD.private.npz',theta=checked)
    record={'model':model_id,'head':head_id,'fixed_Belief_is_R3_not_reference':True,'all_non_Q_literal_fields_identical_R3':True,'all_49_Belief_words_identical_R3':True,'Q_words_changed_from_R3':int(np.count_nonzero(checked[:147].view(np.uint64)!=theta0[:147].view(np.uint64))),'absolute_Q_words_preserved_without_parent_plus_delta_rounding':True,'frozen_before_exact_check_and_Actor':True,'live_applied':False}
    write_json(private/'CANDIDATE_FREEZE.private.json',record);return reloaded,checked,record
