from pathlib import Path
import json,hashlib,collections
p=Path('wsp_D8_v92_official_holdout_source'); a=json.loads((p/'analysis_v1/NEW35_FULL_ALIAS_RECORDS.private.json').read_text());b=json.loads((p/'analysis_v1/NEW35_ENTITY_AND_CAPITAL_BINDINGS.json').read_text());caps=json.loads((p/'raw/ALL_CAPITALS.json').read_text())['features'];index={f['properties']['toponyms'][0]['cityID']:f for f in caps};ids=collections.defaultdict(set)
for row in a['records']:ids[row['record']['nameId']].add((row['parent_m49'],row['parent_city_id']))
collisions={str(k):sorted(v) for k,v in ids.items() if len(v)>1}; diffs=[]
for row in b['rows']:
 expected={(x['language'],x['nameShort'].strip()) for x in index[row['city_id']]['properties']['toponyms'] if x.get('nameShort')}
 observed={(x['record']['language'],x['record']['nameShort'].strip()) for x in a['records'] if x['parent_city_id']==row['city_id'] and x['record'].get('nameShort')}
 if expected != observed:diffs.append({'m49':row['m49'],'city_id':row['city_id'],'only_capital_feature':sorted(expected-observed),'only_detail':sorted(observed-expected)})
result={'schema':'retained-alias-join-supplement-v1','scope':'After source audit, no new fetch or model call; only local source-record consistency.','records':len(a['records']),'unique_name_ids':len(ids),'cross_parent_name_id_collisions':collisions,'feature_vs_detail_language_name_sets_after_trim_differences':diffs,'new_model_editor_DAG_calls':0}
with (p/'ALIAS_JOIN_SUPPLEMENT.json').open('x') as f:json.dump(result,f,ensure_ascii=False,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(result,ensure_ascii=False)); assert not collisions and not diffs
