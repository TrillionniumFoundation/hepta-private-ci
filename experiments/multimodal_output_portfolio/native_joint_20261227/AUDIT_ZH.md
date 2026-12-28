# Hepta 全模态 NDU 输出控制：全仓审计与实际交付

日期：2026-12-27（America/New_York）。审计基线 `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`；集成分支 `research/ndu-risk-belief-integration-20261227-fcc1`；[PR #8829](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8829)。本轮执行与既有分支的历史研究分别计数。

## 1. 判断和交付

**用户提出的路线可以定义成完整的受控生成问题：encoder 建立条件初态，Hepta Neuron/Cell 推进联合生成状态，控制器根据真实反馈调整各输出进程，训练和推理围绕同一个 episode 的 NDU 组织。** Merton 模型提供动态资源配置、风险暴露、预算机会成本和反馈优化的结构。全模态生成能力还需要实际 generator、decoder、联合数据与外部质量评价。

本轮完成模型推导、风险信息态与有限规划的 Rust 实现、精确有限实验、HIA 微核的原生验证、源归属和开发文档修复。交付形成可核查的控制层研究实现；真实四模态联合生成、总体分布最优性和生产闭环仍有第 10 节列出的工作。

| 文件 | 内容 |
|---|---|
| [CONTROL_MODEL_ZH.md](CONTROL_MODEL_ZH.md) | 完整状态、三类 portfolio、NDU/HJB、Merton QP、训练梯度和路线 |
| [RISK_BELIEF_ZH.md](RISK_BELIEF_ZH.md) | 信息态充分性、有限递推、反例、belief 和联合核误差 |
| [EPISODE_CONTRACT_ZH.md](EPISODE_CONTRACT_ZH.md) | 固定评价器和生成上下文的 episode 所有权 |
| [RISK_FILTER_CONTRACT_ZH.md](RISK_FILTER_CONTRACT_ZH.md) | 原生联合核、普通／风险状态、log-mass 和失败语义 |
| [RISK_PLANNER_CONTRACT_ZH.md](RISK_PLANNER_CONTRACT_ZH.md) | 有限时域、预算、节点上限和求解输出 |
| [RUNTIME_AUDIT_ZH.md](RUNTIME_AUDIT_ZH.md) | Runtime、云资源探测及 HIA 范围 |
| [hia/README_ZH.md](hia/README_ZH.md) | HIA 三次实现、证明、原生执行和完整测量 |
| [BUILD_SOURCE_AUDIT.json](BUILD_SOURCE_AUDIT.json) | 源码／构建／CI 范围及证据身份 |

## 2. 全仓范围与项目进度

### 2.1 审计口径

基线全仓索引有 **22,068 个 tracked entries**：`codex-rs` 10,424、`research` 8,526、`tools` 1,351、`qualification` 683。核对 Cargo 清单、模块／合同／源绑定、开发计划与相关研究链路；逐文件深审聚焦实际修改的三个 crate 和相关数学／实验。全仓索引不等于每一行代码的形式证明，本轮也没有运行整个产品的全部平台测试矩阵。

`codex-rs` 下 220 份 Cargo 清单包含 **53 个 codex-hepta-* package：52 个属于主 workspace，1 个为独立 fuzz workspace**。旧单层目录 glob 的 49 漏了 `ext/hepta-governance`、`ext/hepta-memory`、`ext/hepta-prompt`、`hepta-intuition/fuzz`。统计采用 package 身份与 workspace 成员资格。

开发注册表有 **40 个 canonical modules、205 个 contracts、67 个 data domains、58 个 protocols、91 个 work packages**。54 项 readiness 条目是 `closed_specification`，22 项 CNS 和 18 项 HNMF 是 `closed_reference`；不能把它们当作 94 个未关闭文档问题，也不能据此宣称生产能力已激活。另有 readiness 9 项、CNS 8 项外部门槛，HNMF 生产状态仍需对应独立证据。[开发检查](validation/OWNERSHIP_DECISION_CHECKS.json)

远端先后观察到 5,932 和 5,933 个 heads；后一次包含本集成分支。head 数不是功能完成度，也不表示已经合并所有分支。重新生成的库存文件说明精确树、观察时间与恢复身份。

### 2.2 固定研究快照

| 对象 | 提交 | 用途 |
|---|---|---|
| main | `a09f6a410113eea200c5d4651d1c61d8dc7e0fea` | 产品结构与集成基线 |
| output-control | `c689b229bcaaa1da160b5259ce99f72bb97ffad6` | 完整梯度、单调训练、停止／细化和期望预算组合 |
| joint-portfolio | `6e802aa9b714ecb400f4489b619693816728859d` | 联合输出与有限 continuation |
| stem-main | `e6be547abf9e97292df76b398bdd130e18865990` | 共享 encoder 等来源 |
| 本轮逻辑测试 | `ec5b962083b5711fff49749333e778403a41fe9a` | filter/planner，626 测试通过 |
| 格式与证据 | `0e86cdacd1ad852e66f055dbab648cabe2f4e9fc` | 格式化源码、Rust/HIA 完整日志 |
| 模型与归属 | `63084b1f23e061654671967a997cc795180c3930` | 完整推导、合同和 53/53 源归属 |

现已把有限控制、联合 emission、共享 encoder 和 episode 所有权整合到同一主干基线。研究代码、参考模型、实际训练产物与生产调用方分别判断；新风险 planner 尚未形成真实四模态 decoder 的生产调用链。

| 能力 | 当前证据 | 下一项验收 |
|---|---|---|
| NDU 任务与成本 | 规范、合同、有限模型 | 真实任务固定并校准外部质量目标 |
| 共享输入表示 | encoder 实现和测试 | 压缩后保留必要控制信息 |
| 联合输出控制 | 有限后继、测试、小型实验 | 真实 decoder、反馈与完整费用 |
| 部分观测风险控制 | 本轮证明、精确 oracle、Rust | 学习并校准真实联合核 |
| 联合参数训练 | 完整分支梯度、样本内改善 | 生成质量、独立分布、效率和规模 |
| HIA | 单行定点核原生验证 | 多步缩放、误差和端到端性能 |
| 全模态基座 | 尚无四种真实输出共同达标证据 | 数据、四类 decoder、联合训练和长期评估 |

各维度分母不同，不合成没有依据的完成百分比。

## 3. 从设想到可训练模型

### 3.1 Encoder 初值与 portfolio 语义

令输入为 `x=(text,audio,image,video,mask,timestamps)`，任务为 `J`：

\[
c=E_\phi(x,J),\qquad S_0=I_\iota(c,\xi,B_0,J),\quad \xi\sim p_0.
\]

条件 `c` 与生成随机性 `xi` 共同建立初态。完全确定的初值和动力学只产生确定输出；生成方向的 forward 与扩散训练的 forward noising 需区分。

联合状态包括四种 latent、神经／细胞记忆、偏好、各模态生成进度、已发布前缀、cache、资源、信息态、任务和模型版本。机器时间、媒体内容时间、生成时钟与训练迭代分别记账；已发布片段形成真实约束。

Portfolio 有三种实际含义：兼容 latent 的物理增量混合、随机选择动作／策略、分配计算时间。物理混合可有二次协方差；随机混合的指数矩按概率线性相加；独立扩散的时钟变换 `d tau_m=a_m dt` 产生 `sqrt(a_m) sigma_m dW_m`。误写成 `a_m sigma_m` 会改变风险结构。四种原始成品没有天然的线性相加规则。

已有冻结候选的期望预算组合是有限 LP，最优性覆盖已列候选与期望预算。逐路径预算、随机墙钟费用和峰值内存需要各自约束。

### 3.2 全局 NDU 与 Merton 类比

一般连续模型为

\[
dS_t=b_\theta dt+\sigma_\theta dW_t,\qquad
dU_t=-f_\rho(t,S_t,a_t,U_t,Z_t)dt+Z_t^\top dW_t,
\quad U_T=G_J(y_{1:4},c).
\]

选择合法反馈策略最大化 `U_0`。偏好驱动、效用驱动、联合协方差和 martingale representation 依原 NDU 规范明确；任意网络 driver 不自动适定或满足比较原理。本轮选固定 `eta>0` 的 entropic 特例：

\[
J(\pi)=-\eta^{-1}\log E^\pi e^{-\eta R},\qquad R=\sum_t r_t+G_J.
\]

必需输出、联合一致性和登记费用使用同一 episode 目标。初始输入与噪声也在 root 指数矩中积分，简单平均每个输入的 CE 一般不是同一目标。

对具有可加进展 `q` 的局部物理混合模型，设

\[
dq=(b_0+u^\top\mu)dt+u^\top\Sigma dW,\quad de=b_e dt+\Gamma dW,
\quad dB=-(c_0+k^\top u)dt,\quad r=r_0+\ell^\top u-\tfrac12u^\top Ru.
\]

相应 entropic HJB 的控制项恰为

\[
\max_{u\in\mathcal A}(h^\top u-\tfrac12u^\top M u),\qquad
M=(\eta V_q^2-V_{qq})\Sigma\Sigma^\top+R,
\]
\[
h=V_q\mu+\Sigma\Gamma^\top(\nabla_eV_q-\eta V_q\nabla_eV)+\ell-V_Bk.
\]

交叉项保留共同扰动的 hedging，`-V_Bk` 保留预算机会成本。`M` 正定、可行集合非空、闭凸时得到局部 QP；无约束解为 `M^{-1}h`。价值函数及导数仍须求解或学习，局部 QP 不给出整个神经模型的解析全局最优参数。[完整推导](CONTROL_MODEL_ZH.md)

## 4. 本轮关闭的状态充分性缺口

联合核 `P_t(r,j,o|i,a)` 保留收益、后继和观测的相关性。对观察历史 `h` 定义

\[
\alpha_t^h(i)=E[e^{-\eta\sum_{k<t}R_k}\mathbf1_{X_t=i,H_t=h}],\quad
(K_o^a\alpha)(j)=\sum_{i,r}\alpha(i)P_t(r,j,o|i,a)e^{-\eta r}.
\]

普通 posterior 描述现实隐状态条件概率；风险 belief `alpha/||alpha||_1` 保留全局目标所需的倾斜质量。累计已发生收益可见时两者相同；隐藏收益与当前状态相关时，普通 posterior 可能丢失控制信息。

有限时域与共同完整合法历史策略类下，精确递推为

\[
W_H(\alpha,b)=\sum_i\alpha_i e^{-\eta g_i},\qquad
W_t(\alpha,b)=\min_{a\in\mathcal A_t(b)}\sum_o W_{t+1}(K_o^a\alpha,b-c_t(a)).
\]

正齐次性允许动作选择使用归一化风险 belief。恢复完整 root 或条件累计 CE 时，须保留风险总质量和真实历史概率；`K` 已含观测质量，不能再乘一次普通观测概率。[证明](RISK_BELIEF_ZH.md)

### 4.1 精确反例

两个隐状态和独立标签各等概率。隐藏早期收益在状态与标签相同时为 0，否则为 2。两个标签下普通 posterior 都是 `(1/2,1/2)`，风险 belief 则为 `(4/5,1/5)` 和 `(1/5,4/5)`。后续 A/B 各奖励一个状态，观察权限和预算相同，`eta=ln 2`。

| 策略 | root 指数矩 | root CE |
|---|---:|---:|
| 完整历史／风险 belief 最优 | `3/8` | 1.415037499278844 |
| 仅普通 posterior 的最好策略 | `15/32` | 1.093109404391482 |

差为 `log2(5/4)=0.321928094887362`，来自避免状态压缩丢失信息。

![精确有限风险信息态反例](risk_belief_control.png)

### 4.2 实际参考验证与修复

新 `Fraction` 实验枚举 **48 个核、632 棵完整预算合法策略、64,768 条物理隐状态路径**，最优矩与风险 DP 逐项相等；384 次已观察收益的 `p=q`、48 次正齐次性、48 次近似 belief 策略损失界通过。物理 oracle 独立累计完整路径收益，在末端一次指数化。[新结果](risk_belief_results.json)

[独立复核](risk_belief_independent_review.json) 真实重跑两项参考实验并逐字节匹配，额外完成 728 次完整策略树检查和 4,864 个观察历史叶子检查；次数包含重复策略，叶子不计作物理路径。禁用风险递推 helper 后，物理 oracle 仍匹配四棵反例策略的独立手算。

修复的两个缺口是：当前动作可支付但后续强制阶段无法完成；近似模型的零概率观察在另一模型可达却缺失后续策略。实现现在预留未来最低费用和 decoder 成本，并为零支持分支补齐预算合法的完整 fallback。质量回归明确区分正确矩 `5/8`、重复乘观测概率得到的 `5/16` 和丢质量得到的 `1`。

执行环境重置丢失早期未提交脚本原字节；旧 641 策略／74,245 路径保留为 `pre_reset_*` 历史记录。新源码使用 `recovered-v2` 身份真实重跑，不沿用旧源码 SHA 或计数。当前脚本 SHA `88f850155e0cf553baf9c230ece7972435903d730a0bb4b92da300c04a6f7cb5`；结果 SHA `bb22833e20ed9493b9555efb66f92011636a7adcfa90859e58037ac51b0c2186`。

## 5. 从模型内最优到另一联合核上的执行

固定风险参数、总收益区间长度 `D`、共同完整合法历史策略类，设初态 TV 误差不超过 `delta0`，各阶段完整联合核的统一 TV 误差不超过 `epsilon_t`。共同质量耦合得到

\[
\Delta=1-(1-\delta_0)\prod_t(1-\epsilon_t),\qquad
\omega_\eta(D,\Delta)=\eta^{-1}\log[1+\Delta(e^{\eta D}-1)].
\]

同一完整策略的两模型 CE 差不超过 `omega`；经验核最优策略在另一核执行的损失不超过 `min(D,2 omega)`。模型内若只有 CE 单位的已证规划误差 `epsilon_plan`，且未包含在联合核中的独立外部评价偏差不超过 `b`，合并界为 `min(D,2 omega+2b+epsilon_plan)`。同一奖励误差不能重复计算。

该界要求统一核误差确实成立及共同合法策略类。它不把平均训练损失转成总体统一误差，也不保证罕见观察条件化后的 belief 误差仍小。过滤器属于策略内部，比较时冻结同一个过滤器和完整 fallback。[推导](RISK_BELIEF_ZH.md)

独立 [核转移实验](kernel_transfer_results.json) 枚举 25 棵完整策略、350 条物理路径，全部路径 TV、CE、外部评价偏差检查通过。

| 量 | 实际值 |
|---|---:|
| 路径 TV 上界 | `637151/8388608` |
| 最大枚举路径 TV | `391073/8388608` |
| 模型最优策略转移后的实际 CE 损失 | 0.02237356548 |
| 对应条件上界 | 1.23023026548 |
| 独立评价偏差下的实际损失 | 0.58441477451 |
| 对应条件上界 | 2.84494010960 |

这些核是明确构造的有限参考分布；接真实模型还需学习、检验并约束联合核误差。

## 6. Rust 集成与验证

`JointPortfolioEpisodeV1` 绑定 MP1 session、不可变评价器和冻结生成上下文，保留实际 refinement 与 Emit acknowledgement。风险参数、模型和目标不能在 episode 内静默替换。测试使用真实 Rust owner／valuator 和摘要 fixture；未把 fixture 计作自然媒体 decoder。

`FrozenRiskObservationModelV1` 绑定模型、风险参数、状态／动作／观测编码和奖励单位；filter 保留普通 posterior、风险 belief、历史 log-probability 与 log risk-mass。最大 64 隐状态、16 动作、64 观测、16,384 原子，采用稳定 log-sum-exp 和补偿求和。模型不一致、真实不可能观测、正质量丢失分别报错。

实际测试发现确定事件和常数收益的浮点重构可能制造虚假的非零 log 增量，现按结构恒等式修复：完整事件 log-probability 为 0，完整风险支持上的常数奖励 log 倾斜为 `-eta*c`。没有用任意 epsilon 截断代替条件。

`risk_finite_horizon` 支持 1–4 强制阶段、各阶段合法动作、确定成本、终端保留费及状态收益，节点上限为 1–65,536。只有完整求解成功才返回结果；取消、上限耗尽或数值失败不会返回声称最优的部分解。输出区分未来、历史联合和条件累计 log-moment。

| 验证 | 实际结果 | 证据 |
|---|---|---|
| 三个修改 crate 的 `just test` | **626 passed，1 skipped** | [FINAL_NATIVE_TESTS.json](validation/FINAL_NATIVE_TESTS.json) 和完整日志 |
| 同范围 `just fix` | exit 0 | 同上；已有 CLI dead_code warning 保留 |
| `just fmt --base a09f6a...` | exit 0 | 同上；格式化文件摘要绑定 |
| 严格模块注册表 | 53/53 对齐，exit 0 | [归属验证](validation/OWNERSHIP_DECISION_CHECKS.json) |
| 开发文档／派生索引 | PASS，exit 0 | 同上 |
| `just bazel-lock-update` | exit 0，锁文件逐字节不变 | [Bazel 验证](validation/BAZEL_LOCK_VALIDATION.json) |

测试逻辑提交为 `ec5b962...`。随后四个风险文件仅格式化，其 SHA 见验证记录。唯一跳过项涉及未提供的私有 E64 fixture，没有计作通过。F64 实现有明确失败语义；有限样例通过不构成所有输入的舍入误差证明。

Bazel 首次遇到共享 repo-contents cache 不完整，第二次暴露 sparse checkout 缺少本地 `tools/argument-comment-lint`，补齐工具源码后以任务独立缓存完成。最终 job `1a2ba22caf0-49c7-21c7` 的命令以 `set -eu` 传播失败，真实退出 0；关键依赖与构建输入同本地逐项匹配。`MODULE.bazel.lock` SHA 为 `0e69d65397445cb33f2b811d46d221099452059e76433598586d646f7d8e6f29`，无锁文件修改。

原 `codex-hepta-compiled-use` 缺 canonical source owner，历史 caller 未证明唯一归属。本轮明确作出新责任分配：`runtime.codex`，owner `codex-integration`，deputy `agent-runtime`。同步文档与绑定后 53/53 对齐。该根目录在原 sourceBase 中确实存在，已按 GitHub tree 对象核实；归属修复没有改写历史执行证据或开启生产权限。[历史树证据](validation/COMPILED_USE_BASE_TREE_PROOF.json)

## 7. HIA 的实际作用

本轮实现两个风险质量的受限单行更新：

```text
ndu_risk_weighted_row_q24_q16(m0:u32,m1:u32,k0:u32,k1:u32) -> u64
```

质量为 Q24、核系数为 Q16；合法整数域为全 u32 质量和 `0 <= k_i <= 2^24`，允许实值核系数大于 1。超界系数入口拒绝。合法结果为精确整数 `m0*k0+m1*k1`，实值尺度 `2^-40`。guard 后上界

\[
2(2^{32}-1)2^{24}=2^{57}-2^{25}<2^{64}
\]

保证无溢出。三次实际尝试依次遇到 checked cast、checked multiply 的 Safe Core 支持限制；最终通过无损扩宽和已证明范围内的 wrap 运算，得到 Core admission、actual-ELF encoding、独立 Core→ELF lowering refinement 三项 `proved`。独立验证实际使用 Z3 4.15.4、五个查询。

**170 个冻结输入，baseline/candidate 各执行一次，340 项原生观测全部与 Fraction oracle 相同**：81 边界组合、64 随机合法输入、18 非法拒绝、7 理论／恒等／大于 1 系数输入。完整测量无损压缩并核对原始 SHA，重放器默认要求最终 lowering 已证明。

baseline 与 candidate 为同一 ELF，结果 unchanged；这是功能和编译一致性验证，没有速度提升结论。当前 worker 仍由 Python 宿主承载，单函数证明依赖回执声明的 Safe Core、ABI、loader、solver 假设。合法输出可超出下一轮 u32/Q24 输入域，多步 filter 需显式缩放、log-mass 和量化误差处理。[完整源码、失败诊断与回执](hia/README_ZH.md)

## 8. 既有模型实验揭示的优先级

固定 output-control 快照的完整联合训练覆盖 1,078 输入、每输入 320 条完整生成分支；三个种子共 170 次线搜索试验，48 次接受、122 次拒绝。接受更新满足完整训练集合的指数矩改善。16 次迭代上限不构成驻点或全局参数最优；实现使用 reverse-mode 自动微分，仍属于 BP。

既有冻结 MNIST 测试为 10,000 样本、三个种子：

| 策略 | root CE 均值 | 实际平均 MAC |
|---|---:|---:|
| STOP | 0.0336648884 | 5,792.00 |
| R3 expected-net | 0.0258388762 | 7,738.96 |
| R3 moment | 0.0251546243 | 7,809.21 |
| 旧 RN | 0.0160943671 | 9,649.84 |

主 token accuracy 约 14%–15%；R3 moment 在三个种子中的 CE 均低于 expected-net，STOP 平均 CE 最高。生成器和细化动力学仍需改进；削减无效细化可以改善含成本 NDU，不能据此推断生成能力增强。数字类别 token 和 8×8 图像也没有覆盖自然文字、语音和视频。

这些是固定历史提交的结果，不计作本轮训练。负向对照保留，不能因测试不理想而把独立测试集重新作为调参数据。来源：[单调训练结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c689b229bcaaa1da160b5259ce99f72bb97ffad6/experiments/multimodal_output_portfolio/monotone_joint_20261227/RESULTS_ZH.md)、[冻结后评估](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c689b229bcaaa1da160b5259ce99f72bb97ffad6/experiments/multimodal_output_portfolio/continuation_20261227/POST_EVALUATION_ZH.md)。

## 9. 联合训练和推理的接续路线

参数 `Theta` 包括 encoder、initializer、Hepta 动力学、decoder、actor，以及实际参与动作计算的 critic／求解器依赖。令 `M(Theta)=E_{p_Theta}exp(-eta R_Theta)`。在共同支持、可微、允许交换积分与微分的条件下，固定轨迹坐标给出

\[
\nabla_\Theta J=E_{\widetilde p_\Theta}
[\nabla_\Theta R_\Theta-\eta^{-1}\nabla_\Theta\log p_\Theta],\qquad
\widetilde p_\Theta=p_\Theta e^{-\eta R_\Theta}/M.
\]

连续部分可用参数无关噪声的完整 pathwise 导数；离散 token、专家、停止分支需精确求和或 score-function 项。同一依赖不能重复求导。冻结动作成本的路径内导数可能为零，其期望成本仍随动作概率改变。

训练有三项职责：生成器学习联合输出分布，critic 估计固定任务 continuation，actor 根据实际状态作合法选择。先通过合适的生成监督建立 decoder 能力，再加入联合一致性和 NDU。推理时冻结模型与评价语义，从实际 refinement 后继更新状态、重算合法动作，最后校验真实 Emit 和费用。

| 阶段 | 直接工作 | 验收出口 |
|---|---|---|
| 冻结生成器的反馈接线 | generator/decoder、联合状态、refinement/Emit、全链费用 | 同模型／观察／预算下对比固定调度、greedy、风险控制与 STOP |
| 小型联合训练 | 核对全参数梯度后更新 encoder／动力学／decoder／actor | 生成质量、一致性、尾部失败和全成本共同改善，独立数据有效 |
| 四模态和流式扩展 | 联合数据、异步钟、已发布前缀、reset、cache | 四种输出完整交付，长任务与分布变化下满足质量和预算 |
| HIA 热点迁移 | 多步缩放、正质量更新、budget guard、continuation | 语义一致、误差有界，真实端到端收益可测 |

有限 continuation-vector 可把已知核控制器表示为正向量、预算索引、动作／观测指针。在线执行是风险过滤、正点积和合法候选最小化，逐分量支配剪枝有精确意义。规模仍可能指数增长，压缩和截断需额外误差分析。它给出可编程控制层，并不直接解出基座模型的最优权重。

## 10. 资源、剩余工作和交付状态

已优先通过 Hepta Runtime 实际探测 Colab/Kaggle：三个 Colab 为 `AUTH_KEYRING_LOCKED`，三个 Kaggle 为 `HTTP_ERROR`，均未取得可用计算 lease。随后用 ROG 执行 Rust 构建测试，HIA 使用正式服务的原生 host。没有把未分配云任务计作实验，也没有创建小时续研任务。[运行观测](RUNTIME_OBSERVATIONS.json)

目标级剩余问题：

1. **真实联合生成能力。** 四类 decoder、联合数据和冻结评价须在同一任务下工作；现有小型生成质量不足以承担基座。
2. **真实联合核和信息态。** 从实际反馈学习并校准 reward–successor–observation 关系，判断隐藏累计收益是否存在，检验表示压缩损失。
3. **完整执行闭环。** risk planner、episode owner、动态信息态与 decoder 尚未形成生产调用链。冻结 generation context 不能静默替换，变化的 belief 需要独立受控状态所有权。
4. **全链费用和规模。** 纳入 encoder、actor、critic、decoder、cache、重试、传输、随机机器时间及内存；有限确定费用实例尚未覆盖。
5. **HIA 多步和性能。** 单行微核已验证；继续处理缩放、一般实数误差、完整 filter 和真实收益测量。
6. **模型外保证和学习。** 总体核误差、评价误差、规划误差分别建立；样本下降及有限策略最优不等于神经参数全局最优。
7. **主干集成。** Rust、Bazel 和静态文档门槛已有实际结果；受保护 main 的必需 CI／架构检查仍按 PR 状态处理，研究分支推送不等于主干上线。

工作按数学、实现、运行验证和独立审查并行完成，交付包含源码、结果、失败诊断和复现入口。累计计算时间、历史云实验或后台等待不作为连续二十小时主动研究；上述目标级问题尚未闭合时，不标为“全部 blocker 已闭合”。

## 11. 依据与既有研究

递归随机效用、Merton 控制及风险敏感部分观测信息态有既有理论来源。本轮结果是与 Hepta 生成合同对齐的具体推导、反例、误差接口和实现。

- [Duffie & Epstein, Stochastic Differential Utility, Econometrica, 1992](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。
- [Merton, Optimum Consumption and Portfolio Rules in a Continuous-Time Model, Journal of Economic Theory, 1971](https://www.sfu.ca/~kkasa/Merton_71.pdf)。
- [Bäuerle & Rieder, Partially Observable Risk-Sensitive Markov Decision Processes, Mathematics of Operations Research, 2017](https://pubsonline.informs.org/doi/10.1287/moor.2016.0844)。
- [Lipman 等, Flow Matching for Generative Modeling, ICLR 2023](https://openreview.net/pdf?id=PqvMRDCJT9t)。
- [Bao 等, One Transformer Fits All Distributions in Multi-Modal Diffusion, ICML 2023](https://proceedings.mlr.press/v202/bao23a.html)。
- [基线 NDU FBSDE 规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/docs/learning/NDU_FBSDE_SPEC.md)。
- [基线联合输出控制理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md)。
