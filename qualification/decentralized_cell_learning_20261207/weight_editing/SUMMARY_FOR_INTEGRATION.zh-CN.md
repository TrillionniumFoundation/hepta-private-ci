# 合并结论：可执行的无 BP 局部学习，与仍需优化的部分

**Hepta 可以把固定特征的线性读出、明确规则的计算编译，以及小型有约束的参数修复改成无 BP 路径；这一点已在本轮给出正向实例。** 它不能仅靠“有解析神经算子”推出任意表征、长时序策略与跨Cell组合均可一次求解。把这两层分开，能把研究预算放到真实剩余障碍上。

## 本轮新增结果

- **两个权重的实际正向修复：** 基于已经冻结的66参数 `typed_global`，只改pending→D、denied→F两个Q24系数。30个已知FSM规格案例从20/30到30/30，新扩展16个source-case从6/16到16/16，未授权commit尝试2到0；原30条轨迹全竞争动作margin保护通过，granted模式逐logit不变。实际调用已固定哈希的环境 `execute`。30case只有15种feature模式，新增16case只有8种模式；这是已知合同的穷举refinement，不是新增真实用户或独立heldout。
- **数值部署闭环：** 构造实数null-space编辑经Q24取整翻转旧动作的精确反例，给出保留新输出的整数修复，并实现165行精确动作保护检查器。另一反例证明小奇异值不能自动当精确零。
- **多教师查询缩减的严格条件：** 固定feature、样本、λ时，控制变量抽样目标通过ridge的未量化解仍条件无偏。精确枚举显示查询数可从完整池3次变成期望1.25次，但同目标的期望额外损失为6.175；这是方差代价。剪裁、Q24量化、argmax及接受筛选不保持原线性无偏结论。现有one-hot API不能直接接收可能为负的抽样pseudo-target。

最终权重修复artifact使用 `typed_contract_followon/metadata_corrected_v2/`。首轮继承了父ridge最优性元数据；v2追加修正该错误，把父拟合放在 `parent_fit_profile`，明确child不是ridge optimum，并绑定guard hash。首轮所有文件保留，v2全部权重和行为结果相同。独立agent复核了最小增量、各减1即违约、旧margin、完整轨迹事件和Q24映射。

## 文献与优化路径矩阵

| 路径/方法 | 可去掉什么 | 仍需什么 | 证据 |
|---|---|---|---|
| 固定feature的ridge/RLS/受保护线性头 | 该局部平方目标的迭代BP | feature与正确目标、矩阵求解、量化和行为验证；feature漂移须重新处理 | 当前Hepta dual-ridge源码及既有真实Qwen审计；本轮无偏目标推导 |
| 已知FSM/解析关系的weight program | 从明确规格到可达参数的梯度训练 | 正确schema、规则、可达性与部署验证；规则发现成本仍在 | 本轮2系数修复与原环境实际回放 |
| WeightCode v2 | 主协议中的目标模型梯度训练 | LLM推理、前向反馈、程序选择与跨任务保持；新旧组合仍可能失败 | 2026-11-26预印本；https://arxiv.org/html/2611.25476v2 |
| AlphaEdit | 最终局部写入可以解析 | 官方 `compute_z.py` 对目标隐藏向量执行 `loss.backward()` 和optimizer.step；投影统计也有成本 | ICLR2025；https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py |
| CrispEdit | 可预计算/摊销部分曲率与投影 | 每步仍计算编辑loss梯度并投影，默认设置含25步Adam；Gauss–Newton/K-FAC不是无BP | ICML2026；https://proceedings.mlr.press/v306/ikram26a.html ; https://arxiv.org/html/2602.15823v2 |
| VISTA | 缩减多教师逐轨迹评分查询 | 学生log-probability semi-gradient、LoRA/参数优化仍在；无偏是对detached更新条件成立 | 2026-12-04预印本；https://arxiv.org/html/2612.07534v1 |
| Uni-MOPD | 同base专家合并阶段无需训练 | 后续短期MOPD优化仍在；共享base条件不能扩到任意异构模型 | 2026-11-25预印本；https://arxiv.org/abs/2611.34397 |
| DAgger/GKD | 解决teacher-only数据与学生状态错配 | 学生访问状态上的教师/结果反馈及策略更新 | AISTATS2011与ICLR2024；https://proceedings.mlr.press/v15/ross11a.html ; https://proceedings.iclr.cc/paper_files/paper/2024/file/5be69a584901a26c521c2b51e40a4c20-Paper-Conference.pdf |

CrispEdit原文式(3)直接写投影编辑梯度，附录给出Adam步骤；VISTA原文式(1)后明确对学生log-prob求导、优势stop-gradient，只是教师评分不反向传播。两者都不能放进“全流程零BP”的实验组。WSP原作者也将其定位为读写权重的概念，概念本身不禁止梯度。

## 公平成本边界

比较必须固定相同初始模型、可改参数、任务信息、teacher查询/样本、部署精度和旧能力保留条件。完整时间为采集、encoder前向、诊断/LLM程序发现、求解、量化、验证、传输、加载与回滚之和。重复利用同一feature或程序时共享成本只计一次；训练baseline也应得到同样的已知规则与缓存。

可复用程序的成本优势条件是 `发现成本 + M×每次完整应用成本 < M×同质量传统训练成本`。参数写入很快、局部方程精确、或者没有调用backward，都不能单独证明总训练更便宜。新2系数实例的内部毫秒计时只度量小程序重放和规格检查，不是Agent规则发现成本，也不是与BP同条件比较。

## 对整体方向的影响

多教师系统应交换有来源的行为/结果与可复用编辑程序，并在适配后的语义端口上组合Cell。异构模型固定delta通常没有共同坐标；平均输出不能自动选出各教师长处。增加用户数只有在带来新覆盖、独立验证或可复用计算时才增加有用信息。下一步实证目标应是学生状态上的净任务收益、长时序新旧组合、全成本和独立贡献验证，而不是重复已有ridge优化精度实验。

完整推导、所有引用和复现文件见 `WSP_EVIDENCE_AND_Q24_REPORT.zh-CN.md`。
