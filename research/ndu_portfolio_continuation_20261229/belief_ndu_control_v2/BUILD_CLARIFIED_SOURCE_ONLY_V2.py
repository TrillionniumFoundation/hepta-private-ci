"""Apply three reviewed definition clarifications; never evaluate a model or filter."""
from pathlib import Path
import ast
import difflib
import hashlib
import json

W = Path('/workspace/scratch/ca8ebade3ce1')
B = Path(__file__).parent
V1 = W / 'root_persistent/belief_ndu_control_source_v1'
PEER = W / 'natural_persistent/belief_ndu_control_source_review_v1'

def pin(path):
    data = path.read_bytes()
    return dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                lines=len(data.splitlines()))

def put(name, data):
    with (B / name).open('xb') as stream:
        stream.write(data)
    return pin(B / name)

def json_put(name, value):
    return put(name, (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode())

old_freeze = json.loads((V1 / 'SOURCE_FREEZE_V1.json').read_bytes())
originals = [Path(row['path']) for row in old_freeze['files']]
originals += [V1 / 'SOURCE_FREEZE_V1.json', PEER / 'INDEPENDENT_MATH_REVIEW_V1.json',
              PEER / 'SOURCE_IDENTITY_READBACK_V1.json', PEER / 'REVIEW_MANIFEST_V1.json']
before = [pin(path) for path in originals]
for expected, actual in zip(old_freeze['files'], before):
    assert all(actual[key] == expected[key] for key in ('path', 'bytes', 'sha256', 'lines'))
assert before[8]['sha256'] == '4d2562c25b00427976682315a416c0a776cbefe5198b5c87dcf32aaba3d85278'
old = (V1 / 'BELIEF_NDU_CONTROL_V1_ZH.md').read_text()
replacements = [
    ('status', '状态：SOURCE_ONLY，独立数学审阅待完成。',
     '状态：SOURCE_ONLY。V1 已通过 28 项独立数学审阅；本 V2 仅补明该审阅中的三项条件表述，差异复审待完成。'),
    ('S01', '已知联合核\n',
     '为每一 k 固定有限观察字母表 O_{k+1}，式 (1) 中的 o 属于该字母表。已知联合核\n'),
    ('S02', '传感位 O 以 3/4 概率正确；',
     '传感位 O 采用对称二元通道：对 x=0,1 均有 P(O=x|X=x)=3/4、P(O=1−x|X=x)=1/4；'),
    ('S03', 'B 为 C-Lipschitz，其中 C=1/(1+rho−lambda)。',
     'B 为 C-Lipschitz，其中 C=1/(1+rho−lambda)。这个界用于同一 p 和 c 下的 continuation 向量；belief、核、费用或合法动作变化需要独立的误差合同。'),
]
new = old
for key, source, target in replacements:
    assert new.count(source) == 1, key
    new = new.replace(source, target, 1)
paper = put('BELIEF_NDU_CONTROL_V2_ZH.md', new.encode())
diff = put('V1_TO_V2_DEFINITION_DIFF.patch', ''.join(difflib.unified_diff(
    old.splitlines(True), new.splitlines(True), fromfile='BELIEF_NDU_CONTROL_V1_ZH.md',
    tofile='BELIEF_NDU_CONTROL_V2_ZH.md')).encode())
delta = json_put('SOURCE_DELTA_V2.json', {
    'schema': 'hepta.belief-ndu-definition-delta.v2',
    'status': 'SOURCE_ONLY_DELTA_REVIEW_PENDING', 'old_paper': before[0], 'new_paper': paper,
    'peer': before[8], 'changes': [{'id': k, 'before': a, 'after': b} for k, a, b in replacements],
    'diff': diff, 'formula_or_operator_changes': False, 'proof_or_counterexample_changes': False,
    'v1_preserved': True, 'scientific_executions': 0, 'numerical_execution_authorized': False,
})
ast.parse(Path(__file__).read_text())
assert before == [pin(path) for path in originals]
freeze = json_put('SOURCE_FREEZE_V2.json', {
    'schema': 'hepta.belief-ndu-control-source-freeze.v2',
    'status': 'SOURCE_ONLY_DELTA_REVIEW_PENDING',
    'files': [paper, pin(Path(__file__)), diff, delta] + before,
    'v1_and_peer_same_bytes_before_after': True,
    'candidate_imports': 0, 'filter_calls': 0, 'scientific_executions': 0,
    'numerical_roots': 0, 'model_calls': 0, 'media_reads': 0, 'provider_calls': 0,
    'publication_authorized': False, 'numerical_execution_authorized': False,
    'scope': 'Finite known joint kernel, finite observations, fixed visible filtration and deterministic nonanticipating policies.',
    'primary_sources': old_freeze['primary_sources'],
})
print(json.dumps(dict(paper=paper, freeze=freeze, delta=delta, diff=diff,
                     unchanged_originals=len(originals)), ensure_ascii=False))
