# QVI 前后向配对与 HCSN 设计目标：初始只读审计

日期：2027-01-02，America/New_York。状态：保存既有只读结论；原费用溯源与同源 backward 的后续推导另列。

固定仓库 TrillionniumFoundation/hepta-private-ci@33b3d2757b91f142b76acc3d07b2e3d780238778；codex-rs tree=db285f776cf6fb9f707f1f4c8fc25444c2b9d6d5。

四个指定文件已全文阅读。来源清单共 37 文件，29 全文、8 选段或结构字段；合计源字节 804685，不等于所有字节逐式重证。必要测试、Pen Agentd 消费路径、foundation 实际实现及当前审计按 SOURCE_MANIFEST.json 的阅读层级列明。不声称全仓/全分支证明已审完。

科学执行 0、测试 0、远端新任务 0、生产源码修改 0、owner 写入 0。R2 count/probability 保持准备完成、0 测试，未恢复执行。本报告和清单是获准保存的静态产物。

## 1. 结论与关键限定

证据支持发展明确适用域的 FBSDE 控制/编辑模块，不支持整体替换 HCSN 并继承所有旧资格。新增可具体化的 B2 子门是：QVI 解析 Risk 特征与 FIFO/B3/Euler 前向之间的反向价值配对，以及 escape 后未来读出的误差预算。它们不另造父级 blocker。

原费用尚待核实：本次 age[0] 反例以年龄段无运行/释放支付、仅折现为前提；尚未读到原 Risk 完整费用定义。因此它不是原风险目标的无条件反例。源名称是 phase_observations；作为分类特征不必自动满足 Bellman。后续必须先核等待占用费用，不能把条件反例升级为原实现错误。

## 2. 实际模型与已有资格

### 2.1 HCSNQ001

research-only CPU f64 推理，8 cell、166 参数；每 cell 的概率状态为 40 active + 8 age + escape 共49维，boundary 是额外坐标。输入是外部归一化的5特征，源码不做输入变换。每次 forward 按学习初始 boundary 做 B3 deposit；同层所有 cell 看旧 boundary，跨层只传 boundary，Call/Risk 留在本 cell。最终上层4个 boundary 的均值/末值共8特征，接10类 logits。

给定速度 v，law_step 对相对漂移 MU-v 做显式 Euler；下出口进8格 FIFO，上出口只增 escape；到期质量用新 boundary 的 B3 deposit 释放。RUNTIME_PROFILE 明示 euler-fifo，不是每步求一般连续 QVI/FBSDE。

golden 测试对7组冻结 NumPy完整状态，门为2e-11；trained_predictions 对两个固定训练checkpoint各1495开发输入的 Torch FP32 logits，输入8点各重复10次、共80tick，保留正确数1135/1495和1357/1495。不是新训练/官方测试集，也不是连续物理精度证明。MAX_SEQUENCE_STEPS=16384是执行上限；测试超限拒绝不等于该时域已验收。

来源：[codex-rs/hepta-neuron/src/hcsn_qvi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/src/hcsn_qvi.rs)、[codex-rs/hepta-neuron/tests/hcsn_qvi_golden.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/tests/hcsn_qvi_golden.rs)、[codex-rs/hepta-neuron/tests/hcsn_qvi_trained_predictions.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/tests/hcsn_qvi_trained_predictions.rs)、[codex-rs/hepta-neuron/fixtures/hcsn_qvi/README.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/fixtures/hcsn_qvi/README.md)。

### 2.2 HCSNPD01 Pen

24 cell，8个二维原始坐标，F32双表通道和10分类。每次预测 voltage/filtered/sum 从零开始。点内固定drive时解析推进 dv/dt=drive-v，解析求0.5阈值击中，再从reset推进余时；drive上界保证一步最多一次击中。这里已经有局部解析解，新增FBSDE名称不消除已有数值ODE迭代。

fixture保存原GPU权重及标量回放身份，Rust嵌入仅8原始行；原完整标量对CPU Torch在row1313有class tie差，完整最大logit差0.009765625。当前8行要求spike count精确，logit绝对差≤0.003，reference精确平局允许对应并列类。不能记作3498行新Rust或设备任务资格。

真实调用链为 PredictPenPhase request → terminal actor → shared_terminal_pen_runtime → AgentdSharedReplayHostV1::predict_pen_phase → HcsnPenPhaseV1::predict。重验Replay source、artifact owner、profile、normalization、当前registry；错误销毁驻留handle，返回authority=DENY_ALL。artifact跨owner重开不等于数值状态续接，Pen仍每次归零。

来源：[codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.md)、[codex-rs/hepta-neuron/src/hcsn_pen_phase.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)、[codex-rs/hepta-neuron/tests/hcsn_pen_phase.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/tests/hcsn_pen_phase.rs)、[codex-rs/hepta-agentd/src/hcsn_pen_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-agentd/src/hcsn_pen_model.rs)、[codex-rs/hepta-agentd/src/shared_terminal_pen_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-agentd/src/shared_terminal_pen_runtime.rs)。

### 2.3 三状态 MovingImplicit

x/v/b核是解析目标控制和HIA数值组件。原方程为 b'=q*b+(1-q)*target；x'=x+h*(u-kappa*x'-A*c(x';b')-B*P(x';b')-v')；v'=(v+h*epsilon*x')/(1+h*epsilon*gamma)。reset和不应期进入Risk场，phase状态没有硬reset。

hcsn_adapter正向使用endpoint implicit Euler，批量实际64次二分并查残差。analytic_control对已给定且可达的下一x/b反解drive/logit；v'由动力决定，不能独立任意设定。它不是由prompt/答案辨识整个历史网络，适配器自身无权重训练/求导。

来源：[research/hcsn_foundation_20261227/HCSN_PFT_AUDIT.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/research/hcsn_foundation_20261227/HCSN_PFT_AUDIT.md)、[tools/hcsn/foundation_20261227/hcsn_adapter.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/tools/hcsn/foundation_20261227/hcsn_adapter.py)。

### 2.4 两状态输入条件化 HCSNStem

foundation主候选保留 b/ready、[batch,time,32]输入、七个四维数值头。冻结输入速率下 da/dt=0.5-(0.5+Hit)*a；db/dt=0.75*((3Call+9Put+4aHit)/16-b)，更新为 b+=db*b+g*a+rb，a+=da*a+ra。

源码明确去掉同层旧boundary对rate的反馈才有仿射映射与关联scan。每层仍有drive/time/gate/out四个稠密矩阵。重构加入同层状态/价值反馈后须重证scan、状态界、性能和恢复，不能继承原资格。

三档实参数100824092/503687196/996692508，完整矩阵前向读取；赋值来自紧凑DCT/排列/缩放及数值探针，不是独立语义知识数。模型时间不是外部物理秒。角色名不等于语义能力。三状态原生phase与该稠密两状态骨干不是同模型。

来源：[research/hcsn_foundation_20261227/ARCHITECTURE.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/research/hcsn_foundation_20261227/ARCHITECTURE.md)、[research/hcsn_foundation_20261227/direct_stem/DESIGN_AND_PROVENANCE.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/research/hcsn_foundation_20261227/direct_stem/DESIGN_AND_PROVENANCE.md)、[tools/hcsn/direct_stem_20261227/upstream/model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/tools/hcsn/direct_stem_20261227/upstream/model.py)。

## 3. B2子门A：年龄释放的有条件反例

以下是静态实数推论，0执行，不报告binary64测量。仅检验年龄段无运行/释放支付、仅折现这一额外解释；原Risk费用定义尚未核实。

记rho=R=0.5，Delta=DT=1/80，a=RESET=0.2，kappa=4sqrt(5)-8<1，psi(y)=exp(-kappa*y)*(2-exp(-kappa*y))，A_b=(1-exp(-rho*tau))/(1-exp(-rho*tau)*psi(a-b))。

固定b，合法状态age[0]=1，其他质量零，v=0。当前Risk为 A_b*exp(-rho*Delta/2)*psi(a-b)。law_step下一步把全部质量以B3释放，events=0。零年龄费用的折现tower右侧应为 exp(-rho*Delta)*A_b*sum_j w_j psi(y_j)。

取b=-1/4，a-b=9/20，B3支持为(3/8,17/40,19/40,21/40)，权重(1,23,23,1)/48。最大支持21/40<2/3<log2且kappa<1，所以psi在支持区间严格凹。B3保重心，因此sum w psi(y)<psi(9/20)，折现tower右侧严格小于当前Risk。

这不证明原目标或分类器错误；原目标可能含等待占用支付。它说明不能省略真实费用和离散释放约定，把字段名字直接当成精确backward value。源位置为PhaseFields::new、phase_observations_with_fields、law_step。

## 4. B2子门B：escape质量门与未来读出

State::mass=active总和+age总和+escape；Call/Risk/events不消费escape，escape不回注。escape=1且active/age=0是合法状态，质量误差0而这些读出及以后事件为0。

最后活动格质量1、v=0的合法状态，名义实数下单步 Delta*(2D/h^2)=5/16进入escape，总质量仍守恒。不是trained checkpoint已经出现该幅度退化的观测，也不是binary64位级结果。

黄金测试只证明质量、非负性和同一有限网格oracle一致，未为该40-bin Euler profile给出escape后Call/Risk、事件、logits、控制梯度误差预算。若escape是物理吸收态应声明支付；若为数值截断应控制舍弃的未来读出。

旧R2对不同Gaussian转移41/77状态近似给过尾部未来累计事件值界，明确尾项不是逃逸概率。可复用方法，不能直接转授本QVI。来源：[research/hcsn_free_boundary_audit_20261230/R2_RESEARCH_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/research/hcsn_free_boundary_audit_20261230/R2_RESEARCH_ZH.md)，106-127行。

退出条件：先固定有限离散模型或连续物理目标；建立同law_step的backward，含age[0]、reset deposition、escape、moving boundary。若改连续解析传播，应分别验网格/时钟/释放/尾部读出误差并重验原任务保持。部署时域、数值parity、物理精度、任务保持分开。

固定b/v的49状态Markov对偶与真正依赖完整概率law的网络反馈Bellman必须分开；沿单一路径冻结所得矩阵链不覆盖其他feedback状态。这一细化由源码支持，尚无新科学资格。

本次对照canonical/current/consumer/foundation及相关旧误差文档未见同一QVI源的上述精确配对资格；不声称所有历史分支没有相关结论。并入B2，不重复造父级blocker。

## 5. FBSDE能改变的层次

| 目标 | 可承担工作 | 不能据此宣称 |
|---|---|---|
| 已知动力控制 | 同目标价值/风险/动作配对及求值/近似成本改进 | 等价改写提高已精确达到的同一最优值 |
| 直接赋权/编辑 | 可达保护空间中局部线性/二次构造 | 唯一恢复未知语义权重或自动补知识 |
| 三状态隐式核 | 同问题可解结构下比较真实误差和成本 | 解析形式带来所有任务提升 |
| 两状态stem | 保留结构前提的外层规划/预算/编辑 | 任意耦合仍继承scan与旧数值资格 |
| 手机Agent | 已校准模型下观察/等待/动作/资源选择 | 补出UI grounding、未辨识头、硬件和回执 |
| 持续RSI | 受限更新候选及验证对象 | 外部助手写一次候选等于部署自主升级 |

共同固定状态、可见信息、动作集、原费用、终值、时钟和资源；不能删除幅度/延时/失败重试/观察与owner事务。

手机历史需准确保留：旧4092参数模型有一条普通Notes真实NPU业务成功；新316维模型Adreno属于离线重放/硬件数值资格，新手机读出只有CLICK/SET_TEXT/FINISH三行有监督，其余25行为0。旧业务不转授新模型，也不写成手机NPU从未成功。本轮只读保存报告，未重新核原分支原件或执行设备。来源：[research/hcsn/20270101_phase_type_stem/BRANCH_ARCHITECTURE_REVIEW_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/research/hcsn/20270101_phase_type_stem/BRANCH_ARCHITECTURE_REVIEW_ZH.md)。

## 6. 外部训练、解析赋权与采用

BP publication要求真实optimizer_steps、gradient覆盖、receipt和DatasetDerived；测试拒绝把NDU credit或eligibility当task gradient。FBSDE的Z不能直接冒作部署权重梯度。解析产物需走与真实来源相符的existing authored/PFT及具体消费合同。

Pen保留外部数据训练源；QVI两个checkpoint保留既有Colab/Torch训练及开发输出。当前Rust推理不重新训练。DCT直接赋权、有限锚点代数编辑、样本拟合和外部训练分开计数；CPU上拟合仍是拟合。来源：[codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs)、[codex-rs/hepta-learning-artifacts/src/hcsn_candidate_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-learning-artifacts/src/hcsn_candidate_tests.rs)、[codex-rs/hepta-neuron/fixtures/hcsn_qvi/TRAINED_EXPORT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/fixtures/hcsn_qvi/TRAINED_EXPORT.json)。

## 7. 不重复登记的既有缺口

canonical已覆盖表征不可达、真实owner、共同NDU/费用、设备任务、后继确认与RSI。本轮不把它们重复报新发现。R1/HIA193的PRED结构资格不能转给QVI/Pen/stem全网。

仍未支持：原始文本/图像/声音通用表征；七探针等于七业务能力；所有HCSN共用状态/时钟/价值；一般耦合FBSDE有低成本闭式；扩参数/换求解器修复信息与可达性；新模型继承旧分类保持；新手机模型能耗/热态/净收益及自主RSI闭合。

来源：[research/hcsn/CURRENT_AUDIT_20270102_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/research/hcsn/CURRENT_AUDIT_20270102_ZH.md)、[research/hcsn/BLOCKER_REGISTRY_20270101_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/research/hcsn/BLOCKER_REGISTRY_20270101_ZH.md)、[research/hcsn/FBSDE_RECONSTRUCTION_UPDATE_20270101_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/research/hcsn/FBSDE_RECONSTRUCTION_UPDATE_20270101_ZH.md)、[research/hcsn/audit_fbsde_20270101_ee51/consumers/CONSUMER_AUDIT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/research/hcsn/audit_fbsde_20270101_ee51/consumers/CONSUMER_AUDIT_ZH.md)。

## 8. 固定来源

逐文件blob、UTF-8字节、行数、URL、阅读范围和限制保存在SOURCE_MANIFEST.json。下面保留四个强制全文源身份：

| 路径 | Git blob |
|---|---|
| [codex-rs/hepta-neuron/src/hcsn_qvi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/src/hcsn_qvi.rs) | 2494aed61430e9b3b712dd669d8b1e8de253cc67 |
| [codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.md) | 551cd1754dcbce828b25ab9bd63034eebcd494a1 |
| [codex-rs/hepta-neuron/src/hcsn_pen_phase.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs) | 2f814d8d2831d8e2c352ece691561269e0223c36 |
| [research/hcsn_foundation_20261227/HCSN_PFT_AUDIT.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/research/hcsn_foundation_20261227/HCSN_PFT_AUDIT.md) | 67d899f899cef2cd7520e5c9e15a339f5ba88c49 |

本报告没有新科学RESULT、测试输出或生产能力证明；原费用后继核对须保留有条件反例前提，不把它悄悄升级为无条件失败。
