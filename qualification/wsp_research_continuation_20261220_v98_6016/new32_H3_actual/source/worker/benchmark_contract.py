"""Six precommitted prompts and fixed M49 selection. Pure data checks only."""
import scoring

SELECTED=('028','090','108','132','140','174','178','180','212','226','262','270','296','308','426','462','480','548','583','584','585','624','626','659','662','670','678','690','702','728','748','776')
ARMS=('parent','E3','Adam_C82')
FORMATS=('train','qa','arrow','word_answer','capital_field','capital_instruction')
FORMAT_TEXT={
 'train':'Input: {x}\nOutput:', 'qa':'Q: {x}\nA:', 'arrow':'{x} ->',
 'word_answer':'word: {x}\nanswer:', 'capital_field':'Country: {x}\nCapital city:',
 'capital_instruction':'Name the capital city of {x}.\nAnswer:'}
PRIMARY_FORMATS=('capital_field','capital_instruction')
BOUNDS={'forwards':224,'rows':4936,'input_slots':80032,'mask_slots':328320,'hashes':8}
TOKENIZER_CALLS=462

def need(condition,reason):
 if not condition:raise ValueError('benchmark_contract:'+reason)

def prompt(template,country):
 need(template in FORMATS and isinstance(country,str),'prompt_inputs')
 return FORMAT_TEXT[template].format(x=country)

def validate_data(data,exposure):
 need(data['schema']=='capital-external-known-exposure-excluded32-v1','data_schema')
 need(exposure['schema']=='known-source-exposure-union160-v1','exposure_schema')
 need(data['formats']==FORMAT_TEXT and data['demonstrations']==[],'six_precommitted_zero_shot_templates')
 need(all(FORMAT_TEXT[k]==scoring.TEMPLATES[k][0] for k in FORMATS[:4]),'old_four_prompt_bytes')
 rows=data['rows'];pool=data['amended_pool34'];exposed=exposure['rows']
 need(len(rows)==32 and len(pool)==34 and len(exposed)==160,'dataset_cardinality')
 need(tuple(r['m49'] for r in rows)==SELECTED and rows==pool[:32],'first32_sorted_pool')
 ids=[r['m49'] for r in pool];oldids=[r['m49'] for r in exposed]
 need(ids==sorted(ids) and len(set(ids))==34 and len(set(oldids))==160,'unique_M49_entities')
 need(not set(ids)&set(oldids),'entity_disjointness')
 need(data['excluded_m49']==['520'] and data['unselected_amended_m49']==['798','882'],'fixed_exclusion_and_tail')
 need(set(data['original_source35_m49'])==set(ids)|{'520'} and len(data['original_source35_m49'])==35,'preserve_raw35')
 need(len(data['preserved_unamended_conservative30_m49'])==30 and
      set(data['preserved_unamended_conservative30_m49'])==set(ids)-{'226','296','585','798'},'preserve_conservative30')
 need({r['m49'] for r in pool if r['amendment'] is not None}=={'226','296','585','798'},'four_explicit_amendments')
 need(exposure['C82_source_train16_test114_exactly_matches_original'] is True and exposure['C82_quality_read'] is False,'C82_source_only_exposure_chain')
 need({s:sum(r['original_split']==s for r in exposed) for s in ('train','dev','test')}=={'train':16,'dev':30,'test':114},'complete_old_splits')
 need(sum(len(r['answers']) for r in rows)==33,'fixed_alias_count')
 for row in rows:
  need(isinstance(row['country'],str) and 0<len(row['country'].encode())<=128 and '\n' not in row['country'],'country_text')
  answers=row['answers'];need(1<=len(answers)<=2 and len({scoring.normalize(a) for a in answers})==len(answers),'unique_answer_aliases')
  need(all(isinstance(a,str) and 0<len(a.encode())<=128 and '\n' not in a for a in answers),'answer_text')
  need(row['exact_country_label_in_retained_editor_payload'] is False,'retained_payload_literal_check')
 need(data['primary']=={'metric':'strict_firstline_exact','formats':list(PRIMARY_FORMATS),'denominator_per_arm':64,'evaluation_only_no_candidate_acceptance':True},'precommitted_primary')
 need(data['all_metrics']==['author_prefix','strict_firstline_exact','strict_fullgeneration_exact'],'all_scoring_rules')
 return rows
