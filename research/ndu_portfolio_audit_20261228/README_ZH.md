# Hepta：NDU 多模态输出组合审计与实施

日期：2026-12-28（America/New_York）。审计起点：dcf21de7635ae7f295f87748bee040bc49f62bd5。

## 结论

“encoder 给出 forward output process 的初值，再由全局 NDU 控制多模态输出组合”具有可实施的研究路径。
适合将其定义为带计算预算、输出义务和跨模态一致性的受控联合生成系统。
现有仓库已经有共享 encoder 接口、递归效用、联合 Bellman、MP1 预算 owner 与 HCSN 解析更新；
本轮增加它们之间的 typed 研究接口、完整有限联合 law 的同时置信方法，以及可训练初值和动作 law 的梯度连接。
进一步实现一般标量 NDU 敏感度参考，以及四个 HCSN 输出过程的同时服务分配。
自然四模态生成、端到端训练收益和全局最优可计算性仍需各自的证据。

## 训练与推理的具体对象

输入由 encoder 形成条件 c=E(x)，再形成联合初态 S0=I(c,随机性,预算,输出义务,任务目标)。
条件可以持续进入各个 cell；联合状态保存各模态 latent、已交付片段、记忆、完成进度和剩余资源。
数学上可以令增广状态为 `(S_t,c_t)`，取 `c_0=E(x), d c_t=0`：条件从初值进入，随后作为不变状态坐标保留。
在固定一轮生成模型时，反馈策略根据当前状态选择 refinement、生成顺序、合法 STOP 或预算份额，优化初始递归效用 U0。
训练则沿初态、neuron/cell 动力学、decoder 和动作概率 law 优化参数；模型更新后重新确认相应条件 kernel 和评价数据。

Merton 的贡献是动态控制与跨期资源配置的组织方式。计算份额、随机选一个动作、同时混合兼容状态具有不同的动力学和风险项，需按真实执行语义建模。
四模态输出义务、预算和合法动作是可行性约束；reward 与 successor 以联合 law 保留，最终任务效用包括交付质量及跨模态一致性。
离散采样控制原型使用固定正 eta 的 entropic profile；一般 NDU 的偏好状态、driver、噪声/跳跃表示和最优性条件按 [METHOD_ZH.md](METHOD_ZH.md) 单独建立。
本轮还完成一般光滑标量 BSDE 的固定反馈参数敏感度、随机伴随和原始输入聚合推导，
并以显式依赖 Z 的七参数仿射模型核验；该结论与 entropic 指数矩训练公式分别适用。

当前 E2 训练初值 adapter、HCSN 的状态相关 rates、特征 readout 和 actor，枚举最多两次 refinement 的 21 条停止路径，保留路径导数与动作 law 梯度。
本轮后续 R3 已把它扩展为实际路径采样：统计层区分归一化 root 梯度的有限批次偏差与无偏指数矩梯度；
HCSN 接线实际通过 H=2、4、32 的计算图/因果资格，避免枚举全部长路径。
新的 joint-clock 原型允许任意非空观测模态子集，五维控制器同时分配四模态和 idle 份额；
四个过程从共同前态计算 rates，再一同形成联合后态。固定有限输入的联合目标保留全部初值、时钟、预算和 readout 梯度。
服务份额改变实际过程，不能解释成 categorical 概率。每步仍计算四个 rates head，逻辑服务与真实计算成本分别记账。
推理闭环的下一项接入是：controller 选择真实动作，decoder 执行并提交实际 successor、成本与独立 ack，再由更新状态继续控制。
HIA 可承接有测量依据的预算/掩码检查、状态搬运和数值控制内核；完整 tensor、device、autodiff 与调度后端仍需逐项实现和测试。

下图表示目标闭环。当前 typed controller 与特征域计算图已有各自验证；自然 decoder 与生产采用仍按独立出口验收。

```mermaid
flowchart TD
    I["观测输入与模态 mask"] --> E["Encoder 与联合初态"]
    E --> S["联合生成状态"]
    S --> C["NDU continuation 与反馈控制"]
    C --> O["Owner：合法动作与预算预留"]
    O --> H["HCSN neuron / cell 更新"]
    H --> D["模态 decoder 与交付"]
    D --> A["实际后继、成本与独立 ack"]
    A --> S
    D --> J["固定任务评价与跨模态一致性"]
    J --> T["完整路径与 law 梯度"]
    T --> V["新模型版本及重新准入"]
    V --> E
```

## 审计范围与重要事实

基线完整 Git tree 有 22,619 个叶文件，codex-rs 10,424、research 9,019、tools 1,409。
本轮完成全路径清单和目标相关模块的语义审计；该范围不等于逐行读完所有文件或所有历史分支。
具体依据见 [ARCHITECTURE_AUDIT_ZH.md](ARCHITECTURE_AUDIT_ZH.md)。

- 当前语义角色枚举有 11 类；HCSN 七个家族/head 是另一层分组。两者的映射需要显式保留。
- 原 NDU 偏好状态、一般 FBSDE driver 与固定 eta 的 entropic profile 分别处理。
- MP1 能管理候选选择、预算预留和执行确认；生成器的真正后继仍由执行后端提供。
- HCSN 有可微解析状态更新与语言 wrapper；参数规模和 wrapper 存在不能代替已训练的全模态能力。
- 历史 E64 的自然 encoder 证据不包含端到端 encoder 梯度图；本轮没有找回原始 bank。

## 已实际完成的实现与数值工作

C1a 已复用现有 MP1 owner，接入联合 Bellman 整表估值、状态/目标/模型/单位绑定、一次成本计账与独立实际 ack。
Rust scoped full run 中 550 项通过、3 项因缺少实际 codex executable 失败；补建该前置 executable 后，三个对应集成 target 全部通过。
因此 553 个不同的非跳过测试均已有通过结果，另有 6 项 skipped。随后 scoped fix 与 fmt 均 exit 0，构建/lint 日志仍有 warning。
fix/fmt 后没有再运行测试；最终九文件差异已独立审阅。该结果对应显式研究接口，真实自然 decoder 的后继回填仍是 C1b 的接入任务。
执行依据为 [C1_GATE_RECEIPT.json](C1_GATE_RECEIPT.json)。

HeptaRuntime Colab CPU 第一组已运行并收回 C2、C2b、E2 三组公开合成资格实验，产物逐项核验 hash。
科学执行 9.5164 秒；plan/execute/collect 的 CLI 总耗时约 123.70 秒。
第二组 Colab 作业完成 E2 数据入口、划分与一 epoch 四臂执行资格，protocol 内部执行 10.9916 秒。
C2c 的第三个独立 Colab CPU 作业也已运行、回收并释放，8 项测试和 36 个实验条件全部执行成功；
科学资格执行 15.8456 秒，plan/execute/collect 的 CLI 总耗时约 111.34 秒。
四份科学源与冻结本地版本逐字节一致，覆盖失败及保守机会成本均保留。
第四个成功 Colab CPU 作业共同运行 R3 v2 与 HCSN sampling，两个 child 均 exit 0；
回读核验源码身份与产物完整性，runtime 已释放。R3 本地与 Colab 的训练轨迹存在实测差异，分别保留。
R3 测试与全部实验资格内部执行 10.9726 秒；HCSN sampling 内部 7.8382 秒。
组合包执行 24.4477 秒，plan/execute/collect CLI 合计 205.4395 秒，分别保留计量范围。
第五个成功 Colab CPU 作业完成一般 NDU 仿射参考的 54 配置、108 输入/配置组合、756 参数坐标核验；
资格内部耗时 1.05416 秒，CLI 三阶段合计 98.64330 秒，收集产物后释放资源。
其 Gaussian/time quadrature 使用已知解析 U/Z，检验完整敏感度，尚不是未知 BSDE 的学习求解器。
第六个成功 Colab 作业执行 joint-clock 的同时四过程、15种输入mask、预算/梯度资格和两种子完整训练诊断。
程序内部14.75908秒、进程外部19.32202秒、CLI三阶段114.40596秒，runtime已释放。

| 核验 | 实际结果 |
|---|---|
| HCSN 解析流 vs 独立矩阵指数，80 组 | 最大绝对误差 2.22e-16 |
| 21 条停止路径的概率质量 | 最大误差 1.11e-16 |
| 实际路径 vs 枚举叶节点 | 最大误差 2.22e-16 |
| 256 条 sampled causal 轨迹 | 叶节点一致、隐藏目标不影响动作/输出 |
| 初值、encoder adapter、rates、readout、actor 五类梯度 | 最大有限差分误差 2.3951e-11 |
| 一般有限支持 TV 原语 | 5 项测试；独立 LP 比较；256×2048 自适应访问诊断未观察到覆盖失败 |
| 二原子 mixture 原语 | 4 项测试；独立根求解；256×4096 诊断有 1 条覆盖失败，原样保留 |
| 完整有限联合支持 Dirichlet mixture（C2c，本地与 Colab） | 两端 8 项测试通过；独立审阅 32 个 oracle 实例的最佳可行值最大差 2.8345e-9；256×4096 诊断有 3 条覆盖失败 |
| E2 数据与训练协议（第二个 Colab 作业） | 合并 F32LE 入口、显式模态映射、fit-only normalization、跨 split 重复拒绝、一 epoch 四臂执行通过 |
| R3 通用采样梯度（第四个 Colab 作业） | 最终 8 项测试通过；15 个批量条件、3 个随机 reciprocal 条件、8 个完整 toy 优化运行；小批量偏差、方差及上升步均保留 |
| HCSN 实际 sampling（同一第四个作业） | 四输入 × 21 路径预测/log law/cost 误差 0；四组完整参数梯度最大误差 2.91434e-16；H32因果/law资格通过；H4一次实际更新接通29/29张量 |
| 一般 NDU 仿射参考（第五个作业） | 756 坐标核验；最大伴随误差 6.66e-16、五点有限差分误差 1.30418e-12；删除随机 f_Z 伴随项的错误消融误差 0.4131125181 |
| 同时四过程 joint-clock（第六个作业） | H1/5/64 × 15种mask；矩阵指数最大差3.44e-15；三种eta、每个29张量一个方向的87项差分核验最大误差1.97e-11；两固定种子各25次SGD完整保留 |

结果出处：[E2 QUALIFICATION.json](../../experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/QUALIFICATION.json)、
[C2 results_colab.json](../../experiments/multimodal_output_portfolio/robust_joint_20261228/results_colab.json)、
[C2b mixture_results_colab.json](../../experiments/multimodal_output_portfolio/robust_joint_20261228/mixture_results_colab.json)、
[C2c results_local.json](../../experiments/multimodal_output_portfolio/dirichlet_joint_20261228/results_local.json)、
[C2c 独立审阅](C2C_INDEPENDENT_REVIEW_ZH.md)、[C2c 云端回执](C2C_PUBLIC_EXECUTION_RECEIPT.json)、
[E2 协议云端回执](E2_PROTOCOL_PUBLIC_EXECUTION_RECEIPT.json)、
[R3 与 sampling 云端回执](R3_HCSN_PUBLIC_EXECUTION_RECEIPT.json)、
[HCSN sampling 原始资格](../../experiments/multimodal_output_portfolio/initial_state_hcsn_sampling_20261228/QUALIFICATION.json)、
[一般 NDU 云端资格](../../experiments/multimodal_output_portfolio/general_ndu_sensitivity_20261228/qualification_colab.json)、
[同时服务分配云端资格](../../experiments/multimodal_output_portfolio/joint_clock_hcsn_20261228/QUALIFICATION.json)。

C2c 的 Dirichlet prior 与完整支持均在观察前固定，零计数原子保留在置信集合中。真实条件 kernel 变化后需要新的覆盖依据。
它给出实数优化推导和 F64 研究实现；机器结果尚无有向舍入误差保证。覆盖诊断保留实际失败，训练计数均由合成充分统计量产生。

R3 的 H=64 合成例子给出真 root 梯度 .0434465，但未加 baseline 的 n=1 比值估计精确期望为 −.0274967，
遗漏 score 的总体方向为 −.0305830。错误可以反转更新方向。
四种子、每次 60 个更新的完整 score/pathwise 试验从 root 风险成本 .497870 起步，
本地最终为 .08764–.09911，Colab 重跑为 .08764–.09012；两端均保留 2、0、1、4 次单步上升。
遗漏 score 的四组最终均约 .51481。两端结果并非逐位相同，全部差异见
[cloud_comparison.json](../../experiments/multimodal_output_portfolio/sampled_root_training_20261228/cloud_comparison.json)。
这是二项充分统计量资格模型，H 不代表实际执行了 H 次 decoder；HCSN 真实采样图由另一个 child 单独核验。
后者只验证一次参数更新，不能当成自然任务学习改善。

方法部分进一步明确三项条件性结果：随机 categorical 混合不产生严格分散增益；
合法 sample-and-hold HCSN 更新保持局部状态盒；统一局部数值误差可推出有限时域反馈 CE 损失界。
连续 diffusion 下的 HJB 二次项还包含值函数 Hessian；共享计算时钟与同时线性组合有不同的控制曲率。
完整推导与适用条件见 [METHOD_ZH.md](METHOD_ZH.md)。

一般 NDU 的补充定理在固定参考概率空间、光滑闭环反馈、三角 FBSDE 和明确矩条件下，
证明参数到四阶解空间的 C1 映射，并用随机伴随表示完整梯度。
外层原始输入 law 固定，pre-input 聚合器另行声明；效用参数的数学敏感度不授予更改任务目标或评分尺度的权限。
独立审阅还将逐输入表述精确为 L4(mu) 导数代表，逐固定输入结果须满足其条件版本。
见 [GENERAL_NDU_SENSITIVITY_ZH.md](GENERAL_NDU_SENSITIVITY_ZH.md) 与 [GENERAL_NDU_PROOF_REVIEW_ZH.md](GENERAL_NDU_PROOF_REVIEW_ZH.md)。

同时服务分配的 [THEORY_ZH.md](../../experiments/multimodal_output_portfolio/joint_clock_hcsn_20261228/THEORY_ZH.md)
给出共享预算与状态盒不变量，并使用真实 pinned channels 构造四目标终态校准。
单步均分达到联合目标，任一 one-hot 和随机 one-hot 的误差均为0.002047915005；
全正有限 softmax 份额(.2475×4,.01)的误差为7.90517e-8，适当正服务价格进一步产生五坐标内点闭式解。
这限定于声明的逻辑服务与时域；更长常系数时域的轮流 one-hot 可累积相同局部时钟。
15个合成训练输入上，两固定种子各25步完整更新的root成本分别从.801154下降至.656124、.729009下降至.646535，均无单步上升。
所有29张量逐步有梯度，但初始化器和readout也共同训练，不能单独把下降归因于分配策略，亦未据此宣称自然质量或物理效率优势。

自然学习的下一项数据出口是原 E64 私有 bank 及来源绑定。按原 8 train/8 eval 恢复后，从原 train 固定划出 6 fit/2 validation，
运行预定三种子四臂、默认 120 epochs/width 12，并分别评价训练的随机动作 law 和部署的 greedy law。
当前 bank 未定位，尚无该自然训练的结果；E2 当前输出处于 encoder 特征空间，自然媒体质量需要 decoder 交付与独立评测。

## 研究说明与复现入口

本轮研究实现与证据已分组推送到 GitHub，固定提交清单见 [STATUS_ZH.md](STATUS_ZH.md)。
C1 的九文件接口和 C2c 源码/证据均已按白名单普通推送，并核验源文件、暂存区 blob 与远端 main。
发布依据为 [C1_PUBLICATION_RECEIPT.json](C1_PUBLICATION_RECEIPT.json) 与
[C2C_PUBLICATION_RECEIPT.json](C2C_PUBLICATION_RECEIPT.json)。
HCSN sampling 与 R3 的源码、独立审阅、云端证据也已发布，见
[HCSN_SAMPLING_PUBLICATION_RECEIPT.json](HCSN_SAMPLING_PUBLICATION_RECEIPT.json)
与 [R3_PUBLICATION_RECEIPT.json](R3_PUBLICATION_RECEIPT.json)。
一般标量 NDU 的源码、完整证明及第五个 Colab 证据已按三组推送，见
[GENERAL_NDU_PUBLICATION_RECEIPT.json](GENERAL_NDU_PUBLICATION_RECEIPT.json)。
同时四过程的源码、资格、理论/解析图和真实Colab结果已分四组推送，见
[JOINT_CLOCK_PUBLICATION_RECEIPT.json](JOINT_CLOCK_PUBLICATION_RECEIPT.json)。
发布保留了并发新增的四个HCSN二阶扫描文件；它们的依赖条件、实际接线和证据范围见
[CONCURRENT_HCSN_DELTA_ZH.md](CONCURRENT_HCSN_DELTA_ZH.md)。
六个既有实验目录的143项列明文件身份断言核对通过，另有joint-clock云档与GitHub独立回读；
各自范围见 [CANONICAL_MANIFEST_VERIFICATION.json](CANONICAL_MANIFEST_VERIFICATION.json) 与相应执行/回读记录。

- [METHOD_ZH.md](METHOD_ZH.md)：数学定义、训练总梯度、cell 控制层与 HIA 实施次序。
- [GENERAL_NDU_SENSITIVITY_ZH.md](GENERAL_NDU_SENSITIVITY_ZH.md)：一般连续标量 NDU 的线性化、随机伴随与预输入聚合。
- [一般 NDU 仿射参考与 Colab 资格](../../experiments/multimodal_output_portfolio/general_ndu_sensitivity_20261228/README_ZH.md)。
- [有限联合 law 与 rare-event 控制](../../experiments/multimodal_output_portfolio/robust_joint_20261228/README_ZH.md)。
- [完整有限联合支持的 Dirichlet 扩展](../../experiments/multimodal_output_portfolio/dirichlet_joint_20261228/README_ZH.md)。
- [可训练初值与 HCSN 实现](../../experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/README_ZH.md)。
- [R3 采样梯度与偏差/方差实验](../../experiments/multimodal_output_portfolio/sampled_root_training_20261228/README_ZH.md)。
- [HCSN 实际采样图与全参数训练接线](../../experiments/multimodal_output_portfolio/initial_state_hcsn_sampling_20261228/README_ZH.md)。
- [HCSN 同时多输出服务分配](../../experiments/multimodal_output_portfolio/joint_clock_hcsn_20261228/README_ZH.md)。
- [本轮验证与剩余事项](STATUS_ZH.md)。

![合成稀有事件条件下的 root CE](../../experiments/multimodal_output_portfolio/robust_joint_20261228/rare_event_root_ce.png)

图中三个场景分别显示经验 law 的风险、通用 TV 界的保守代价，以及二原子 mixture 的改善范围。
每点 512 次训练计数重复；计数通过 binomial 充分统计量直接抽样，未执行百万次自然生成。
