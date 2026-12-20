# raw 约束生成与初始不确定性控制器

本方案增加独立的 raw 终端实验，不修改旧自由生成的 36 候选。
保留 raw7 对照，并在任何新生成/测试评分前固定 uncertainty10。
primary 固定为 `ndu/uncertainty10/eta_1_256`；lambda 只由 calibration 选择。
encoder、decoder 均冻结。这里训练的是小型停止/精修 critic。

## 1. 有限停止问题与费用

初始生成完成后，历史 h 包含输入、该次 raw 输出、初始采样分数观测与已付费用。
两项条件矩为

\[
m_0(h)=E[e^{-q_0}\mid h],\qquad
m_1(h)=E[e^{\eta n_1-q_1}\mid h].
\]

已支付初始 token 费用在同一历史下是共同乘子，可以在停止/精修比较时约去。
计算 calibration/test 全局经验 CE 时仍须包括初始和已选精修的全部 token 费用。
真实条件矩已知时，`m1 < m0` 才精修给出该有限子问题的最优选择。
拟合条件矩存在误差，因此策略不自动拥有真实最优性保证。

raw ASCII 质量在 `[0,1]`，完成调用最多 64 tokens，包括末尾 EOS。
所以原有 log-moment 裁剪 `[-1,0]`、`[-1,64*eta]` 仍有效。
128-token 总预算与 64-token 保留量保持原样；本轮初始调用最多 64 tokens，
预算门通常不能区分样本，不能单凭这个实验宣称实现了复杂动态资源管理。

## 2. raw7 的退化与强凸性

raw 直接作为输出与特征输入，不清理空白、不删除引号、不投影已知字符。
FSA 完整输出保证长度正确、零已知违规、零未填下划线、ASCII 有效，因此

\[
x_{raw7}=(1,n/63,0,0,0,1,n_0/64).
\]

其设计秩至多三。七个坐标全部保留并正则化；不能把格式有效率当成语义质量证据。
对每个动作使用 `mean(exp(Xw)-z*Xw)+lambda*||w||²/2`，则

\[
\nabla^2L=N^{-1}X^\top\operatorname{diag}(e^{Xw})X+\lambda I\succeq\lambda I.
\]

lambda 为正使目标强凸且强制增长，所以即使不满秩也存在唯一最优解。
expected-value ridge 的同类结论成立。重复常数列在精确最优解处系数相等。
若两者之和为 b，最小正则为 `lambda*b²/4`；直接删除一列后通常变成 `lambda*b²/2`，
所以删列会改变已声明问题。新十维入口也保留原七坐标，不改旧冻结的七维入口。

## 3. uncertainty10 增加什么信息

后三坐标是初始调用所有非 EOS 步的：mean NLL/16、max NLL/16，分别裁剪到 `[0,1]`；
以及平均归一化熵。每步仅使用实际 `model.generate` 返回、已经过 mask、temperature、top-k、top-p 的有限 scores。
完整保留按 token ID 排序的支持集；top-k 并列可能超过 20，不能截断。
分数必须保留原 binary32 数值，统计在 binary64 中按冻结的 max-shift、exp、log、fsum 重算。
支持集大小为一时归一化熵为零；末尾 EOS 保留记录和验证，但不参与这三个均值/极值。

字段明确称为 normalized-score log probability/NLL/entropy。
它们是实际初始观测的确定性函数，不声称逐 bit 等于 GPU multinomial 的 FP32 概率，
也不声称是校准过的语义不确定性或真实后验。条件矩回归可以用这些观测作解释变量，
并不要求这些观测本身具有后验解释。新设计秩仍至多六，泛化能力仍需实测。

原始 GPU scores 的来源、完整支持、被选 token 和实际提交 token 必须绑定；
不能改用未过滤 logits、精修结果或目标答案。若平台数学库导致统计重放不一致，记录准入失败，
不能在看到测试结果后换数值阈值或加决策 deadband。

## 4. 预声明比较与隔离

两种特征 × 两种目标 × 三个费用率 × 三个 lambda，共 36 候选，每项两个头。
train 拟合，calibration 在每个特征/目标/费用率家族内选择 lambda；全部 36 候选、12 家族保留。
测试前冻结这 12 个学习策略及 always-initial/raw、always-refine/raw、input-copy，共 15 个策略。
三种费用率、全体 32 测试样本与四个参与者组全部报告，不能靠测试标签选赢家。

严格 raw FSA 使旧 known/unknown constraint gates 与 always-initial 等价，故不重复计算为独立比较。
真实在线比较另行固定源和调用计划，每个策略必须重新生成初始响应；离线 prefix replay 不算在线测量。
旧自由生成、旧在线运行以及新 raw 实验的测试标签持续隔离，直到待比较源、输出、weights 和决策全部固定。
