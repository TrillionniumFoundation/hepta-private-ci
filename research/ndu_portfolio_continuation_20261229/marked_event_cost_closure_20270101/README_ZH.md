# HCSN 全模态输出组合：当前审计与联合事件费用闭合

## 结论

把 encoder 输出接成生成过程的初始条件，再用同一个递归 NDU 控制多模态生成、计算分配、停止和提交，在明确状态、条件转移律和任务偏好后可以构成严格的随机控制问题。它可以作为 Hepta Neuron / Cell 的训练与推理架构。Merton 提供动态资源分配的参照；各生成过程的噪声、计算时钟和不可逆输出需要从实际接口重新建模。

固定审计基线为 `8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`。本次完整列出 55,836 个叶节点，并针对主目标阅读模型、控制、owner 和执行链；没有逐行审阅全部文件。完整范围和实际训练数值见 [当前主线审计](CURRENT_MAIN_AUDIT_ZH.md)。旧冻结记录保持其原始结果及时间顺序。

本轮已补齐原随机事件费用稿明确留下的有限模型接口：联合后继/费用 law、不变域、有限步与连续单调条件、收缩、时间离散误差和完整 rate/fee forcing。代码为纯 Python 标准库参考实现，10 项行为检查通过，另有 [27 项独立复核](INDEPENDENT_REVIEW_ZH.md)及[原始结果](INDEPENDENT_REVIEW.json)。原方差风险函数保持不变。

同时完成了两轮新的自然图像/语音四臂训练。第一轮的 24 个候选全部触发语音保留门，更新数为 0；根据局部下降推导缩小步长窗后，第二轮四臂各接受 2 次，共 8 次更新，验证和测试的两种模态误差均较初态降低。NDU 臂仍略低于同结构 mean 臂，语音仍弱于静音基线。两轮的原始记录、冻结源码、费用和独立复核均保留，见[第一轮实际结果](../baseline_preserving_training_20270101/ACTUAL_READOUT_ZH.md)与[第二轮实际结果](../baseline_preserving_training_20270101/step_window_v3/ACTUAL_READOUT_ZH.md)。

## 1. 现有框架已经走到哪里

| 层次 | 已有证据 | 当前实际边界 |
| --- | --- | --- |
| 四模态生成与 owner | 同一个 JointOwner 的实际四模态执行，44 次模型 action，进度 `[32,2,2,8]`；状态、预算、outbox 原子提交和恢复 | 四个独立自然请求，共同语义上下文尚未成立 |
| NDU 动态分配 | H36 完成/holding 偏好的实际生成与恢复，进度 `[32,2,2,0]` | 该目标按完成进度计价，不是完整内容质量效用；视频未完成 |
| Cell | Sparse、Temporal、TemporalV2、Program、PhaseBelief 都有当前入口 | 标准 Cell 仍按 activation argmax 选 one-hot 动作；绑定 NDU 身份不等于运行全局求解器 |
| 内容训练 | 历史四臂各六次更新；本轮另做保持初始函数、逐模态保留的两轮四臂实验 | 本轮第二轮有 8 次更新；NDU 的共同 U 仍略低于同结构 mean，语音仍输静音 |
| 上下文路径 | `E_t+C` 的原前缀函数、梯度和流式状态已有真实 Colab 资格；本轮零初始化残差保持起点并完成真实训练 | 改善是当前小规模开发留出上的局部结果，还没有全模态语义或泛化结论 |
| HIA | 递归、预算、投影、phase-belief 和软件 binary64 已有具体路径 | 完整生成训练图、设备加速及整体产品资格分别验收 |

历史执行记录与本轮新运行分别计数。历史来源见[四臂训练原记录](../natural_inputs/global_ndu_training_round_v1/README_ZH.md)、[结构化上下文原记录](../natural_inputs/structured_context_qualification_v1/README_ZH.md)；本轮两轮均在 ROG 的已有 PyTorch 环境实际执行，未把源码推演当作训练。

收尾还核读了并发主线至 `f50f058de7c228da558f6fa2a7212535b79df624` 的相关研究增量。Cell-history 到 plasticity 的 bootstrap、shared-terminal daemon owner 和 publication-history 恢复在基线已实现，不能记为 owner 缺失；未闭合的是普通任务触发、采用、不同下一任务使用与全局多模态动态 NDU 的组合。PhasePair 的完整 16 态 joint belief 也不能与标准 Mixed 五核或其 HIA 路由混为一项。具体来源见[当前 Cell 源码审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f50f058de7c228da558f6fa2a7212535b79df624/research/cell_system_review_20261231/CELL_FRAMEWORK_SOURCE_AUDIT_20270101_ZH.md)及[Cell 状态第 12 节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f50f058de7c228da558f6fa2a7212535b79df624/research/cell_system_review_20261231/CURRENT_CELL_SYSTEM_STATUS_ZH.md)。

## 2. 输入到初值，保留生成所需的信息

建议状态分成编码记忆、动态生成状态和执行状态：

\[
(E,C)=\operatorname{Encoder}_{\eta}(x),\qquad
z_0^m=G^m_\eta(E,C,\xi_0^m),
\]
\[
S_t=(E_t,C,z_t^{1:M},y_{\le t}^{1:M},b_t,B_t,t,o_t).
\]

这里 E 保留可寻址的输入信息，C 是持久条件，b 是不可完全观测因素的信念，B 是剩余资源，o 绑定模型版本、owner 与已提交前缀。控制策略仅使用当时可观测信息。生成随机数状态可以保存在可恢复的执行快照中，但不因此作为免费可见的未来噪声交给控制器；若允许预览或搜索，需要把它定义为有费用、有观测时刻的动作。若公开 seed 或初始随机 latent，也必须将其纳入条件 law 和全部比较基线。

对初始时已知的输入，`E_t+C` 可以写成扩充初值 `(E,C,z_0,read_pointer,mask,clock,stop_state)` 后的状态演化：E、C 保持，pointer 与生成状态更新。因此它仍属于 encoder 到初值的架构，初态容量可以随输入长度增长。流式到达的新声音、图像或指令则是新的观测，进入过滤与状态更新。压缩到一个短向量是否保留最优决策信息，需要单独验证；现有 initial-only 的弱信号结果支持先保留可寻址记忆。该状态改写不能省略 encoder、每次 E/C 读取、递推核与 decoder 的全部参数依赖和累计反传；episode 内更新参数时还需纳入学习状态。

HCSN 状态承担时间演化、记忆和事件处理；模态 decoder 承担各自合法的读出。文字 token、图片 latent、音频块和视频帧有不同的生成操作。统一的是条件状态、价值、费用和控制接口，不要求把这些数值直接相加。

## 3. 三种 allocation 必须使用各自的动力学

| 动作语义 | 正确的随机对象 | 对最优控制的影响 |
| --- | --- | --- |
| 同时持有可加的输出增量 | `sum_m pi_m dR_m`，协方差项为 `pi^T Sigma pi` | 最接近 Merton；需要共同信息下的联合增量和明确单位 |
| 给生成器分配计算时钟 | `d tau_m = pi_m dt`，独立噪声按 `sqrt(pi_m)` 缩放，生成元为 `sum_m pi_m L_m` | Hamiltonian 可能对份额线性，最优常在边界；平均分配不是自动最优 |
| 随机选择一个离散动作 | 条件 law 是动作 law 的混合 | 方差包括动作间均值差异，不能替代成同时持有的投资组合 |

用户要求哪些输出、最终质量权重、计算份额和随机路由概率分别存储。目标若要求四种输出都达到基本质量，就将该要求写成完成/质量约束；不能让控制器只完成便宜模态后宣称任务最优完成。状态跳转应包括真实预算变化。首次穿越触发的 reset 仍使用实际边界规则，不能仅因求解方便换成泊松强度。

给定生成器参数 η、条件 law 和合法动作，推理时求 `sup_pi U_0(eta,pi | x,request)`，其中 π 对可观测信息适应，动作可以选择 cell、计算份额、候选分支、精化、停止和提交。终端 G 评价请求完成、各模态质量和跨模态一致性；运行费用和事件费用按同一计价合同扣除一次。训练再在任务分布上优化 η 与策略参数，并保留同一个偏好与预算定义。训练标签可用于测量误差，部署时尚未知的正确输出只能通过合法观测与校准后的质量预测进入条件 law，不能作为可见状态提供给策略。参数改变 law 时，需要同时处理 continuation 和概率变化的导数；硬选择和停止也不能在缺少条件时被当成可忽略分支。

停止动作还需指定停止时的读出价值、付款时刻和之后的资源释放；若允许提前停止，应把该价值作为相应的终止边界或障碍条件。第 4 节闭合的是固定终值、有限标记模型下的控制接口，提前停止与真实 first-passage 边界按各自合同接入。

## 4. 本轮数学闭合及其实现

设事件 e 的强度为 q、后继为 j、费用为 k，运行费率为 c。关键对象是净 continuation：

\[
Y_e=V_j-k_e,\quad d_e=V_j-V_i-k_e,\qquad
\Phi(Y)=EY-\beta(\sqrt{1+\operatorname{Var}Y}-1).
\]

费用与后继保持在同一个 law 里。在 Euler 行下，`Var(Y)=h sum(q*d^2)-h^2(sum(q*d))^2`，原未缩放风险的连续场为

\[
\partial_\tau V_i=\max_a\left\{
\sum_e q_{iae}[d_e-\tfrac\beta2 d_e^2]-c_{ia}
-\rho V_i-\lambda\log\cosh V_i\right\}.
\]

在 `V in [-M,0]`、非负有界费用和有限动作下，盒边界的共同条件为

\[
\rho M-\lambda\log\cosh M\ge
c+\sum_e q_e k_e+\frac\beta2\sum_e q_e k_e^2.
\]

连续比较采用 `beta*M<=1`；本实现的有限步统一充分门采用 `beta*(M+max_fee)<=1`，另检 `h*sum(q)<=1`。代码以精确 Fraction 比较更保守的 `(rho-lambda)*M` 容量，再进行 binary64 求值。完整证明、参数灵敏度和误差界见 [THEORY_ZH.md](THEORY_ZH.md)，公式到实现的对应见[实现审阅](THEORY_IMPLEMENTATION_REVIEW_ZH.md)。

反例取两种同后继事件、费用 0 和 2、各率 1/2。真实二阶费用矩为 2；把费用平均成 1 后二阶矩变成 1，可以把本来不能保持效用盒的模型错误地放行。独立复核进一步使用相同后继边际和相同费用边际、仅改变配对关系的两个 law，得到不同 NDU。因而只存预期费用不足以支持这个控制目标。

此次还修复了实现审查发现的数值问题：连续接口接受盒外状态、派生值溢出，以及零强度极大费用项先溢出再乘零。最终接口拒绝不合法状态和非有限派生值。高精度对照和闭式 ODE 案例支持有限数值实现；它们不测量自然生成收益。

## 5. 已执行的训练修正及其结论

已固定原模型、简单基线、共同评价 U 和逐模态保留阈值；以零初始化的 `E_t+C` 残差保持原函数，四臂比较 original/structured × mean/NDU。训练从完整有限 law 求 cotangent，回传至同一参数世代；每次候选通过训练逐模态门后才付费计算开发验证，全部拒绝试探和回滚均记账。test 仅在各臂更新完成后评价，不参与候选接受。

| 新运行 | 接受更新 / 候选 | 候选开发验证 | 实际 B8 前向 / backward | 已声明 dense MAC | 科学进程秒数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 保留门 v2，步长 `2^-6` 至 `2^-11` | 0 / 24 | 0 | 768 / 64 | 3,949,461,504 | 35.047920347 |
| 步长窗 v3，`2^-12` 至 `2^-20`，每臂至多两次更新 | 8 / 12 | 8，均通过 | 832 / 128 | 4,278,583,296 | 30.657512244 |

第二轮每臂第一步接受 `2^-12`，第二步先拒绝 `2^-12`，再接受 `2^-13`。开发验证拒绝分支未被这两次自然运行触发。MAC 是声明口径下的 dense forward 工作量，不是整台设备的总指令、功耗或完整训练 FLOP。

第一轮不能据此判定不存在下降方向。对 β=0、两模态分离参数块、每组正尺度归一化方向，可以证明每个非零梯度模态都有足够小的训练下降步长；该证明不给开发验证或 β>0 的无条件保证。该推导决定了第二轮新的预先冻结步长窗，具体见[局部下降分析](../baseline_preserving_training_20270101/LOCAL_DESCENT_ANALYSIS_ZH.md)。未更改效用、保留门、Armijo 门、质量门或资源上限。

第二轮 structured-NDU 的共同 U 相对初态提高：validation `2.3868362760914863e-5`，test `3.9252430705793984e-5`。但 NDU−mean 的差仍为负：original 的 validation/test 约 `-4.4565e-8 / -7.1148e-9`，structured 约 `-4.6985e-8 / -7.7839e-9`。这是单个冻结配置上的点值，不是统计显著性判断。structured-NDU 的语音 MSE 为 validation `0.00036376735695376557`、test `0.00022169526869134302`，均高于静音基线的 `0.00030650454992974256 / 0.0001626565077991375`。故最终质量门仍为 false，未授权生产采用。

逐模态保留门阻止了图像改善掩盖语音退化。初态误差上限增加可行域约束，以 current 为参考还增加随当前参数变化的更新接受规则，不能把整个门看作一个完全固定的可行集。它与原无约束目标分别报告；保留原 checkpoint 不等于达到简单基线。已访问的 validation/test 继续称开发留出，validation 参与候选选择，最终确认还需要新的同语义配对数据。此次解除的是保持原函数和逐模态门下的零接受更新问题，尚未解除优于全部参考基线的质量问题。

现有单层 `H^{-1}(F_beta)` 中 H 严格递增，因此最优点与 F 相同；当前更新用 `D*grad(U)=grad(F)`，更不能把 rho/lambda 称为独立产生了新的优化方向。真正的动态 NDU 增量要在多时段条件信息、实际资源/失败风险、内容后继和停时控制中验证，而不是只给最终损失加一个单调变换。

[训练目标分析](TRAINING_OBJECTIVE_ANALYSIS_ZH.md)给出这项等价性、含概率变化的完整 cotangent，以及原结果的独立全方差重算：当前最终点的约 70.77%—77.62% 方差来自两任务的均值差；它不能直接当作同一条件信息下未来输出的联合风险。该文也核对了并发 `6680ca5` 新增的 D5/Gaussian 条件模型映射，保留实际动作前 forecast、完整成本和 owner 采用的剩余门。

下一项核心接线是把内容价值接回实际 owner：相同请求、预算和可见信息下，比较多时段条件 NDU、均值目标、固定份额和强模态基线，检验内容变化是否真的改变下一动作。HCSN 的多个计算步、参数训练的多次更新，都不自动构成多时段 NDU 递归。

## 6. HIA 接入顺序与计算资源

先把有界控制和执行契约迁入 HIA：joint event 表、合法动作、预算扣减、停止/继续、数值域检查、状态版本、提交与回滚。之后再迁移经过数值对照的递归备份和完整图。固定宽度实现还要检查有理准入的乘积位数和精度；Python 大整数不能替它证明机器溢出安全。encoder/decoder 张量和 GPU/NPU 路径按实际后端能力推进。

本轮通过 HeptaRuntime 实际查询了 Colab/Kaggle，六个候选均未就绪；[资源与 HIA 审计](RUNTIME_HIA_AUDIT_ZH.md)保存原因和观测时间。有限模型数值验证在本地 CPU 完成；两轮自然输入训练转至 ROG 的已有可用 PyTorch 环境，以 1 CPU / 2 GiB 的原限定实际完成。两轮源文件和输入在执行前后保持同一身份，所有任务均已结束。没有设置定时续研任务。

## 7. 可复现入口与剩余门

从仓库根运行：

```bash
python -m unittest experiments.multimodal_output_portfolio.marked_event_ndu_20270101.model_tests -v
python experiments/multimodal_output_portfolio/marked_event_ndu_20270101/review/independent_review.py --output /tmp/marked_event_review.json
```

源码只依赖 Python 标准库。根目录规则要求的 `just fmt` 已尝试，但当前执行环境没有 `just`，返回 127；本增量没有修改 Rust 文件。`git diff --check` 对新增实现通过。

| 剩余工作 | 可检验的完成条件 |
| --- | --- |
| 学到的联合条件 law | 同一可观测信息下的实际后继、事件费用和质量预测校准；不把 latent 真相给控制器 |
| 物理时钟与生成时钟 | 同一 wall time/step/event 合同贯穿训练、价值和执行；零 elapsed 不应虚构物理进展 |
| 新训练方法质量 | 保持初始函数、逐模态门和候选费用已实际运行；仍需胜过简单基线、同结构 mean，并在新的确认数据上成立 |
| 内容 NDU 到实际 owner | 真实内容变化影响下一动作；恢复后不重放已提交输出，费用不退款 |
| 同语义全模态模型 | 配对输入与输出、跨模态一致性、缺失模态处理及新确认数据 |
| 全 HIA 交付 | 当前精确算法的完整调用图、数值与执行一致性、实际设备测量 |

本轮有限事件费用接口闭合不等于这些项目已经完成。当前没有全模态基础模型胜出、全参数全局最优或全部 blocker 关闭的结论。

## 参考来源

- Merton (1971), [Optimum consumption and portfolio rules in a continuous-time model](https://www.sciencedirect.com/science/article/abs/pii/002205317190038X), Journal of Economic Theory.
- Duffie and Epstein (1992), [Stochastic Differential Utility](https://people.bu.edu/lepstein/files-research/SDU1992.pdf), Econometrica：连续递归效用及对应动态规划的经典基础。仓库 moment-NDU 是明确指定的另一个算子族，不能仅凭命名继承所有结论。
- [Transfusion, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html) 与 [Show-o, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/45f0d179ef7e10eb7366550cd4e574ae-Abstract-Conference.html)：统一条件架构可以保留不同的离散/连续生成机制；这些工作不验证 Hepta 的 NDU 控制收益。
