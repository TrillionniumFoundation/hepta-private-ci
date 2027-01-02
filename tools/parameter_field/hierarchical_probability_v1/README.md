# 层次概率参数场：有界参考实现与实际实验

日期：2027-01-02（America/New_York）。

本目录实现固定 tree、固定 rational gates 上的概率参数场训练：同 parent 的稀疏责任统计、精确 raw 分片归并、树可行域上的全局 gap、非负系数 waterfill、实际 binary64 保存/读回，以及带有限精度误差的候选接受。它是 Python 参考实现，可作为后续 HIA 数值语义的对照。

**实际结果：**53 个独立 unittest 方法通过；冻结的 digits 首次实验接受 5 次更新后达到 mean gap≤0.1；50,000-token 首次规模实验完成一次代理更新，随后其实际 Q53 保存文件得到严格训练 NLL 下降验证；冻结子集 28 项测试在 Colab CPU 通过；ROG 与 desktop 的真实分片统计一致归并。后续同 gate softmax 的测试 NLL/准确率优于当前场，质量优势未成立。各项原始协议、源码、参数与结果分别登记，不能将 28 项云端资格扩成全部后续模块。

## 目录

| 文件 / 子目录 | 内容 |
| --- | --- |
| arithmetic.py / model.py | 累计有理算术预算、canonical tree、精确概率模型 |
| statistics.py | 完整 token 责任、raw counts、exact-once 合并、来源重算 |
| interval_statistics.py | 共同 dyadic 网格的 count 包围与树 gap 包围 |
| solver.py | 允许零系数的有限 active-set 行求解、同 parent 的代理更新 |
| saving.py | 网格投影、严格 manifest、实际 F64 bytes 的精确读回 |
| acceptance.py | 有向 inner gap、计数误差费用和接受/停止/未判定 |
| independent_oracle.py / test_*.py | 稠密叶展开、极点穷举、独立 KKT 与存储/区间回归 |
| DIGITS_PROTOCOL.json / run_digits.py | 首次运行前固定的 digits 协议及执行程序 |
| experiments/digits_first_run/ | 首次训练结果、全部已保存候选、冻结数据和独立复核 |
| scale/ | 50,000-token 输入、协议、冻结源码、首次结果和成本分析 |
| validation/ | 53 项最终测试及 28 项实际 Colab 执行证据 |
| figures/ / render_results.py | 从现有结果绘制的图，不重新训练 |

## 模型与目标

每个 component j 保存一棵概率树的条件行 q_j,n。节点 n 有 b_n 个子节点，q_j,n,e≥δ_n>0，行和严格等于 1。一个 token v 的 component 概率为路径乘积 P_jv。固定 gate π_ij≥0 且 Σ_jπ_ij=1，目标是

\[
F(P)=-\frac1W\sum_iw_i\log\left(\sum_j\pi_{ij}P_{j,y_i}\right),
\qquad W=\sum_iw_i>0.
\]

可行域在叶概率/子树质量坐标中由 μ(child)≥δ_n μ(parent) 等线性约束组成，因此是凸域。不能把这句话改成条件行 q 的乘积参数化联合凸。

当前 parent 的真实责任和 raw counts 为

\[
r_{ij}=\frac{\pi_{ij}P_{j,y_i}}{\sum_k\pi_{ik}P_{k,y_i}},
\qquad C_{jv}=\sum_{i:y_i=v}w_ir_{ij}.
\]

全局 raw 梯度为 g_jv=−C_jv/P_jv，且 ⟨g,P⟩=−W。每个 component 的线性最小化通过树动态规划完成：叶成本为 g；内部成本为 δ_nΣ_child a_child+(1−b_nδ_n)min_child a_child。因此 raw gap 为 −W−min⟨g,S⟩，mean gap 除以真实 W。未观察子树的成本为 0，但其在父节点的质量约束仍存在。

全局 gap 使用原固定 δ 域，候选代理使用当前 parent 的更强 lower=max(δ,cq_parent)。这两个域不可混淆。

## 同一代理、保存与接受

冻结当前 counts，component 总质量 n_j=Σ_vC_jv，使用共同叶代理 A_jv=C_jv+κn_jP_parent,jv。沿树汇总得到各节点系数，再解

\[
\min_q-\sum_e a_e\log q_e,\quad q_e\ge\ell_e,\quad\sum_eq_e=1.
\]

active-set 求解允许 a_e=0；部分零系数取 floor，全零行保持 parent。未见子树内部条件行保持，但祖先变化可以改变叶的绝对概率。

实际候选投影到 2^−p 网格，p≤53，严格保留行和和 lower。encode 写出的每个节点值可被 binary64 精确表示；decode 从实际 bytes 恢复 Fraction 并重新检查。深度 4 的路径乘积可以需要 212 位以上分母，因此**节点精确 F64 不代表整个路径可用 F64 精确计算**。

令真实 count 与 producer count 的 L1 误差≤E，计数误差费用取
τ⁺≥log(1/s_*)(1+κ)E，其中 s_*=δ_min^D。代码用 log2<7/10 得到全有理上界。当前 gap 包围为 [L,U]，保存候选的代理 gap 上界为 η⁺。

- U≤Wε：当前模型达到所声明凸目标的 ε 精度，candidate_adopted=False。
- L≥Wε/2 且 η⁺+τ⁺≤W d(ε/2)/2：接受实际保存候选，真实 mean NLL 下降至少 d(ε/2)/2。
- 其余情况：inconclusive；无效结构、来源或预算输入明确拒绝。

d 的完整有理表达见 solver.decrease_bound 和配套理论。它可能非常保守，有限数学下降界不等于高效计算复杂度。固定 53-bit 网格不保证对任意 ε 都能通过接受门。

## 可信输入与预算

merge_summaries、merge_interval_summaries 校验同 parent、同数据身份、exact-once 样本覆盖和真实总权重。它们**不证明远端 counts 来自真实计算**。完整来源验证须使用 verify_summary / verify_interval_summary，或另一已明确证明的来源验证合同。普通 hash 绑定文件身份，不证明 worker 数学诚实或数据保密。

interval profile 要求非负 dyadic 权重，分母≤2^32、分子≤64 bits。每样本责任先向外舍入，再汇总到共同网格；producer 由 largest-remainder 保持每条责任和为 1。随后梯度和每层 DP 也向外舍入，避免跨样本、跨叶互素分母持续增长。没有将任意 rational weights 静默改成 dyadic 权重；原 exact Dataset 接口仍有独立范围。

| 资源 | 当前固定限制 |
| --- | ---: |
| component 数 | 8 |
| token 数 | 65,536 |
| 总节点数 | 131,071 |
| 最大深度 / branching | 8 / 32 |
| 样本数 | 131,072 |
| 单请求累计 Budget.op | 2,000,000 |
| 外部有理数 / 结果 / 临时位数 | 1,024 / 4,096 / 8,194 |
| 单个 manifest / payload | 32 MiB |
| 保存节点精度 | 1–53 bits |
| 接受/区间精度 | 1–128 bits |

Budget 统计指定加减乘除比较调用；Python 控制流、部分结构比较、解析、hash、内存、IO 不包含在这个计数中。实际实验另记 wall、CPU、RSS 和 artifact bytes。不能把 Budget.op 次数写成 CPU 指令数或总成本。

## 可复现的已发生结果

digits 的协议在首跑前固定，1,347 train / 450 test；8 个训练集中心、64 像素/16 的固定特征、24-bit gate、96-bit责任/gap区间、53-bit节点，单一划分 seed=20270102。4 分片在该首跑中顺序执行于同一进程。

| 模型 | Train mean NLL | Test mean NLL | Test accuracy |
| --- | ---: | ---: | ---: |
| 初始 | 2.3568033310798433 | 2.3551600868359026 | 10.00% |
| 同 gate 的 direct-count baseline | 1.9277349194525695 | 1.9361627544979814 | 61.11% |
| 5 次接受更新后的实际文件 | 1.6698243511414381 | 1.6853499500493878 | 59.11% |

最终当前 mean gap 约为 0.0978742489962775。独立 120 位重算的完整结果落在保存的严格有理区间内，区间上界小于 0.1；此处短小数只作显示，不用于区间包含判定。独立 verifier 枚举 512 个树极点并核验全部 6 个 trace parent，不调用 production count/gap/decode。高精度交叉核验本身不是另一个有向舍入证明。

最终 test accuracy 比 direct-count baseline 少 9 个正确样本；该负面比较完整保留。首跑 wall（imports 后）9.97884 秒、1,460,241 累计操作、peak 331 bits。baseline wall 1.17681 秒，不能据此宣称本方法更快。该结果支持特定 NLL 目标及数值闭环，强基线追加比较见下节，尚未评价 LLM。

50,000-token 首次规模运行：K=2、103,224 标量参数、256 样本、255 个观察 token；活动内部节点 290/1,613；counts+gap 0.47138 秒、完整首跑 8.35331 秒、967,388 累计操作。一次 step 求解 580 行、修改 578 行，exact proxy inner_gap=0。该首跑未进行 saved-byte 接受或新 parent 的全局停止，实际记录保持这个范围。

### 后续验证与强基线

[strong_baselines](experiments/strong_baselines/README_ZH.md) 在原首次实验之后另行声明协议，固定原划分，每项只拟合一次，无超参搜索：

| 方法 | Test NLL | 正确数 / 450 | Accuracy |
| --- | ---: | ---: | ---: |
| 层次场最终文件 | 1.6853499500493878 | 266 | 59.11% |
| 同 8 gate softmax | 0.9779672468444646 | 347 | 77.11% |
| 原 64 像素 softmax | 0.14301330193218512 | 436 | 96.89% |

独立审阅核查了划分、训练集中心、Q24 gates、保存系数与所有指标。模型约束和算术不同，fit-only 时间不是完整流程的公平速度比较。当前结果不支持质量或效率优于这些强基线。

![Frozen split strong baselines](experiments/strong_baselines/figures/digits_strong_baseline_comparison.png)

[两机原始执行](experiments/two_host_final_counts/REPORT_ZH.md) 使用同一冻结最终 parent：ROG 337 行，desktop 1,010 行，合并 W=1,347。完整重算及独立 Fraction oracle 给出与首次最终 gap 完全相同的有理端点，7 个负例拒绝。客户端 dispatch 到下载约 46.319 秒，到 collector 完成约 73.727 秒；不声明加速，两个 worker 都暂存完整输入，不构成隐私协议。

[保存后 NLL 验证](../saved_loss_difference_v1/README_ZH.md) 使用原 50k candidate，不重跑 step。生产请求实际量化/写出 1,680,804 次操作，独立验证请求实际 decode/验证 939,749 次，合计 2,620,553 次；各请求各有一份 2m 预算。W=1,291 的 mean NLL 下降严格落在 [5.223840129540363132222178542381, 5.223840129540363132222178543073]。16 项独立测试和独立实际字节/有理级数核查通过。该状态没有替代原 η 接受门或当前全局 gap；单份 2m 覆盖全部流程的目标仍未达成。

## 复现

从仓库根目录运行，基础数值和测试只用 Python 标准库：

~~~sh
python3 -B -m unittest \
  tools.parameter_field.hierarchical_probability_v1.test_independent \
  tools.parameter_field.hierarchical_probability_v1.test_saving_independent \
  tools.parameter_field.hierarchical_probability_v1.test_interval_statistics \
  tools.parameter_field.hierarchical_probability_v1.test_acceptance_independent -v
~~~

digits 驱动另外需要 NumPy 和 scikit-learn；用新的输出目录：

~~~sh
python3 -B -m tools.parameter_field.hierarchical_probability_v1.run_digits --output /tmp/hepta_digits_new_run
~~~

已有首跑的 execution_source 保存当时 13 个源码文件，逐一匹配 result.json 的 hash。之后修复的零权重直接 inner_gap_upper precision 入口检查没有冒充成历史源码。首跑使用 W=1347、precision=96，不受该非法参数缺口影响。首次失败记录及修复后 12 项回归保留在 validation/acceptance_independent_review.md。

scale 的 run_scale.py 使用自己的 frozen_source，可用 --run --output 指定新目录复现；已有 run_0001 不应覆盖。绘图脚本仅消费现有 result.json。

## 当前工程位置

这套实现闭合了新层次 profile 的数值参考路径。仍需对实际语言/行动任务、未知 encoder、learnable gates、持续保护、多机端到端效率、原生 HIA 和 owner 激活分别给出证据。固定 K 概率混合还有输出凸包容量限制，扩大树词表不自动消除。具体跨仓审计、有限观测理论与组合结构研究见本次 hepta-papers 交付。
