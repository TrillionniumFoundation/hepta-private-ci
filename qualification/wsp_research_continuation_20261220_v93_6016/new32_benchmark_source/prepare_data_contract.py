"""Source-only assembly of the predeclared external-entity benchmark. No model import."""
import base64, hashlib, importlib.util, json, os, pathlib, zipfile

ROOT=pathlib.Path(__file__).resolve().parent
WORK=ROOT.parent
OFF=WORK/'wsp_D8_v92_official_holdout_source'
OLD=WORK/'wsp_D8_v92_followup_design'
D8=WORK/'wsp_E3_eight_subsets_v90'
SELECTED=('028','090','108','132','140','174','178','180','212','226','262','270','296','308','426','462','480','548','583','584','585','624','626','659','662','670','678','690','702','728','748','776')
FORMATS={
 'train':'Input: {x}\nOutput:',
 'qa':'Q: {x}\nA:',
 'arrow':'{x} ->',
 'word_answer':'word: {x}\nanswer:',
 'capital_field':'Country: {x}\nCapital city:',
 'capital_instruction':'Name the capital city of {x}.\nAnswer:'}

def sha(b):return hashlib.sha256(b).hexdigest()
def enc(o):return (json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def pin(p):
 b=p.read_bytes();return {'path':str(p.relative_to(WORK)),'bytes':len(b),'sha256':sha(b)}
def write_new(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def main():
 scorer=D8/'source/scoring.py'; sb=scorer.read_bytes()
 if len(sb)!=1830 or sha(sb)!='c78aec623a7952ed1a2dfa14ad156489a157a706a03445346d01a80eebf12247':raise ValueError('unchanged D8 scorer')
 spec=importlib.util.spec_from_file_location('only_string_scoring',scorer);score=importlib.util.module_from_spec(spec);spec.loader.exec_module(score)
 if any(FORMATS[k]!=score.TEMPLATES[k][0] for k in list(FORMATS)[:4]):raise ValueError('original four formats')
 draft=OLD/'UNSEEN_EVALUATION_AND_COST_MATCHING_PROTOCOL_DRAFT_ZH.md'
 db=draft.read_bytes()
 if sha(db)!='dd77c0f6fe1a6e3ba7098989fa458c58fc054a5c4a2c4c1bca19583c3492ff92' or any(s not in db.decode() for s in list(FORMATS.values())[4:]):raise ValueError('pre-source new-format commitment')
 oldinv=OLD/'RECORDED_EXPOSURE_INVENTORY.json';inv=json.loads(oldinv.read_bytes())
 crossp=OFF/'analysis_v1/AUTHOR160_ENTITY_CROSSWALK.json';cross=json.loads(crossp.read_bytes())
 rawp=OFF/'analysis_v1/NEW35_ENTITY_AND_CAPITAL_BINDINGS.json';raw=json.loads(rawp.read_bytes())
 prop=OFF/'analysis_v1/CONDITIONAL_34_AND_FIRST32_PROPOSAL.json';proposal=json.loads(prop.read_bytes())
 splitzip=WORK/'wsp_public_ml_v72/icl_v2_preparation/actual_v2/artifacts/SOURCE_EVIDENCE.zip'
 with zipfile.ZipFile(splitzip) as z:splitraw=z.read('CAPITAL_SPLIT_FROZEN.json')
 if sha(splitraw)!='4c589714bd54769929d0af4f7a58fc3e22a3eaf011b1b2d55f5aeb5266896e87':raise ValueError('old split source pin')
 split=json.loads(splitraw)
 names={x for k in ('train','dev','test') for x,a in split[k]}
 if len(names)!=160 or names!=set(inv['conservative_exclusion_country_names']):raise ValueError('complete original 160 union')
 cmap={r['author_name']:r for r in cross['rows']}
 if set(cmap)!=names or len({r['m49'] for r in cmap.values()})!=160:raise ValueError('one entity per old row')
 oldset={r['m49'] for r in cmap.values()}
 cg=WORK/'root_wsp_v72/matched_budget_adam_v82_input_contract/CONFIG_C_PROPOSED.json'
 cc=json.loads(cg.read_bytes());ci=cc['inputs']['CAPITAL_C.json'];cbytes=base64.b64decode(ci['base64'],validate=True)
 if len(cbytes)!=ci['bytes'] or sha(cbytes)!=ci['sha256'] or sha(cbytes)!='6156127776a11adabdabd05d792e26b7757579fa3845a37d1729d4ba4947ab6d':raise ValueError('C82 frozen source input')
 csplit=json.loads(cbytes)
 if csplit['train']!=split['train'] or csplit['test']!=split['test'] or 'dev' in csplit:raise ValueError('C82 training/exposure identity')
 cprotocol=WORK/'root_wsp_v88_recovery/C82_endpoint_projection/artifacts/PROTOCOL.json'
 if sha(cprotocol.read_bytes())!='ba9bde0c40dd05363f02e1a175174454954ee13198578ed0d3a7157673d97589':raise ValueError('actual C82 protocol identity')
 payload=WORK/'wsp_gpt_discovery_v4_workers/actual_A/editor_input_v2/EDITOR_REQUEST.txt'
 payloadraw=payload.read_bytes()
 if len(payloadraw)!=58617 or sha(payloadraw)!='197373571ecf8ce93cbb7d358a6ef79cd79b8245103a8e054c45f228e226dd1d':raise ValueError('retained scientific editor payload')
 exposed=[]
 for k in ('train','dev','test'):
  for x,a in split[k]:
   r=cmap[x];exposed.append({'author_name':x,'author_answers':a,'m49':r['m49'],'iso3':r['iso3'],'original_split':k,'match_kind':r['match_kind'],'entity_mapping_basis':r['basis']})
 e={'schema':'known-source-exposure-union160-v1','rows':exposed,'entity_count':160,'all_source_splits_included':True,
    'split_counts':{'train':16,'dev':30,'test':114},'C82_source_train16_test114_exactly_matches_original':True,
    'C82_quality_read':False,'known_A_B_D8_editor_names_subset_of_original160':True,
    'source_pins':[pin(oldinv),pin(crossp),pin(cg),pin(cprotocol),pin(payload),pin(splitzip)],
    'split_member':{'name':'CAPITAL_SPLIT_FROZEN.json','bytes':len(splitraw),'sha256':sha(splitraw)},
    'unknown':['full original author 44-round editor context','unrecorded historical contexts','base/editor pretraining exposure'],
    'claim_scope':'disjoint from this complete recorded 160-entity source union; not proof of pretraining or all-history novelty'}
 amendments={
  '226':{'accepted':['Ciudad de la Paz'],'canonical':'Ciudad de la Paz','source':'raw/EQ_GUINEA_20260102_DECREE.html','rejected_old':['Malabo'],'reason':'2026-01-02 official capital decree; old city ID remains the raw Malabo record'},
  '296':{'accepted':['South Tarawa','Tarawa Teinainano'],'canonical':'South Tarawa','source':'raw/KIRIBATI_MCIA_TUC.html','rejected_old':['Bairiki'],'reason':'same capital named both ways by ministry; explicit language exception for Tarawa Teinainano; Bairiki is a ward'},
  '585':{'accepted':['Ngerulmud'],'canonical':'Ngerulmud','source':'raw/PALAU_GOV_ABOUT.html','rejected_old':['Melekeok'],'reason':'capital city and state distinguished; no new UNGEGN city ID invented'},
  '798':{'accepted':['Funafuti'],'canonical':'Funafuti','source':'raw/TUVALU_AIRPORT_PESMP_JUL2026.pdf','rejected_old':['Fongafale'],'reason':'entire capital atoll rather than the islet; retained in pool but unselected by M49 rule'}}
 rows=[]
 for r in raw['rows']:
  if r['m49'] in oldset:raise ValueError('exposed entity in source35')
  if r['m49']=='520':continue
  m=r['m49'];aliases=[];seen=set()
  if m in amendments:
   a=amendments[m]
   for name in a['accepted']:aliases.append({'text':name,'basis':'explicit primary-source label amendment','primary_source':pin(OFF/a['source'])})
   capital_id=None # old raw cityID does not become an identifier for the corrected referent
  else:
   for a in r['english_capital_aliases']:
    n=score.normalize(a['name'])
    if n not in seen:aliases.append({'text':a['name'],'basis':'raw English UNGEGN details name','name_id':a['name_id'],'pointer':a['pointer'],'source_identity':r['details_identity']});seen.add(n)
   capital_id=r['city_id']
  answers=[a['text'] for a in aliases]
  if not answers or len(set(score.normalize(x) for x in answers))!=len(answers):raise ValueError('nonempty unique normalized aliases')
  rows.append({'m49':m,'iso3':r['iso3'],'country':r['m49_name'],'answers':answers,'answer_provenance':aliases,
   'raw_source_city_id':r['city_id'],'effective_UNGEGN_city_id':capital_id,'raw_english_aliases':r['english_capital_aliases'],
   'amendment':amendments.get(m),'raw_details_identity':r['details_identity']})
 rows.sort(key=lambda r:r['m49']);selected=rows[:32]
 if len(rows)!=34 or tuple(r['m49'] for r in selected)!=SELECTED or [r['m49'] for r in rows]!=proposal['conditional_amended34_m49']:raise ValueError('fixed conditional pool/order')
 for r in selected:
  r['exact_country_label_in_retained_editor_payload']=r['country'].casefold() in payloadraw.decode().casefold()
 if any(r['exact_country_label_in_retained_editor_payload'] for r in selected):raise ValueError('literal selected country found in retained editor payload')
 data={'schema':'capital-external-known-exposure-excluded32-v1','selection':'M49 three-digit ASCII ascending first32 of the explicitly amended34; no output or token-length selection',
  'rows':selected,'amended_pool34':rows,'original_source35_m49':proposal['source_only_new35_m49'],
  'preserved_unamended_conservative30_m49':proposal['unamended_known_conflict_free30_m49'],
  'selected_m49':list(SELECTED),'unselected_amended_m49':['798','882'],'excluded_m49':['520'],
  'excluded_520_reason':'unqualified capital-city target not defined by the retained official profile; no Yaren substitute',
  'formats':FORMATS,'demonstrations':[],'scorer_pin':pin(scorer),'format_precommitment':pin(draft),
  'primary':{'metric':'strict_firstline_exact','formats':['capital_field','capital_instruction'],'denominator_per_arm':64,'evaluation_only_no_candidate_acceptance':True},
  'all_metrics':['author_prefix','strict_firstline_exact','strict_fullgeneration_exact'],
  'alias_policy':'explicit listed answers only; D8 normalization unchanged; no post-prediction aliases, geopolitical regrouping or spelling additions',
  'source_pins':[pin(rawp),pin(prop)],'full_third_party_sources_private':True,
  'source_license':'No dataset-specific open license found in retained API metadata; no CC/public-domain claim; retained full third-party sources excluded from publication',
  'temporal_scope':'client date2026-12-20, retained HTTP headers observed2026-12-22; do not claim an as-of20 snapshot',
  'all_history_and_pretraining_novelty_claimed':False,'new_model_or_editor_calls':0}
 write_new(ROOT/'inputs.private/EXPOSURE_UNION160.json',enc(e))
 write_new(ROOT/'inputs.private/BENCHMARK_NEW32.json',enc(data))
 write_new(ROOT/'source/scoring.py',sb)
 write_new(ROOT/'DATA_ASSEMBLY_SOURCE_ONLY_RESULT.json',enc({'schema':'benchmark-data-assembly-v1','selected_entities':len(selected),'pool_entities':len(rows),'excluded_known_entities':len(oldset),
  'known_entity_intersection':sorted(oldset & {r['m49'] for r in rows}),'accepted_answers_selected32':sum(len(r['answers']) for r in selected),
  'source35_conservative30_preserved':True,'amended_m49':sorted(amendments),'excluded_m49':['520'],'quality_read':False,'target_calls':0,
  'outputs':[pin(ROOT/'inputs.private/EXPOSURE_UNION160.json'),pin(ROOT/'inputs.private/BENCHMARK_NEW32.json'),pin(ROOT/'source/scoring.py')]}))
 print('Prepared known-source160 union and fixed first32 of amended34; zero model calls.')

if __name__=='__main__':main()
