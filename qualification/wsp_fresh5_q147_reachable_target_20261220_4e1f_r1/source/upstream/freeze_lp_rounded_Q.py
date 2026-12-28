"""Create exactly one complete model: the RN-even F32 lift of the raw LP Q147.

The unrounded LP vector stays an intermediate vector; no complete unrounded
F64 model is built or validated in this event. Non-Q fields come from R3.
"""
import copy
from fractions import Fraction as F
from exact_f32_round import round_f64_word_to_f32,verify_nearest_even,lift_f32_word_to_f64,float64_word,word_float64
from event_io import need,canonical,read_json,write_json,save_npz

def freeze_lp_rounded_Q(np,jc,base,q,problem,private,cost):
    q=np.asarray(q,dtype=np.float64)
    need(q.shape==(147,) and np.isfinite(q).all(),'Finite unique raw LP Q147 vector')
    baseline=jc.head(base);need(baseline.shape==(196,),'Complete R3 head')
    records=[];lifted=[];errors=[];rounded_values=[]
    for k,value in enumerate(q):
        exact_before=jc.frac(value)
        need(problem['inner_lower_exact'][k]<=exact_before<=problem['inner_upper_exact'][k],'Raw Q inside exact quantization inner box')
        before=float64_word(float(value));cost['model_Q_word_roundings']+=1
        binary32=round_f64_word_to_f32(before)
        need(verify_nearest_even(before,binary32),'Exact nearest-even neighbour check')
        cost['model_Q_word_neighbour_checks']+=1
        after=lift_f32_word_to_f64(binary32);cost['model_Q_word_exact_lifts']+=1
        new=word_float64(after);exact_after=jc.frac(new)
        error=abs(exact_after-exact_before)
        need(error<=problem['delta_exact'][k],'Actual RN-even error within preselected domain bound')
        need(abs(exact_after-problem['parent_Q_exact'][k])<=problem['halfside'],'Rounded Q remains in inherited outer parent box')
        lifted.append(after);rounded_values.append(new);errors.append(error)
        records.append({'head_index':k,'LP_raw_F64_hex':format(before,'016x'),
          'F32_hex':format(binary32,'08x'),'lifted_F64_hex':format(after,'016x'),
          'actual_error_exact':str(error),'frozen_domain_error_bound_exact':str(problem['delta_exact'][k])})
    need(cost['model_Q_word_roundings']==cost['model_Q_word_neighbour_checks']==cost['model_Q_word_exact_lifts']==147,'Exactly147 one-time Q conversions')
    candidate=copy.deepcopy(base)
    for k,new in enumerate(rounded_values):
        j,column=divmod(k,49)
        if column<48:candidate['network']['w2'][j][column]=new
        else:candidate['network']['b2'][j]=new
    restored=copy.deepcopy(candidate)
    for j in range(3):
        restored['network']['w2'][j]=copy.deepcopy(base['network']['w2'][j])
        restored['network']['b2'][j]=base['network']['b2'][j]
    need(canonical(restored)==canonical(base),'All non-Q literal fields exactly R3')
    theta=jc.head(candidate)
    need([int(x) for x in theta[:147].view(np.uint64)]==lifted,'Exactly lifted F32 values')
    need(np.array_equal(theta[147:].view(np.uint64),baseline[147:].view(np.uint64)),'All R3 Belief words unchanged')
    cost['new_parameter_candidates']+=1
    need(cost['new_parameter_candidates']==1,'Only one complete candidate')
    model_id=write_json(private/'CANDIDATE_FROZEN.private.json.gz',candidate,True)
    reloaded=read_json(private/'CANDIDATE_FROZEN.private.json.gz');saved=jc.head(reloaded)
    need(np.array_equal(saved.view(np.uint64),theta.view(np.uint64)),'Complete saved/reloaded head bits unchanged')
    words_id=write_json(private/'ROUNDING_WORDS.private.json',{'rows':records,'all_exact_nearest_even_checks_pass':True,
      'all147_actual_rounding_errors_within_frozen_domain_bounds':True,'all147_lifted_words_inside_original_parent_box':True})
    head_id=save_npz(np,private/'CANDIDATE_HEAD.private.npz',theta=saved)
    result={'model':model_id,'head':head_id,'rounding_words':words_id,
      'fixed_Belief_is_R3_not_reference':True,'all_non_Q_literal_fields_identical_R3':True,
      'all_49_Belief_words_identical_R3':True,'unrounded_complete_F64_model_created':False,
      'LP_return_vector_is_intermediate_not_a_whole_model':True,
      'Q_words_changed_by_rounding':int(np.count_nonzero(saved[:147].view(np.uint64)!=q.view(np.uint64))),
      'Q_words_changed_from_R3':int(np.count_nonzero(saved[:147].view(np.uint64)!=baseline[:147].view(np.uint64))),
      'maximum_Q_rounding_error_exact':str(max(errors)),
      'Q_rounding_error_squared_L2_exact':str(sum((e*e for e in errors),F(0))),
      'actual_errors_below_frozen_domain_bounds':True,'rounded_Q_inside_original_parent_box':True,
      'continuous_point_all_robust_slacks_exactly_verified':False,
      'native_F32_forward_qualification_claimed':False,'frozen_before_exact_check_and_Actor':True,'live_applied':False}
    write_json(private/'CANDIDATE_FREEZE.private.json',result)
    return reloaded,saved,result
