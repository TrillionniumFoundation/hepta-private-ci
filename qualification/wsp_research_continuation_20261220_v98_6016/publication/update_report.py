from pathlib import Path
import hashlib

ROOT = Path('/tmp/wsp601614-v98-publication')
OLD = Path('/workspace/scratch/601614ff46a5/root_wsp_v97_continuation/publication_document/Hepta_Weight_Space_Programming_Research_20261218_ZH.md')
NAME = OLD.name
text = OLD.read_text()
assert hashlib.sha256(OLD.read_bytes()).hexdigest() == '297d517f3bd9789e3703b71d2649acdcb689b8a6367d6b3fe1cee38825423f3a'
BASE = 'https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v98_6016'

def replace(old, new):
    global text
    assert text.count(old) == 1, old[:120]
    text = text.replace(old, new)

replace('V96及以前的逐次推导、失败、来源和交付记录保留在', 'V97及以前的逐次推导、失败、来源和交付记录保留在')
replace('960d11519ff82c94d582d41c59c6a26e8d102cd1/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md)。生产者', '8eb55e912cfd17d006e3807dec5988c454afdb32/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md)。生产者')
replace('| 新64世界 | G完整；原整批E因预算失败；六片后继进入部署 | 尚无完整独立确认质量结论 |', '| 新64世界 | G完整；首片E00在前向前因Intel／AMD合同差异拒绝并正常释放 | 零新增质量结果；数值接口仍需解决 |')
replace('| 新32实体 | H2原件收取不完整；H3正常Colab执行已提交 | 最终质量须完整原件和评分验证 |', '| 新32实体 | H3正常T4执行、完整原件、297项独审及根重算完成 | 两主格式严格分28／31／26；仍是同H2已曝光样本 |\n| 固定B凸投影 | 一次实际求解；保存后19行精确半余量失败 | 原动作约束零违规；未进入机器质量评测 |\n| 四约束首次分歧 | 推导、独立审阅和3,072组精确资格完成 | 同时约束均值、完成、调用、pooled风险；尚非真实世界结果 |')
replace('本增量中投影仍处于源码准备，未发生的求解、候选和机器质量不计作结果；新64世界质量不参与其选参。', '''V1在求解器调用前发现启动模块清单缺少 `_sitebuiltins`，保留失败后完成一次导入诊断；V2仅加入6份固定启动文件，科学源码、输入、目标和门槛不变。唯一SLSQP调用约0.0245秒、2次迭代，整段CPU3.3097秒、wall3.3501秒，生成一个保存候选。

实际目标J约0.0024646388，父点约0.0773476222，射线约0.0773472240；两条原196维半径与保护字均通过。但4,133条精确半余量中19条为负，最坏约−2.8871×10^-16；原first-legal动作约束违规为零。这是更强半余量准入失败，还没有实际动作或收益失败结论。不可行点的负raw gap不能证明最优，原约4.8431×10^-9的gap门槛保持不变。[源码、原失败与实际结果](''' + BASE + '''/fixed_b49_q147_projection/README_ZH.md)

后继只读预检独立复算全部4,133行和原dual，证明固定全局有理数内缩虽能覆盖RN64误差，其原gap下界约9.7788×10^-7，已高于原阈值。因此没有生成这个必败候选，没有再次优化或放宽门槛。预检CPU2.3051秒、wall2.3119秒；新候选、Actor与PMF均为零。原保存候选的机器质量诊断作为另一明确范围继续准备；新64世界质量不参与选参。''')
anchor = '三臂原28事件统计族不变，只在完整64世界后沿原统计源汇总一次。预声明B/QB为独立补充族，五臂机制分析不借用三臂置信区间。'
replace(anchor, '''首片E00已通过正常HeptaRuntime Colab执行、收取全部25工件与2日志并确认释放。它在实际前向前拒绝：G为Intel Xeon，新分配设备为AMD EPYC。完整合同1,482个字段相同、五个CPU身份字段不同，OpenBLAS均记录Haswell。原记录未覆盖逐算子NumPy分派，因此不能从其他字段相同推导跨CPU位型等价，也不能直接删去身份门宣称原协议通过。实际Actor、表示重算、完整世界结果均为零；其余五片未派发。[完整失败及收取结果](''' + BASE + '''/neuron_fresh64_shards_v103/RESULT_REPORT_ZH.md)

V的六片分析源码已完成审阅：原世界框架与精确F64字不变，合计384次DP、384个PMF与128次归因；5百万有理运算预算明确分配，统计仅在完整64世界合并后执行一次。目前没有合格E并集，故V未运行。[冻结源码与协议](''' + BASE + '''/neuron_V_shards_v104/PROTOCOL_SOURCE_ZH.md)

''' + anchor)
start = text.index('新32实体H2完成224 forward')
end = text.index('\n## 8.', start)
text = text[:start] + '''### H3：同一32实体的完整证据复现

H2曾因运输不完整未闭合。H3在正常HeptaRuntime Colab T4完成同一固定父、E3、Adam端点和同一32实体，没有重抽或重选。全部608条原始生成、224次forward、72项PPL、3次臂后恢复与1次最终行为恢复均完整收取；独立审计297/297通过，根代理另从原始文本重算全部三类分数并核对恢复后的32条token／文本。H3是已曝光H2的完整性复现，不能再计作独立未见确认。[完整报告与原件](''' + BASE + '''/new32_H3_actual/RESULT_REPORT_ZH.md)

| 严格首行，每格式32例 | 父 | E3直接编辑 | Adam固定端点 |
|---|---:|---:|---:|
| 原模板 | 2 | 12 | 7 |
| Q&A | 0 | 1 | 1 |
| Arrow | 0 | 0 | 0 |
| Word／answer | 1 | 14 | 5 |
| 字段式 | 19 | 19 | 18 |
| 指令式 | 9 | 12 | 8 |
| 预声明主格式：字段＋指令 | 28/64 | 31/64 | 26/64 |

主格式E3相对父4项改善、1项回退（Comoros），相对Adam5项改善、零回退。严格完整输出与作者前缀分也全部保存；不用宽松分替代主评分，不把共享实体的六格式当作192个独立实体。相同24窗口PPL为17.34256／17.39992／17.38151，两编辑端点都较父略差。已知支持、实际范数与发现成本不匹配的限制仍成立。

![全部格式与同窗口PPL](''' + BASE.replace('/blob/', '/raw/') + '''/new32_H3_actual/figures/H3_ALL_FORMATS_AND_PPL.png)

本次worker CPU119.7427秒、wall157.0430秒；包装器至fsync为158.7032秒，控制层execute209.536秒、collect12.167秒，嵌套时间不相加。新增反向传播、优化器和编辑调用均为零。这轮测得有限主格式改善，同时确认跨格式能力不稳定；它没有改变旧114实体上E3未通过综合门的事实。
''' + text[end:]
row = '| [REA原始指南](https://github.com/morluto/rea/blob/main/docs/rea-guide.md) | 观察绑定目标、生产者、限制与验证义务 | 用于WSP设计；未安装REA替代HIA工具链 |'
replace(row, row + '\n| [Tool Use and Reasoning](https://arxiv.org/html/2612.27474v1) | 将算术工具、激活访问、推理预算分别归因 | 新增原文方法及结果阅读；没有重跑14模型榜单 |\n| [Turing独立复现](https://www.turing.ac.uk/news/publications/replicating-weight-space-programming-writing-and-reading-neural-network-weights) | 程序生成基线、输入层先验与读取能力分开 | 原始机构报告及论文入口核对；没有冒称已跑全部任务 |')
replace('### 从局部重构误差到价值损失', '''12月16日的Tool Use论文在14个开放模型上观察到明显可靠性差距；其工具成功项包含激活信息，不能统一解释为只看权重。论文也将32K与128K重试分列，并指出共享模型／提示的重复不是独立样本。Turing复现则发现部分成功更接近把程序编译成网络，输入层布局也能解释某些读取结果。由此本项目增加的设计要求是：程序本身、简单输入层读出、隐藏支持及等价置换必须分别作对照；这属于我们的实验设计推论，并非已经闭合自主电路定位。[原始来源审阅](''' + BASE + '''/literature/PRIMARY_SOURCE_UPDATE_ZH.md)

### 从局部重构误差到价值损失''')
replace('## 10. HIA原生子系统：已实现和仍需完成的边界', r'''### 四个硬约束与首次分歧：新完成的推导

主分支四约束参考问题同时要求收益下限、完成率下限、调用上限和pooled CVaR上限。此次补全了从可行teacher到真实候选的保留条件。环境与费用固定，状态保留充分历史、Reset阶段和累计费用，两个策略使用相同可观测信息；令首次分歧概率为δ，收益支持宽B、总调用成本范围K、尾质量β=1−α，则最保守的损失分别不超过

\[
B\delta,\quad\delta,\quad K\delta,\quad B\min(1,\delta/\beta).
\]

有利修改可能在零约束余量下发生，故还构造了更精细的单侧界。固定全局η，终端向量为\(Z=(R,S,C,(-R-\eta)_+)\)。仅沿共同前缀传播，在首分歧状态s停下，按其概率w(s)累加候选动作后续可达的L／U包络与teacher条件值差。收益、完成取下界；成本、hinge取上界，风险上界仍为\(\eta+H^{upper}/\beta\)。这不要求遍历候选完整续轨迹，但要求first-hit条件下teacher续值确由同一充分历史确定。混合策略的隐藏随机种子不得变成候选可用信息，完整实现成本需另计。

独立审阅后的v2推导及Fraction实现通过9节点DAG的16策略穷举：256策略对×4个η×3个β，共3,072组；12,288个逐通道分解恒等式全部成立，165组通过充分门且无误接收。另保留CVaR混合不凸、费用历史错误合并、零余量有利修改及首次分歧后不查询候选的反例／正例。CPU约1.08秒。2,907组未过充分门不等于实际质量失败；资格没有调用Hepta Actor、真实世界或新权重。[完整推导、代码和资格结果](''' + BASE + '''/first_hit_four_constraints/FOUR_CONSTRAINT_FIRST_DISAGREEMENT_v2_ZH.md)

## 10. HIA原生子系统：已实现和仍需完成的边界''')
replace('| 修复联合退化且保留Q增益 | 射线修好但等价B | 冻结凸投影、精确primal/dual与实际新策略收益 |', '| 修复联合退化且保留Q增益 | 射线等价B；投影实际19行半余量拒绝 | 同域存储修复或明确区分的原候选机器诊断，以及完整收益 |')
replace('| 独立世界确认 | G64完整，原E失败保留 | 六片完整E/V、原28事件统计、B/QB补充和五臂机制 |', '| 独立世界确认 | G64完整；E00跨CPU合同拒绝已收齐释放 | 数值接口闭合、完整E/V与原28事件统计，再作五臂机制 |')
replace('| GPT跨格式泛化 | E3旧114实体失败明确，D8完成 | 新32实体H3完整归档、三端点评分与配对结果 |', '| GPT跨格式泛化 | D8与H3完整；H3主分E3为31/64，跨格式仍不稳定 | 事先固定的新方法及独立样本确认，全部格式和失败成本 |')
replace('| 状态／Reset／物理first-passage | 理论条件及限定族不可行见证 | 实际新表示／转移候选、稳定性和端到端实验 |', '| 状态／Reset／物理first-passage | 首分歧四约束推导与精确资格完成 | 真实状态、Reset和完整费用历史接合，实际候选及端到端实验 |')
start = text.index('本增量见[V97源码与证据]')
text = text[:start] + '''本增量见[V98源码与证据](''' + BASE + '''/PUBLICATION_INDEX.json)。上一版完整交付由固定提交[8eb55e9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8eb55e912cfd17d006e3807dec5988c454afdb32)保留。报告沿用固定文件名和同一Library条目，当前正文更新实际状态，旧失败及历史推导由不可变提交保留。

复核顺序为Pocket4只读状态、四臂和射线原结果、凸投影精确拒绝、四约束首次分歧推导、新64世界合同失败、H3完整原件与全格式比较、HIA事务边界。模型执行、科学质量、独立泛化和生产采用分别标记；尚未完成的环节继续明确列出。
'''
destination = ROOT / 'document' / NAME
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(text)
print(len(destination.read_bytes()), hashlib.sha256(destination.read_bytes()).hexdigest())
