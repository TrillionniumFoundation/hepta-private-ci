"""Identity/AST/text-diff verification only; no belief, filter or numerical execution."""
import ast
import difflib
import hashlib
import json
import re
from pathlib import Path

W=Path('/workspace/scratch/ca8ebade3ce1')
B=W/'root_persistent/belief_ndu_control_source_v2'
OUT=Path(__file__).resolve().parent


def pin(path):
    raw=path.read_bytes()
    return dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),lines=len(raw.splitlines()))


freeze=json.loads((B/'SOURCE_FREEZE_V2.json').read_bytes())
delta=json.loads((B/'SOURCE_DELTA_V2.json').read_bytes())
before=[pin(Path(row['path'])) for row in freeze['files']]
assert before==freeze['files'] and len(before)==15
old=Path(delta['old_paper']['path']).read_text()
new=Path(delta['new_paper']['path']).read_text()
expected=old
for item in delta['changes']:
    assert expected.count(item['before'])==1
    expected=expected.replace(item['before'],item['after'],1)
assert expected==new
patch=''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='BELIEF_NDU_CONTROL_V1_ZH.md',tofile='BELIEF_NDU_CONTROL_V2_ZH.md')).encode()
assert patch==(B/'V1_TO_V2_DEFINITION_DIFF.patch').read_bytes()
assert re.findall(r'\\\[(.*?)\\\]',old,re.S)==re.findall(r'\\\[(.*?)\\\]',new,re.S)
assert [x['id'] for x in delta['changes']]==['status','S01','S02','S03']
asts=[]
for row in freeze['files']:
    if row['path'].endswith('.py'):
        ast.parse(Path(row['path']).read_bytes(),filename=row['path'])
        asts.append(row['path'])
after=[pin(Path(row['path'])) for row in freeze['files']]
assert before==after
scope={'candidate_imports':0,'filter_calls':0,'numeric_cases':0,'numerical_roots':0,'model_calls':0,'media_reads':0,'provider_calls':0}
mechanical={'schema':'hepta.belief-v2-independent-delta-identities.v1','passed':True,'freeze':pin(B/'SOURCE_FREEZE_V2.json'),'before':before,'after':after,'basis_unchanged_count':11,'new_frozen_items':4,'ast_only':asts,'reconstructed_patch_exact':True,'four_exact_text_replacements':True,'all_displayed_formulas_unchanged':True,**scope}
(OUT/'MECHANICAL_DELTA_REVIEW_V2.json').write_text(json.dumps(mechanical,ensure_ascii=False,indent=2)+'\n')
checks=[
 {'id':'D01','finding':'S01 闭合：逐层有限观察字母表已在联合核定义前明确；结合原有限隐藏/可见状态、动作和有限时域，有限历史树及有限确定策略取得的条件完整。'},
 {'id':'D02','finding':'S02 闭合：对 x=0,1 分别明确正确3/4、错误1/4的对称二元通道。真实联合复制后验3/4与错误独立81/82的原公式不变；仅总体准确率3/4不足的V1限定继续留在原peer。'},
 {'id':'D03','finding':'S03 闭合：C-Lipschitz明确固定同一p和c，只比较continuation向量。belief、kernel、fee和合法动作变化需另立误差合同，未将该界误扩为滤波误差界。'},
 {'id':'D04','finding':'完整2879B patch和74行author源已读；仅status加三条件句，独立重建patch逐字一致，180行正文所有displayed公式和证明/反例原式未变。未运行author。'},
 {'id':'D05','finding':'15冻件两遍身份相等，其中11项V1/basis/peer原件保持。V1的28项数学结论和S01–S03限定记录未重写。'},
 {'id':'D06','finding':'仍为有限已知联合核、固定可见信息及固定时钟的纸面结果；无真实encoder/滤波器/自然总体校准或数值执行声明。'}]
review={'schema':'hepta.belief-ndu-independent-delta-review.v2','status':'PASS_SOURCE_MATH_DELTA','reviewer':'natural_inputs_decoder','paper':pin(B/'BELIEF_NDU_CONTROL_V2_ZH.md'),'freeze':pin(B/'SOURCE_FREEZE_V2.json'),'diff':pin(B/'V1_TO_V2_DEFINITION_DIFF.patch'),'mechanical':pin(OUT/'MECHANICAL_DELTA_REVIEW_V2.json'),'checks':[dict(x,status='PASS') for x in checks],'closed_clarifications':['S01','S02','S03'],'remaining_blockers':[],'v1_peer_preserved':delta['peer'],**scope}
(OUT/'DELTA_REVIEW_V2.json').write_text(json.dumps(review,ensure_ascii=False,indent=2)+'\n')
manifest={'schema':'hepta.belief-v2-independent-review-manifest.v1','files':[pin(OUT/name) for name in ['DELTA_REVIEW_V2.json','MECHANICAL_DELTA_REVIEW_V2.json','audit_delta.py']],**scope}
(OUT/'REVIEW_MANIFEST_V2.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'review':pin(OUT/'DELTA_REVIEW_V2.json'),'manifest':pin(OUT/'REVIEW_MANIFEST_V2.json')},ensure_ascii=False))
