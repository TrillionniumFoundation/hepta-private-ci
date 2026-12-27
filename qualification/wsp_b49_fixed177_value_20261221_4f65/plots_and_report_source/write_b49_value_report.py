"""Format saved reported scalars into the Chinese report; no scientific calls."""
from pathlib import Path
import hashlib,json

ROOT=Path(__file__).resolve().parent
F=json.loads((ROOT/'REPORT_FACTS.json').read_bytes())
lookup={(r['group'],r['law'],r['pair']):r for r in F['value_rows']}
GROUPS=[('original49/old33/old','old33 / old'),('original49/old33/train','old33 / train'),
 ('original49/old33/validation','old33 / validation'),('original49/fresh5_exposed16/iid','已曝光 fresh5-16 / iid'),
 ('original49/fresh5_exposed16/ood','已曝光 fresh5-16 / ood'),('exposed128/exposed128/iid','已曝光128 / iid'),
 ('exposed128/exposed128/ood','已曝光128 / ood')]
PAIRS=[('direct_minus_baseline','Direct−基线'),('bp_minus_baseline','BP−基线'),('direct_minus_bp','Direct−BP')]
def signs(x):return f"{x['negative']} / {x['zero']} / {x['positive']}"
def num(v):return f'{v:+.9f}'

global_table=['| 转移律 | 比较 | 根平均差 | 根：负 / 零 / 正 | 状态：负 / 零 / 正 | 最坏状态差 |',
 '| --- | --- | ---: | ---: | ---: | ---: |']
for law in ['independent','learned']:
 for pair,label in PAIRS:
  r=lookup[('all_exposed_177',law,pair)]
  global_table.append(f"| {law} | {label} | {num(r['root_mean'])} | {signs(r['root_sign_counts'])} | {signs(r['state_sign_counts'])} | {num(r['worst_state_display'])} |")

group_table=['| 来源 | 世界 / 状态 | independent Direct | independent BP | learned Direct | learned BP |',
 '| --- | ---: | ---: | ---: | ---: | ---: |']
appendix=['| 来源 | 律 | 比较 | 根平均差 | 根：负 / 零 / 正 | 状态：负 / 零 / 正 |',
 '| --- | --- | --- | ---: | ---: | ---: |']
for group,label in GROUPS:
 a=lookup[(group,'independent','direct_minus_baseline')]
 vals=[lookup[(group,law,pair)]['root_mean'] for law in ['independent','learned'] for pair in ['direct_minus_baseline','bp_minus_baseline']]
 group_table.append(f"| {label} | {a['worlds']} / {a['states']} | "+' | '.join(num(x) for x in vals)+' |')
 for law in ['independent','learned']:
  for pair,pairlabel in PAIRS:
   r=lookup[(group,law,pair)]
   appendix.append(f"| {label} | {law} | {pairlabel} | {num(r['root_mean'])} | {signs(r['root_sign_counts'])} | {signs(r['state_sign_counts'])} |")

refs=[('E1','matched_scalars'),('E1几何','matched_geometry'),('E1外域','historical_B49_exclusion_report'),('E2','value_summary'),('E3','value_parent'),('E3补','value_worker'),
 ('E4','value_independent_review'),('E5','identity_independent_review'),('E6','four_case_diagnostic'),
 ('E7','four_case_independent_review'),('E7失败','four_case_independent_failed_v1'),
 ('E8失败','identity_failed_v1'),('E8成功','identity_v2'),('E9','value_pre_review'),
 ('E9控制v1','control_v1'),('E9控制v2','control_v2')]
evidence=[]
for label,key in refs:
 p=F['source_pins'][key]
 evidence.append(f"**[{label}]** `{p['path']}`，{p['bytes']}字节，SHA256 `{p['sha256']}`。")

text=(ROOT/'report_body_ZH.md').read_text()
for tag,lines in [('GLOBAL_TABLE',global_table),('GROUP_TABLE',group_table),('APPENDIX_TABLE',appendix)]:
 text=text.replace('@'+tag+'@','\n'.join(lines))
text=text.replace('@EVIDENCE_TABLE@','\n\n'.join(evidence))
if '@' in text:raise ValueError('unfilled report placeholder')
path=ROOT/'Hepta_B49_Fixed177_Value_Comparison_20261221_4f65_ZH.md'
path.write_text(text)
print(json.dumps({'path':str(path),'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
 'appendix_rows':42,'new_scientific_calls':0},ensure_ascii=False))
