# B49 同目标对照：历史去重与待审准备

**状态：方案与函数源码已准备，尚未冻结为可执行科学协议。新增训练、求解、模型/head、目标求值、候选和盲样本读取全部为 0。** 当前只用 `ast.parse` 检查语法，没有导入或运行比较模块。本文不授权运行，也不重用任何旧科学 key。

## 1. 已有比较不能回答什么

本次实际核对远端研究分支到 `dede259086a921b2f0fe54adbe26f90bad61ad35`，本轮 B49 发布到 `3f1c46d8bdb0e2fee59143994ad148b1f6065c53`。较 `521b5886` 新增的 v46 是 fixed177、原生 owner、坐标方法及来源保全，没有新的 B49 同目标训练结果。具体已读文件及原 SHA 在 `HISTORY_SELECTED_READS.json`；远端观测与增量路径另存。未声称审遍所有未列分支或设备上的未知任务。

| 既有工作 | 共同点 | 仍不匹配的关键项 |
|---|---|---|
| SAME50 直接 B49 LP 与 Adam2271-CE | BP4、可改 B49、固定 Q、部分共同状态、最后原参数门 | 50 与 2,271 支持不同；动作可行/最小改动与平均 CE 不同 |
| Protected2271 LP/QP 与 Adam2271-CE | 同 2,271 状态、49 参数、标签和保护门、原 R4/η | 线性充分条件下最小编辑与非线性 CE 不同 |
| 原 196 参数 reference solve 与 autograd196 | 同 33 世界、信息及 head 家族 | 保守凸内域与真实非线性域不同；BP 曾有更好的两个根值，不可笼统称训练失败 |
| Matched161 A3/BP4 | 同已曝光设计世界、固定 body、价值信息及质量门 | 不同连续可行域、反例路径与计算预算；不是本 B49 问题 |

上述协议自己也明确了这些限制。此前 Adam 的 1,000 步使用手写解析 CE 梯度，不能改称本方案的真实 autograd；此前 F32 repair 是第二个候选，失败和总成本继续保留。参见 [B49 v2 原协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_b49_adam_preparation_20261220_6016/v2/METHOD_FOR_REVIEW.md)、[196 参数对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_reference_autograd196_20261217_2a7/AUTOGRAD_196_RESULT_ZH.md)。

## 2. 先区分单状态可达与共享权重可达

固定 Q0..3 后，B49 只能改变一个 logit `z=hᵀb`，继而改变两个终端分数 `1−2p` 与 `2p−1`。它不能改变四个固定动作之间的排序，也不修改隐藏表示、递归 posterior、First-Passage/Reset 或转移律。

原 Protected2271 预检已经给出：所有单状态概率区间非空，2,271 个 H 原字均不同，没有完全同 H 的冲突；但这不意味着存在同一份 B49 同时实现这些区间。后续固定非负对偶见证及必要外域转移已排除固定 Q/H、原 2,271 目标和 η=1/2 下的理想模型与指定 native 实现，甚至不需要 R4 约束。原 NumPy 链的普适域排除不能由该结论自动继承。

因此不能为得到阳性结果删掉困难状态、把标签改为当前动作、放宽 η/R4 或隐藏某些回退。该结构障碍也不表示 B49 对一切任务无用。它仅表示本合同的严格全保护目标与这一固定参数族冲突。来源：[原点态与 LP 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_protected2271_b49_actual_20261220_6016/PROTECTED2271_ACTUAL_RESULT_ZH.md)、[去掉半径后仍排除的推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_B49_Eta_Box_Exclusion_Without_Radius_20261220_ZH.md)。

## 3. 一个最小、诚实的同目标问题

新的比较只回答：**在相同已保存状态、相同可改参数与相同目标函数上，结构化参数程序与固定预算 BP 的末点误差、质量和成本如何不同？** 它是优化后端诊断，不是预期全保护晋级实验，不是作者 GPT 搜索的复现，也不产生新 NDU 或 OOS 结论。

两臂共用原 BP4/R、CURRENT_H48、LABELS/MASKS、原选择与逐行身份。支持严格保持 SAME50∪BP4 原正确 2,267，共 2,271；剩下 17 行仅做最后已曝光评估。输入的 12 个原 SHA 从旧冻结协议原字复制，不重新选状态。新生成的两臂中间文件必须同一 SHA、同一行顺序。

采用已经保存的 `INNER_ROWS.jsonl`，不重新计算 log/exp 或扫描新的裕量。每行的 `L80/2^80`、`U80/2^80` 和原 `RN32_reserve` 给出原充分规划区间。固定一次向内 F64 转换：

\[
\ell_i=\operatorname{ceil}_{64}(L_i+\rho_i),\qquad
u_i=\operatorname{floor}_{64}(U_i-\rho_i).
\]

原 `MU=2^{-16}`、原 reserve 和状态 ID 均不重调。H49 是原 H48 加精确常数 1。两臂唯一目标完全相同：

\[
J(b)=\frac1{2\cdot2271}\sum_i
\left([\ell_i-h_i^Tb]_+^2+[h_i^Tb-u_i]_+^2\right).
\]

这是新的、明确声明的凸区间违约目标；**不能拿旧 CE 数字当成本目标 BP 结果**。J=0 只代表固定充分内域通过；J>0 也不等于错误状态数。最终动作保护仍要独立验证，且不会因 J 下降而放宽。

几何中心分别保留：盒以 BP4 B49 为中心；球以原 R 的 B49 为中心，平方预算为 `16−C_Q`，其中 `C_Q` 是固定 Q147 相对原 R 的精确平方差。两臂共用同一份 F64 连续域描述：盒端点取原半盒内最外侧 F32 格点；球半径取 `sqrt(16−C_Q)` 的固定向下 F64 包含。后者是共同的轻微内收，须报告它与原精确预算的差，不能把它称为原全域等价。

连续优化仅是数值提案。末点均使用同一既有 exact RN32→向内 F32 盒裁剪程序，一次产生每臂至多一份 checkpoint；随后独立核完整 196 维相对原 R 的平方范数≤16、每个 B49 相对 BP4≤1/2、Q147及所有非 B 字节不变。盒内裁剪不能替代 R4。失败保存、不重训、不缩步、不增第二个修复候选。

## 4. 两种算法与相同的终态比较

**解析参数程序。** 将每行两个正部残差写成非负松弛 `a_i,c_i`，增加 `a_i≥ell_i−h_iᵀb`、`c_i≥h_iᵀb−u_i`，配合相同盒和 SOC 球，形成一个 4,591 变量、9,232 锥行的问题。仅一次 Clarabel 构造和求解，最多 200 迭代、60 秒 solver wall，唯有 `Solved` 的唯一末点可进入降低。数值 status 不是精确最优证明；失败与原解、对偶、slack 全部保留。

源码使用整数 1 的松弛 Hessian 对角元，故 solver raw objective 恰为 `2271·J`，避免把 `1/2271` 的二进制近似当作另一套精确系数。报告共同 J 时除以 2,271，不能直接混用 raw objective。该方法没有神经反向传播，但锥优化器使用解析问题的数值线性代数/导数结构；不能宣传成“内部任何梯度算术都没有”。

**真实 autograd BP。** 在完全相同 H、上下界和 J 上，用 CPU F64 Torch 对单个仿射 B49 head 做 1,000 次真实 backward；Adam lr=.001、betas=(.9,.999)、eps=1e−8、无 weight decay、foreach/fused关闭。每步做相同连续盒∩球的固定 64 次二分近似投影。只取第 1,000 更新后的末点，1,001 次 surrogate forward；不选最佳中间点、不调学习率或 restart。它是冻结表示上的 head surrogate BP，不是完整 backbone 或原非线性 CE 训练。

两臂不会交换权重、末点、loss trace 或质量结果。代码无随机项。投影误差与 solver 容差都不能代替末点精确门；若一臂没有合格末点，仍完整报告该臂失败及成本，不改为另一算法。

**质量测量。** 至多一次共同 baseline 与两份合格候选的原 row-GEMV 头验证，共上限 6,864 次。同一冻结新平台、原 `4×48 @ h + b`、原 scalar sigmoid/双终端表达式及 first-legal argmax；禁止用 batch GEMM 或 `tanh(z/2)` 冒充原算术。固定 Q0..3 原字保持，并报告新 baseline 对历史 baseline 的全部差异。每臂完整核原 7,515 保护比较，保存全 2,288 行修复/回退和 SAME50/17 行分层。候选不合几何门则该臂 0 head。

对 baseline 和两份已生成的候选，再以 Fraction 对同一共享 F64 H/端点与实际 F32 参数求共同 J，最多 6,813 个 49 项精确行点积。这里不执行 exp，不从这些末点评估中再挑候选。J、动作质量和 R4/L∞分别报告；不把任何一个替代另外两个。

## 5. 成本与不隐藏的搜索范围

| 项目 | 预定上限或固定次数 |
|---|---:|
| 参数程序 solver 构造/solve | 各 1 |
| 神经 backward | BP 1,000；参数程序 0 |
| BP surrogate forward | 1,001 |
| BP 投影/49 维范数 | 1,000 / 至多 66,000 |
| 新存储 checkpoint | 每臂至多 1，总至多 2 |
| 连续迭代 | conic 至多 200、BP 1,000；不能只报“两个候选”隐藏迭代 |
| 原模型头/全 196 几何 | 至多 6,864 / 各臂独立，含原 bias |
| body、Actor、DP、新世界、OOS | 全 0 |

拟议单进程/单线程、每臂 CPU90s、wall120s、AS2GiB；父监督与解析/输入/包装/审查费用另列，不伪装 aggregate cgroup。CPU/wall和实际算子调用都报告，**不把固定迭代数称为等算力**。先验证 Colab/Kaggle 可用性，当前不存在已选 venue、环境冻结或执行授权 key。

## 6. 当前代码完成度与执行前具体依赖

`matched_interval_core.py` 已有共同目标、精确末点目标、literal conic 编译、单次 solver、固定投影与真正 Torch autograd 函数。只做 AST 解析，所有动态功能与实验计数仍为 0。模块直接运行会拒绝，当前没有可运行 launcher。

下一阶段若根决定该比较值得花费预算，仍须完成：

1. 从既有 Library 原件恢复 `INNER_ROWS.jsonl` 及完整旧 manifest，核每行 ID、L80/U80/reserve 与原 selection 的 join；不重新产生区间。原包 `Hepta_Protected_B49_2271_Local_Actual_Complete_20261220.private.zip`，3,671,758 B，SHA `08f530faebcc92f3e46bb4a50571b2c051ed6c5c7c6c1ec37600e109dba90b75`，Library ID `libfile_fde3_f-fddff3163a2881919bb5ac4ebef9c1ff_8da960a3c0b48191a74898256d846263`。
2. 固定共同输入编译器、两臂输出隔离、真实环境/依赖 pins、末点保存及完整原头验证器。源代码骨架不替代这些绑定。
3. 仅合成案例独立核 conic 符号与目标缩放、Torch 梯度和球∩盒投影；明确包含 R/BP4 中心不同的例子。未运行任何此类测试，不能先写 PASS。
4. 独立审阅完成后，再建立一个全 venue 唯一新 key、持久 claim、每阶段 started/completed/unknown 计数、异常终态与不重试约束。当前 JSON 的 `execution_admitted=false` 不可因复制文件自动改变。

## 7. 推荐顺序

真正可推进模型能力的主线是正在审查的共享 Q147/价值一致约束，或另外有依据的表示族变化。这个 B49 matched 方案只填补比较的公平性缺口，不解除已知共享可达性障碍。若研究资源紧张，应先完成有明确价值目标的主线；不存在为了等待该对照而继续对同一不可行 B49 全保护任务追加训练的理由。

本准备不改变原历史结果、方法结论、Frozen helpers、生产模型或任何盲 holdout。
