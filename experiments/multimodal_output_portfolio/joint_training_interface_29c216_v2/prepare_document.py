"""Merge the three reviewed formula corrections into a new, separate document."""
from pathlib import Path
import difflib
import hashlib
import json
import shutil
import zipfile

ROOT = Path('/workspace/scratch/29c21622cfa1')
BASE = ROOT / 'repo_audit_joint_training_interface_v1'
CORR = ROOT / 'repo_audit_joint_training_interface_corrigendum_v1'
PEER = ROOT / 'ndu_joint_training_interface_peer_v1'
OUT = ROOT / 'root_v22_publication/joint_training_interface_v2'

def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

def save(name, data):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    assert not path.exists()
    path.write_bytes(data)

main = (BASE / 'JOINT_TRAINING_INTERFACE_ZH.md').read_bytes()
appendix = (BASE / 'DERIVATIONS_ZH.md').read_bytes()
assert pin(main)['sha256'] == '87a21f70c8cc1b29846d5e0d76b4bed2f24a574e8f3bf5db925cffc5144a30c5'
assert pin(appendix)['sha256'] == '6fd7cffa831c6ef63fe846905044672d63e5d531980625d14151df54672bab0d'
corr = (CORR / 'CORRIGENDUM_ZH.md').read_text()
assert pin(corr.encode())['sha256'] == '1dc2b4304a72145683caefb65b6ed7c0eea558028a3fa1377295d15108ab56c3'
s = main.decode()
old = r' \bar\nu\!+\!=-(\lambda/F_y)D_\nu F .'
new = r' \bar\nu\!+\!=-(\lambda/F_y)D_\nu F,\quad' + '\n' + r' \bar h\!+\!=\lambda(r-F_h)/F_y .'
assert s.count(old) == 1
s = s.replace(old, new)
old = r'          +Q_\theta\,d\theta+Q_\nu\,d\nu+Q_k\,dk_{na},'
new = r'          +Q_a\,da+Q_\theta\,d\theta+Q_\nu\,d\nu+Q_k\,dk_{na},'
assert s.count(old) == 1
s = s.replace(old, new)
needle = '其余输入通过 dC、dr、dc 的真实计算图继续反传。'
assert s.count(needle) == 1
s = s.replace(needle, '这里 h 的直接 bar 固定其余显式输入；C、r、c、s、u、偏好若也依赖 h，再沿各自实际图累加，不在 F_h 中重复计账。' + needle)
needle = '完整 generator 梯度既有'
assert s.count(needle) == 1
s = s.replace(needle, '式(20)的 Q_a 固定其余显式输入；固定枚举动作可令 da=0。若聚合器另显含 t 或 h，分别补 Q_t dt、Q_h dh；后继、费用及偏好路径不可重复计入 Q_a。\n\n' + needle)
a = appendix.decode()
start = a.index('## D10.')
end = a.index('## 交叉核对范围', start)
section = corr[corr.index('## C03.'):corr.index('## 保留的界限')]
section = section.replace('## C03. 附录 D10：别名历史的最优性见证须排除共同第三最优', '## D10. 状态别名的最优性冲突：不相交的最优动作集合', 1)
a = a[:start] + section + '\n' + a[end:]
save('JOINT_TRAINING_INTERFACE_ZH.md', s.encode())
save('DERIVATIONS_ZH.md', a.encode())
diff = ''.join(difflib.unified_diff(main.decode().splitlines(True), s.splitlines(True), fromfile='v1/JOINT_TRAINING_INTERFACE_ZH.md', tofile='v2/JOINT_TRAINING_INTERFACE_ZH.md'))
diff += ''.join(difflib.unified_diff(appendix.decode().splitlines(True), a.splitlines(True), fromfile='v1/DERIVATIONS_ZH.md', tofile='v2/DERIVATIONS_ZH.md'))
save('REVIEWED_CORRECTIONS.patch', diff.encode())
for name in ['SOURCES.json', 'OBSERVED_STATUS.json', 'INTERFACE_CONTRACT.json', 'AUTHORING_SCOPE.json']:
    save(name, (BASE / name).read_bytes())
save('CORRIGENDUM_ZH.md', corr.encode())
save('INDEPENDENT_REVIEW_ZH.md', (PEER / 'REVIEW_ZH.md').read_bytes())
save('provenance/V1_COMPLETE.original.zip', (BASE / 'COMPLETE.original.zip').read_bytes())
save('provenance/CORRIGENDUM_COMPLETE.original.zip', (CORR / 'COMPLETE.original.zip').read_bytes())
save('provenance/PEER_COMPLETE.original.zip', (PEER / 'COMPLETE_PEER.original.zip').read_bytes())
cuts = [0, s.index('## 5. 归一化 CE'), s.index('## 9. Stop'), len(s)]
chapter_names = ['01_State_Control_Preference_ZH.md', '02_Recursive_Joint_Gradients_ZH.md', '03_Events_Constraints_Implementation_ZH.md']
for i, name in enumerate(chapter_names):
    chapter = s[cuts[i]:cuts[i + 1]]
    assert len(chapter.splitlines()) <= 500
    save(name, chapter.encode())
readme = '''# 全模态 NDU 联合训练接口 V2

本版合并全文独立复审确认的三项更正：连续控制的直接 Q_a 链、可变持续时间的 h-bar，以及状态别名最优性见证所需的不相交 argmax 条件。原 V1、独立复审和更正原包完整保存在 provenance/；没有改写旧版本或任何科学实验。

完整正文见 COMPLETE.original.zip 中的 JOINT_TRAINING_INTERFACE_ZH.md。GitHub 可按章节直接阅读：

1. [状态、连续控制与偏好](01_State_Control_Preference_ZH.md)
2. [递归效用与联合梯度](02_Recursive_Joint_Gradients_ZH.md)
3. [事件、质量约束与实现](03_Events_Constraints_Implementation_ZH.md)
4. [十项推导与反例](DERIVATIONS_ZH.md)

文稿的执行范围只指其编写与复审：本次编辑没有调用候选、模型或数值求值。文稿中旧实际状态保留原观察范围；后续严格区间实验及保存数据验收另有真实作业与原件。理论接口设计不是当前后端的生产 ABI，既有条件证明不能代替未完成的联合训练和自然四模态质量验证。

当前严格区间实际已确认：原48个训练情境、原初始与第16步owner下，NDU严格上升而硬质量严格下降，因此二者合取的接受条件不满足。此结果适用于预声明的word-real问题，不是IEEE全程序的统一误差证明；完整原件另行发布。
'''
save('README_ZH.md', readme.encode())
files = {p.relative_to(OUT).as_posix(): pin(p.read_bytes()) for p in sorted(OUT.rglob('*')) if p.is_file()}
manifest = {'schema': 'ndu.joint-training-interface.reviewed-document.v2', 'files': files,
            'original_main': pin(main), 'original_appendix': pin(appendix),
            'corrections_applied': ['Q_a direct control path', 'variable duration h VJP', 'disjoint argmax alias witness'],
            'new_scientific_calls_in_document_preparation': 0}
save('MANIFEST.json', (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode())
archive = OUT / 'COMPLETE.original.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for p in sorted(OUT.rglob('*')):
        if p.is_file() and p != archive:
            z.writestr(p.relative_to(OUT).as_posix(), p.read_bytes())
with zipfile.ZipFile(archive) as z:
    for name in z.namelist():
        assert z.read(name) == (OUT / name).read_bytes()
    members = len(z.namelist())
assert (BASE / 'JOINT_TRAINING_INTERFACE_ZH.md').read_bytes() == main
assert (BASE / 'DERIVATIONS_ZH.md').read_bytes() == appendix
print(json.dumps({'archive': pin(archive.read_bytes()), 'members': members, 'main': pin(s.encode()),
                  'appendix': pin(a.encode()), 'chapter_lines': {n: len((OUT / n).read_text().splitlines()) for n in chapter_names}}))
