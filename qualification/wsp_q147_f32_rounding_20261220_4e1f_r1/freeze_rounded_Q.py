"""The one prescribed RN-even representation ablation of the saved F64 point."""
import copy
from fractions import Fraction as F
from exact_f32_round import round_f64_word_to_f32,verify_nearest_even,lift_f32_word_to_f64,float64_word,word_float64
from event_io import need,canonical,read_json,write_json,save_npz

def freeze_rounded_Q(np,jc,source,base,private,cost):
    original=jc.head(source);baseline=jc.head(base)
    need(original.shape==(196,) and np.isfinite(original).all(),'Finite original196 head')
    need(np.array_equal(original[147:].view(np.uint64),baseline[147:].view(np.uint64)),'Input Belief is R3')
    candidate=copy.deepcopy(source);records=[];lifted=[];errors=[]
    for k,value in enumerate(original[:147]):
        before=float64_word(float(value));cost['model_Q_word_roundings']+=1
        binary32=round_f64_word_to_f32(before)
        need(verify_nearest_even(before,binary32),'Exact nearest-even proof')
        cost['model_Q_word_neighbour_checks']+=1
        after=lift_f32_word_to_f64(binary32);cost['model_Q_word_exact_lifts']+=1
        lifted.append(after);j,column=divmod(k,49);new=word_float64(after)
        if column<48:candidate['network']['w2'][j][column]=new
        else:candidate['network']['b2'][j]=new
        errors.append(abs(jc.frac(new)-jc.frac(value)))
        records.append({'head_index':k,'before_F64_hex':format(before,'016x'),'F32_hex':format(binary32,'08x'),'lifted_F64_hex':format(after,'016x')})
    need(cost['model_Q_word_roundings']==cost['model_Q_word_neighbour_checks']==cost['model_Q_word_exact_lifts']==147,'Exactly147 one-time model conversions')
    restored=copy.deepcopy(candidate)
    for j in range(3):restored['network']['w2'][j]=copy.deepcopy(source['network']['w2'][j]);restored['network']['b2'][j]=source['network']['b2'][j]
    need(canonical(restored)==canonical(source),'Non-Q literal fields changed')
    theta=jc.head(candidate)
    need([int(x) for x in theta[:147].view(np.uint64)]==lifted,'Exactly lifted F32 values')
    need(np.array_equal(theta[147:].view(np.uint64),baseline[147:].view(np.uint64)),'R3 Belief remains exact')
    cost['new_parameter_candidates']+=1;need(cost['new_parameter_candidates']==1,'One candidate only')
    model_id=write_json(private/'CANDIDATE_FROZEN.private.json.gz',candidate,True)
    reloaded=read_json(private/'CANDIDATE_FROZEN.private.json.gz');saved=jc.head(reloaded)
    need(np.array_equal(saved.view(np.uint64),theta.view(np.uint64)),'Saved/reloaded head bits changed')
    write_json(private/'ROUNDING_WORDS.private.json',{'rows':records,'all_exact_nearest_even_checks_pass':True})
    head_id=save_npz(np,private/'CANDIDATE_HEAD.private.npz',theta=saved)
    result={'model':model_id,'head':head_id,'only_147_absolute_Q_words_converted':True,'all_non_Q_literal_fields_identical_F64_input_and_R3':True,'all_49_Belief_words_identical_R3':True,
      'Q_words_changed_from_F64_input':int(np.count_nonzero(saved[:147].view(np.uint64)!=original[:147].view(np.uint64))),
      'maximum_Q_rounding_error_exact':str(max(errors)),'Q_rounding_error_squared_L2_exact':str(sum((e*e for e in errors),F(0))),
      'source_F64_success_unchanged':True,'native_F32_forward_qualification_claimed':False,'frozen_before_exact_check_and_Actor':True,'live_applied':False}
    write_json(private/'CANDIDATE_FREEZE.private.json',result)
    return reloaded,saved,result
