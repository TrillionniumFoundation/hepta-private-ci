"""Produce the fixed study's report and complete small patch/result archive."""
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import numpy as np
D=Path(__file__).resolve().parent
def load(prefix):return [json.loads((D/f'{prefix}-{s}.json').read_text()) for s in (17,41,73)]
seq,dep,joint=load('study'),load('deploy'),load('joint')
def mean(rows,f):return float(np.mean([f(r) for r in rows]))
def fmt(rows,f,n=2):return f'{mean(rows,f):.{n}f}'
def pct(rows,f):return fmt(rows,lambda r:100*f(r))
def ids(rows,f):return '/'.join(str(f(r)) for r in rows)
t=['# 对已训练 HCSN 的连续权重编辑是否能替代训练','',
'在原 COCO 开发集，逐张向 HCSN 图片塔读出层写入一条真实说明：8 张固定照片，3 个已训练模型，每图另外 4 条人工说明用于检验同图语义泛化。原生零空间正则方程能实施，读出层的等式约束能使单张图片立即精确命中写入的说明。后续写入会移动旧图；即使一次联合保住 8 个目标，剩余说明检索与 248 张未编辑图片也没有同步获得可靠提升。实验没有测到从随机初态取代前期两塔训练的路径。','',
'## 顺序写入','',
'正则行为使用 Fang 等的投影方程及旧编辑键惩罚；等式行为给当前目标施加硬约束，是另设的比较方法。三种子 17 / 41 / 73，表内检索为种子平均百分数。即时、最终精确均要求原始输出相对 L2 误差 ≤10⁻⁴ 且余弦 ≥0.99999。目标 R@1 对比全部 1,280 条说明；未写说明 I→T 在每张编辑图剔除本图那条写入说明后计分，反向 T→I 针对每图其余说明，图库 256 张。','',
'|方法|真保护键|旧编辑键惩罚|即时精确/8，各种子|最终精确/8，各种子|最终目标 R@1 %|同图其他说明 I→T R@5 %|同图其他说明 T→I R@5 %|未编辑图更换首选说明 %|权重相对 Frobenius 变化|',
'|---|---:|---|---|---|---:|---:|---:|---:|---:|']
for name,r0 in seq[0]['rows'].items():
    rows=[s['rows'][name] for s in seq]
    mode='原权重' if name=='none' else ('投影正则' if name.startswith('paper') else '单条等式')
    k=0 if name=='none' else int(name.split('_')[1]);history='—' if name=='none' else ('无' if 'no_history' in name else '有')
    t.append('|'+ '|'.join([mode,str(k),history,ids(rows,lambda r:r['immediate']['writes']),ids(rows,lambda r:r['retained']['writes']),pct(rows,lambda r:r['target_recall'][0]),pct(rows,lambda r:r['other_captions_i2t'][1]),pct(rows,lambda r:r['other_captions_t2i'][1]),pct(rows,lambda r:r['unedited_changed_top1']/248),fmt(rows,lambda r:r['weight_relative_fro'],3)])+'|')
t.extend(['','原模型在这 8 张预定图片上写入目标 R@1/5 均为 0；其他说明 I→T R@5 为 0，反向是 4.17%。其他未编辑照片上的原始 R@5 双向分别为 6.05% 和 4.57%。0/8/24 个保护键时，逐条等式法每步都使写入说明成为该图第一候选；最后三种子均只保住当前最后一条满足精确等式。8 个保护键时，投影正则法在所有种子的即时和最终精确计数都是 0，其他说明的反向 R@5 仍能从 4.17% 到 14.58%。未编辑图改首选只代表行为变化；完整的双向检索变化和向量漂移都在逐种子数据中。','',
'## 联合可解性','',
'看到连续写入存在遗忘后，另行先封协议，保持数据和目标完全相同，一次求最低 Frobenius 范数的投影矩阵改动并同时满足八项等式。若投影后的八个新键行满秩，整个约束系统可解；需要同时考虑旧键和新键之间的线性关系，单看保护键计数不足以保证可写。先使用先验封存的旧图集合求精确零空间，批量等式在该空间内用 SVD 求解。','',
'|真保护键|投影后 8 个新键的秩，各种子|联合精确/8，各种子|目标 R@1 %|其他说明 I→T/T→I R@5 %|未编辑图更换首选说明 %|权重相对变化|',
'|---:|---|---|---:|---:|---:|---:|'])
for k in ('0','8','24','32'):
    rows=[s['rows'][k] for s in joint]
    t.append('|'+ '|'.join([k,ids(rows,lambda r:r['projected_rank']),ids(rows,lambda r:r['joint']['writes']),pct(rows,lambda r:r['target_recall'][0]),pct(rows,lambda r:r['other_captions_i2t'][1])+' / '+pct(rows,lambda r:r['other_captions_t2i'][1]),pct(rows,lambda r:r['unedited_changed_top1']/248),fmt(rows,lambda r:r['weight_relative_fro'],3)])+'|')
t.extend(['',
'训练特征矩阵 2,048 × 32 在三个种子上均为满秩；最小/最大奇异值从 0.01328 到 0.01426。32 个由主元 QR 选出的真实旧图键也都张成 32 维，严格约束 ΔW K₀=0 此时强制 ΔW=0。所有 32 键组都逐位保留原生权重。局部保护只约束观察过的旧键张成的子空间，未编辑图的检索可随其他方向变化。8 张固定开发图每次使用相同的目标和图库，三种子并非 24 张独立图片。','',
'## 时间和可部署性','',
'|种子|原两塔 BP 冷启动至封存 s|冷启动完整 8 键保护编辑 s|其中校验/载入 s|提取真实键、目标向量及选键 s|8 次求解与写权重 ms|已存单头字节|',
'|---:|---:|---:|---:|---:|---:|---:|'])
for s,d in zip(seq,dep):
    t.append('|'+ '|'.join([str(s['seed']),f"{s['original_cold_to_seal_s']:.3f}",f"{d['cold_process_through_heads_saved_s']:.3f}",f"{d['load_s']:.3f}",f"{d['bank_s']:.3f}",f"{d['rows']['paper_8']['solve_apply_8_seconds']*1000:.3f}",str(d['heads_bytes'])])+'|')
t.extend(['','每个基座原有 71,968 个训练参数和 256 个 BP 更新；编辑只作用于包含 1,024 个元素的图塔末层权重矩阵，偏置和其他全部张量逐位保持。所有种子在完整图的 256 张前向输出与所存读出层特征重放核对通过。冷启动计时包括 Python/Torch、模型/训练输入摘要核验、2,048 张保护键候选及 8 张目标图编码、8 条目标说明编码和小权重文件写盘；逐方案的完整图库复核另计。冷进程得到的 8 键投影正则权重等于全开发集测量保存的权重，三次最大绝对差为 0。训练与编辑的任务和数据暴露不同，不能用两者时间比宣称取代预训练。','',
'## 文献与归因','',
'AlphaEdit 作者代码在第 130 行求解左投影正规方程，在第 148 行累计旧编辑键外积。本实验在精确正交补内求同一线性系统，采用预注册的无量纲 λ=1 和单输出层。另以作者形式重算，两者在三个种子、四组保护和八个实际新键上的最大绝对差为 '+f"{max(r['official_paper_vs_compact_vector_max_abs'] for s in joint for r in s['rows'].values()):.2e}"+'。模型使用真实图像塔与说明向量，未迁移作者对语言模型的层定位和 token 目标推断。BetaEdit 已在第 3 节明确论证满秩时严格零空间只含零，实际截断的近似零空间造成历史知识泄漏。此处新增实证是 HCSN 的真实键谱、写入/同图语义/未编辑图检索的分离、部署权重及计时。','',
'[AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html) · [原始实现，第 130–148 行](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/AlphaEdit_main.py#L130-L148) · [BetaEdit，IJCAI 2026，第 3 节](https://ijcai.org/proceedings/2026/508)','',
'完整逐次残差、秩、两向检索、未编辑图库的最大/均值漂移和实际 32×32 权重矩阵见同目录 evidence.zip，逐方法均从对应原生检查点装入，可用 study.py、joint.py 复现。预注册分别见 PROTOCOL.md 和 JOINT_PROTOCOL.md。'])
(D/'REPORT.zh.md').write_text('\n'.join(t)+'\n')
with ZipFile(D/'evidence.zip','w',ZIP_DEFLATED) as zf:
    for p in sorted([*D.glob('study-*.json'),*D.glob('deploy-*.json'),*D.glob('joint-*.json'),*D.glob('*-heads.npz')]):
        zf.write(p,p.name)
