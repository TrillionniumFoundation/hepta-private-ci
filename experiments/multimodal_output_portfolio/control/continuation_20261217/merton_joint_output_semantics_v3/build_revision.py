"""Assemble the reviewed mathematical revision; text processing only."""
from pathlib import Path
import difflib
import hashlib
import json

ROOT = Path(__file__).resolve().parent
source = ROOT.parent / 'merton_joint_output_semantics_v2' / 'THEORY_ZH.md'
raw = source.read_bytes()
assert len(raw) == 26419
assert hashlib.sha256(raw).hexdigest() == '7bf866446685c811e70c0a79ac46e19c91c552ba2ee529b1e0d05cd2c1cc4842'
old = raw.decode()
text = old
start = text.index('### 4.2 ')
end = text.index('### 4.3 ', start)
text = text[:start] + (ROOT / 'PROMISE_SECTION_ZH.md').read_text().rstrip() + '\n\n' + text[end:]
marker = '## 5. 共享神经头与逐节点最优的区别'
assert text.count(marker) == 1
text = text.replace(marker, (ROOT / 'PROMISE_DIFFUSION_ZH.md').read_text().rstrip() + '\n\n' + marker)

changes = [
    (r'W_g\ge\eta>0', r'W_g\ge\varepsilon_{\rm mass}>0', 1),
    (r'h_\Delta(y)=(1+\delta\Delta)y+\kappa\Delta y^3', r'h_\Delta(y)=(1+\delta\Delta)y+\eta\Delta y^3', 1),
    (r'\delta,\kappa,\alpha\ge0', r'\delta,\eta,\alpha\ge0', 1),
    (r'3\kappa\Delta y^2', r'3\eta\Delta y^2', 1),
    (r'-\delta V-\kappa V^3', r'-\delta V-\eta V^3', 2),
    ('若α、δ、κ也学习', '若α、δ、η也学习', 1),
    (r'-\Delta V^3\,d\kappa', r'-\Delta V^3\,d\eta', 1),
    ('共同噪声下的增量必须真实按π同时叠加，Q对称。', '共同噪声下的增量必须真实按π同时叠加。Q与下式C均取对称部分；反对称部分不改变二次型，但不能直接带入对称矩阵的投影与KKT公式。', 1),
    (r'C_\alpha(G+\lambda Q)=C_\alpha(G)+\lambda\mathbb E Q'+'\n'+r'-2\alpha\lambda\operatorname{Cov}(G,Q)-\alpha\lambda^2\operatorname{Var}(Q).',
     r'C_\alpha(G+\lambda^\top Q)=C_\alpha(G)+\lambda^\top\mathbb E Q'+'\n'+r'-2\alpha\lambda^\top\operatorname{Cov}(Q,G)-\alpha\lambda^\top\operatorname{Cov}(Q)\lambda.', 1),
    ('把 \\(G+\\lambda Q\\) 直接送入NDU通常会改变目标。', '把 \\(G+\\lambda^\\top Q\\) 直接送入NDU通常会改变目标。', 1),
    ('设无条件叶概率为ρ，组质量与条件概率为', '先令各 continuation group 构成叶集合的互不相交分割。设无条件叶概率为ρ，组质量与条件概率为', 1),
    ('当前mean–variance/h形式可取', '当固定叶值、阶段收益、偏好参数及h，仅对概率坐标取光滑延拓导数时，当前mean–variance/h形式可取', 1),
    ('令所有h为恒等、α和阶段收益为0，必须恢复', '若阶段收益也依赖概率，D的分子还须加 \\(\\Delta\\,\\partial r/\\partial p_i\\)；偏好参数或叶值同时变化时，使用第6.1节的完整隐式微分。若组互相重叠，须按实际外层模型对所有包含该叶的组求和，不能直接沿用单组链式系数。\n\n令所有h为恒等、α和阶段收益为0，必须恢复', 1),
]
for before, after, expected in changes:
    assert text.count(before) == expected, (before, text.count(before), expected)
    text = text.replace(before, after)
text = text.replace('其中 \\(\\delta,\\eta,\\alpha\\ge0\\)，且每一步使用同一约定的信息集。',
                    '其中 \\(\\delta,\\eta,\\alpha\\ge0\\)，且每一步使用同一约定的信息集。η表示递归曲率；质量门始终用κ，二者不混用。')
text = text.replace('第 2–7 节为本项目的独立推导（含独立复核后的预算、质量承诺和梯度补全）',
                    '第 2–7 节为本项目的独立推导（含独立复核后的预算、质量承诺、有限树Bellman与梯度补全）')
revision = '## 独立复核与修订记录'
assert text.count(revision) == 1
text = text[:text.index(revision)] + '''## 独立复核与修订记录

本版在 v2 的原结构上吸收[第二轮独立数学复核](../merton_joint_output_semantics_peer_v2/PEER_REVIEW_ZH.md)：补明固定初始信息、终端质量可测性和同一物理控制类；证明有界非负质量可无损使用鞅等式承诺；给出准确的有限树 Bellman 递推及其取到性、单调性和上半连续边界；补全固定承诺扩散下的 Merton 交叉项。另明确二次成本矩阵对称部分、向量质量对偶、分组梯度的分割假设与收益概率导数，并用η区分递归曲率与质量门κ。

v1、v2和两轮复核原件全部保留。v2原件为26419字节，SHA256为7bf866446685c811e70c0a79ac46e19c91c552ba2ee529b1e0d05cd2c1cc4842。本版本的文字处理不执行模型、优化器或科学脚本，不新增实验分数。有限树定理与有条件局部控制推导均不代替实际端到端训练、一般PDE比较或全局共享参数最优性证明。
'''

out = ROOT / 'THEORY_ZH.md'
assert not out.exists()
out.write_text(text)
diff = ''.join(difflib.unified_diff(old.splitlines(True), text.splitlines(True), fromfile='v2/THEORY_ZH.md', tofile='v3/THEORY_ZH.md'))
(ROOT / 'REVISION.diff').write_text(diff)
def pin(path):
    b = path.read_bytes()
    return {'name': path.name, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(),
            'git_blob': hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
meta = {'schema': 'hepta.merton-joint-output-semantics.v3.text-revision',
        'parent': pin(source), 'files': [pin(out), pin(ROOT/'REVISION.diff'), pin(ROOT/'PROMISE_SECTION_ZH.md'), pin(ROOT/'PROMISE_DIFFUSION_ZH.md')],
        'science_or_model_execution': False, 'new_experimental_scores': False,
        'quality_thresholds_changed': False, 'old_versions_modified': False}
(ROOT / 'BUILD_METADATA.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2)+'\n')
assert source.read_bytes() == raw
print(json.dumps(meta, ensure_ascii=False))
