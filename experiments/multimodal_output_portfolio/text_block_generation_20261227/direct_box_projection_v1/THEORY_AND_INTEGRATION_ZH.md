# T 的确定性盒投影：新候选规则与保存词复核

## 1. 原事实与本次范围

原 T V2 正常作业 `1a2b61ca61a-d253-3a9f9` 的终态仍是 FAILED。其科学返回已保存，完整返回解码阶段的 MemoryError 与 Direct 提案的参数盒拒绝是两件独立事实。本修订既不改原终态，也不把原 Direct 的零参数回退改记为采用了非零参数。

原 `tb2_training.inspect_return` 先验证 HiGHS 的 status/success、完整有限 F64 数组和参数盒，只有全部通过才计算精确 margin。保存的 Direct 数组只有两个参数大于4，因此原运行在计算任何 Direct margin 前返回 supported=False。这一拒绝符合原合同；它没有回答“对该 solver 返回做一个明确的新后处理，能否得到合法的正 margin 候选”。

本次只研究这一新问题。只读提取固定的已保存 complete-study capture，不调用 LP、T、encoder、codec、评分、native C0 或新目标源。已保存 capture 包含历史已曝光监督；输出只携带所需的标签、特征词、原 logit 词和原约束枚举，不携带目标正文。此范围不能称为未见数据测试。

## 2. 参数布局与新规则

原 LP 的6393个词依次为 `4×94×17` 个参数以及一个 gamma。其中每类的前16个分量是 weight，最后一个是 bias。这不是把全部 weight 后接全部 bias 的 BlockOwner 展平顺序。

对参数 j=0,…,6391 定义

\[
\widetilde\theta_j=\min\{4,\max\{-4,\theta_j\}\},\qquad
\delta_j=\widetilde\theta_j-\theta_j.
\]

gamma 不是模型参数，必须原字保留；原 gamma 的 `0<gamma≤4` 门不变。新函数只在严格越界的词上赋值为可精确表示的 ±4；所有未越界词（包括 +0 与 −0）直接复制，不经数值重构。原 OptimizeResult 及其中的 x 不可原位修改，投影值作为另一个返回对象保全。

两个已诊断的 Direct 越界词为：

| LP 索引 | slot | class index | ASCII | feature component | 原值 | 投影值 |
|---|---:|---:|---:|---:|---|---|
| 4531 | 2 | 78 | 111 | 9 | 4+3135/2^50 | 4 |
| 5891 | 3 | 64 | 97 | 9 | 4+3135/2^50 | 4 |

两者原 IEEE 小端词均为 `3f0c000000001040`，新词均为 `0000000000001040`。投影不改变其它6391个词（包含 gamma）。Shared 的原6392个参数全部在闭盒内，采用同一规则时投影应为逐字恒等。

## 3. 全部精确 margin 的定义

一条原约束由 `(sample_id, slot, offset, target_class, other_class)` 指定。令 f 是原保存的16个 F64 特征解释成的精确有理数，并附加 bias 分量 f16=1。令 L_t、L_c 是原完整头在该 offset 的两个保存 F64 logit 词解释成的精确有理数。beta 是固定原词1。真实仿射表达式的 margin 为

\[
m_r(\theta)=L_t-L_c+\beta\sum_{j=0}^{16}
f_j\bigl(\theta_{slot,t,j}-\theta_{slot,c,j}\bigr).
\]

这里使用原 logit 两词的精确差，不把 LP 中已经做过 F64 相减的 rhs 当成精确原差。solver 的 success、gamma 或内部可行性容差都不能替代这个检查。

**采用的精确候选门：**完整原 constraint_labels 无缺项、无重排、无更换标签；投影后的所有参数处于闭盒；所有原 margin 严格大于0。Direct 必须检查2个 sample×4个 slot×93个 competitor=744条；Shared 仍是10×4×93=3720条。这里没有重新优化或修改 gamma，也不宣称精确 LP 最优。

## 4. 扰动恒等式与可证误差界

对每条约束，线性性直接给出

\[
m_r(\widetilde\theta)-m_r(\theta)
=\beta\sum_j f_j(\delta_{slot,t,j}-\delta_{slot,c,j}).
\]

因此

\[
|m_r(\widetilde\theta)-m_r(\theta)|
\le |\beta|\sum_j|f_j|\bigl(|\delta_{slot,t,j}|+|\delta_{slot,c,j}|\bigr)
=\sum_j|a_{rj}|\,|\delta_j|.
\]

末式将一条约束的完整参数系数记为 a_r。证明只使用三角不等式，不需要 solver 可行、凸最优或经验容差。在此实际案例中，两修改位于不同 slot，每条约束最多涉及一个修改词，所以更具体地

\[
|\Delta m_r|\le\frac{3135}{2^{50}}|\beta f_9|
\le\frac{3135}{2^{50}}(1+2^{-24}),
\]

最后一步依赖原 matrix 准入的逐特征界，本次保存词分析会重新精确核对这一前提。逐约束还会保存有符号变化、实际三角界以及恒等式验证结果。若原最小精确 margin 大于全约束最大扰动界，便足以保证投影后严格正；实现仍直接计算全部投影后 margin，不只依赖这个充分界。

**不能省略新 margin 门。**一个完全由可表示 F64 词组成的标量反例为 epsilon=2^-48、f=beta=1、theta=4+epsilon、原 logit 差−4−epsilon/2。未投影 margin 为 epsilon/2>0，投影后为−epsilon/2<0。故“clip 一定无害”不成立，也不能仅检查变化量很小就采用。

## 5. 两条独立实现路线

新候选源码只添加 `tb2_box_projection.project_parameters`。`inspect_return` 保留原 status/success/shape/finite/gamma 门，替换原直接越盒拒绝为显式投影，再按原全部约束计算投影词的 Fraction margin。完整 raw solver 返回与 projected_x、变化词表在同一个原 `exact_T_margin_check` 返回中保全。

**不可漏掉的 owner 接线：**若 supported，`train` 必须从 `check['projected_x'][:6392].reshape(4,94,17)` 提取16维 weight 与 bias。若仍从 `returned['x']` 建 owner，精确检查与实际执行将使用不同参数，该修订无效。若新精确门拒绝，仍使用原 zero T 回退。

独立保存词验证器不导入新 projector 或训练模块，不依赖 NumPy/SciPy：它用 stdlib 解析两个原 NPY 的字节、直接解码 IEEE binary64 为 Fraction，先分别形成全部94类的精确 logit，再取744个差；另以系数差公式逐条交叉核对。它输出一个新名称的 projected NPY；原数组及旧 owner 完全不写入。

这项源码构造已经包括两种提案共同使用同一投影规则；不按结果给 Direct 单独放宽参数盒。投影的纯函数、完整源文本和差异均保存在本独立目录，原 V2 以及另一个仅修 MemoryError 的版本保持原字。最终 integrated profile 应有自己的 source manifest。

## 6. 预算、记录与下一次真实验收

外部 DP、两次 LP、T forward、codec、target-release、C0、fee 以及原科学 Meter 名称/调用矩阵不因这段后处理新增调用。新后处理本身不是免费：每次合法有限 LP 返回复制6393词，扫描6392参数，最多做12784个标量盒比较，保留完整 projected_x 和变化记录。此案例 Direct 改两词、Shared 改零词；新对象及记录字节须由 integrated profile 的保全预算实记，不应因外部 named-call 数不变而宣称内部算术为零。

投影后正 margin 证明的是保存词的**实数仿射表达式**。原 `text_block.forward` 实际采用逐项 F64 乘加、加 bias、乘 beta、加旧 logit，并经 first-maximum 与实际 compose/codec。因此新 candidate 必须在新授权的正常作业中执行相同完整真实输出、可见位不变、全模态评分、真实费用、共享/Direct 强基线与全 NDU/CE 验收。这里既没有执行该未来作业，也没有把新的精确候选当作已经产生了硬 payload 或收益。

原 Direct 零回退的实测只描述旧规则下的那个实际 endpoint，不能据其质量推断所有合法 Direct 参数都差。反过来，即使本次新精确 margin 全部为正，也不能据此改变旧记录或宣称新 Direct 已胜过共享策略。

## 7. 固定来源

- 原训练源：`ndu_text_block_owner_v2_runner/source/research/tb2_training.py`，7777B，SHA256 `b9f5550beef63c37f57f0692d3f7e68185d69005fa825a23c46a61f80adf83f8`。
- 原合同：`tb2_contract.py`，3747B，SHA256 `97874c58a535bdd13387c059d999890aa46bd91b86d94f5bd779d422084d3be4`。
- Direct 原 NPY：51272B，SHA256 `966746b85bcc199e2952d8383fdde18d1464e28dde075b095a4ba26523be43e9`。
- Shared 原 NPY：51272B，SHA256 `cee1ae3ea40c359ccc7e100fe0231e82c338322b067d8f2dcbbe50cff78dd3bd`。
- complete capture：`snapshot_001855_complete_T_study_return`，manifest SHA256 `4d1f843aa3c8d257a36f71e400a01e68827b6ab709b8a92894444811ec406b42`，frame SHA256 `016793389f2b7a024685494346be28ac836036550d5f5abe957e6f6e4a4fa389`。
- 已成功独立完整只读结果：`READBACK_RESULT.json`，SHA256 `0b123196e0ab7413137430b009057672c222f7006d5c317f8c4f9a2a1071a980`；10166项与原 FAILED 科学分别记录。

实际导出/精确复核数值、全控制原件及最终文件身份另见本目录随后冻结的 RESULT 和 HANDOFF；本文不提前填充未知结果。
