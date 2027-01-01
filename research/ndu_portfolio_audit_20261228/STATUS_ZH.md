# 验证状态与剩余验收项

日期：2026-12-28（America/New_York）。本表按独立验收出口记账。

| 事项 | 本轮状态 | 下一项具体出口 |
|---|---|---|
| C1a：联合 Bellman → MP1 typed 研究接口 | 已实现、复核并分两组普通推送；553 个不同非跳过测试跨 full/targeted 均有通过结果，6 skipped；fix/fmt exit 0，有 warning | 实际自然执行属于 C1b；显式研究 API 不自动升级为生产入口 |
| C1b：自然生成执行闭环 | 未闭合 | 实际 encoder/HCSN/decoder 轨迹、实测成本与实际 successor 回填 |
| C2a：完整有限联合支持上的自适应采样界 | 限定范围推导与实现完成，ROG/Colab 通过 | 自然状态与完整支持/条件稳定性的证据仍独立要求 |
| C2b：二原子 rare-event mixture | Colab 通过；256×4096 诊断保留 1 条覆盖失败 | 一般有限支持扩展已由 C2c 实现；保守代价继续随任务评测 |
| C2c：完整有限联合 law 的 Dirichlet mixture | 推导、参考实现、本地与第三个 Colab 资格完成；独立 8/8 测试通过；256×4096 诊断保留 3 条覆盖失败 | 完整支持/固定 kernel 的自然证据与 F64 有向舍入另需建立 |
| E2a：可训练初值、HCSN 与动作 law 梯度 | 四种单观测模态输入的 Colab 数值/因果资格通过 | 接入经过来源核实的自然特征；多观测输入现由 J1 单独验证 |
| E2b：数据入口和四臂训练协议 | 第二个 Colab 作业通过，含跨 split 重复拒绝 | 执行预定自然任务训练，而非继续延长合成检查 |
| E2c：自然 feature-bank 学习效果 | 未执行，原 E64 bank 未定位 | 恢复原私有 bank/来源绑定，原划分下完成预定三种子四臂 |
| R3a：固定有限 H 的抽样训练统计层 | 最终源在本地、独立审阅与第四个 Colab 作业均通过8项测试；偏差/误差、随机工作量与硬截断结论已推导并实验 | 一般大模型仍需成本/导数范围、共同支持、微分交换与方差控制 |
| R3b：实际 HCSN 路径采样与训练接线 | 第四个 Colab 作业通过四输入/全29张量图对照、H32长路径与因果检查、H4一次真实全参数更新 | 自然任务学习效果、原始 encoder/decoder 图与真实 reset 梯度仍独立验收 |
| J1：同时四过程的服务分配与多观测初值 | 第六个 Colab 完成H1/5/64、15种mask、87个张量方向、预算及因果核验；两固定种子各25次SGD；状态/服务及内点解析例子证明完成 | 自然任务、完整成本、跨时服务池与真实随机事件；合成全参数下降不能单独归因于分配 |
| G1：自然四模态 decoder | 未闭合 | 四种可交付自然输出、联合一致性和完成率 |
| M1：一般 NDU 控制与全局最优性 | 已明确候选状态、driver、STOP/跳跃约定及适定条件；一般光滑标量固定反馈的敏感度定理及非 entropic 仿射参考已完成 | 对选定真实动力学建立最优性验证条件和可行策略；给出规划/近似误差 |
| T1a：一般标量 NDU 的连续参数敏感度 | 充分条件下的 C1 解映射、线性化、随机伴随及固定原始输入聚合完成独立复核；第五个 Colab 的 756 个坐标核验通过 | 学习或离散求解未知 U/Z 时的数值误差，以及真实事件模型另验 |
| T1b：完整 NDU 训练 | 未闭合 | 原始 driver/偏好与真实 encoder/body/decoder、law/停止/reset 总梯度 |
| T2：质量与完整成本优势 | 未建立 | 同输入、同外部目标、同完整预算与强基线比较 |
| H1：HIA 全模型后端 | 已读当前安装能力；给出条件性数值误差、排序与反馈CE损失界，尚未形成全模型训练后端 | 逐热点迁移，建立机器误差合同，核验device/autodiff/调度链及完整耗时 |
| P1：普通生产入口 | 本轮为显式研究 API | 真实 provider、角色语义、独立评价、采用及下一请求 trace |

## C1 实际门与发布对象

门限范围为 `codex-hepta-ndu`、`codex-hepta-bellman-operator`、`codex-hepta-agentd`。
第一轮编译暴露 sparse checkout 缺少同 SHA 的 `docs/modules` include，补齐后重新执行。
完整 scoped run 的记录为 553 项运行：550 passed、3 failed，另有 6 skipped；三项失败均缺少实际第一方 codex executable。
完成 `cargo build --locked -p codex-cli --bin codex` 后，三个对应集成 target 定向重跑为 3/3 passed。
所以 553 个不同的非跳过测试均已有通过结果，测试过程包含初始失败和修复后的定向复验。

随后 scoped `just fix` 与 `just fmt` 均 exit 0，构建/lint 日志仍有 warning。按照本仓执行顺序，fix/fmt 后没有再次测试。
最终九文件的格式变化已经独立审阅；两处不相关的 closure lint 改动已精确恢复到被测基线，未加入 C1 发布范围。
源码身份、全部阶段 exit code、日志 hash 和测试计数见 [C1_GATE_RECEIPT.json](C1_GATE_RECEIPT.json)。

C1a 使用真实既有 MP1 owner，但资格中的生成转移仍是明确的数值 fixture。
C1b 的验收要求实际 encoder/HCSN/decoder 运行、真实后继、完整成本和独立执行 ack，并验证后继能够驱动下一次选择。

## C2c 与 E2 的当前证据

C2c 的 fixed-prior Dirichlet mixture 覆盖完整有限联合支持，零计数原子继续保留；统计事件要求条件 kernel 和评分语义固定。
独立审阅核验核心 SHA `70ac266fab72f6dc3f9a83e88a2349f952a53649dce16f85824737e2b9a262eb`，隔离运行现有 8 项测试全部通过。
32 个 oracle 实例的最佳可行值最大差为 2.8345e-9；极小风险参数下的两个下溢问题已改为显式拒绝。
本地覆盖实验的 3/256 条失败序列为 39、106、235；每条序列的预算是全部 row、全部 4096 次访问合计 alpha=.05。
这是有限模拟结果，实数概率保证由固定 law 下的证明给出；F64 实现尚无有向舍入保证。
来源见 [独立审阅](C2C_INDEPENDENT_REVIEW_ZH.md) 与 [C2c 本地结果](../../experiments/multimodal_output_portfolio/dirichlet_joint_20261228/results_local.json)。
第三个独立 Colab CPU 作业已回收并释放，8 项测试和全部 36 个实验条件完成。
core、test、experiment 与既有 TV baseline 四份科学源逐字节匹配；科学资格执行 15.8456 秒，
plan/execute/collect CLI 总耗时约 111.34 秒。原始产物 ZIP SHA 为
975ee9c1b85bee0d76383029aa1dbefa4808fdbac99f2f5a3db63f5b35d318e6，
实际执行记录见 [C2C_PUBLIC_EXECUTION_RECEIPT.json](C2C_PUBLIC_EXECUTION_RECEIPT.json)。

E2 已通过 Colab 的解析流、21 条停止路径、五类总梯度与因果检查；第二个 Colab 作业核验数据入口、fit-only normalization、跨 split 重复拒绝和一 epoch 四臂执行。
自然三种子四臂学习尚未执行。默认协议为 120 epochs、width 12；只有确认原始 8 train/8 eval 后，才按原 train 固定 6 fit/2 validation，保留原 8 eval。
随机动作 law 与部署 greedy law 分别报告；当前训练输出为 encoder 特征，真实媒体质量另由 decoder 与独立评价验收。

## R3 与实际 HCSN 采样训练

第四个成功 Colab 作业同时执行两个独立 child；共享总回执为
[R3_HCSN_PUBLIC_EXECUTION_RECEIPT.json](R3_HCSN_PUBLIC_EXECUTION_RECEIPT.json)。
R3 v2 的8项测试、15个批量条件、3个reciprocal条件和8个toy优化运行均完成，
内部资格耗时10.9726秒，subprocess为11.0626秒；保留有限n比值偏差、巨大但有效的误差界、随机工作方差和硬截止偏差。
当前有界profile的梯度公式要求参数邻域内可交换微分；硬阈值移动边界反例仍保留。
本地Python3.12.16/NumPy2.3.5与Colab Python3.13.18/NumPy2.4.6使用相同冻结源，但训练轨迹并非逐位一致。
完整score/pathwise四种子最终root成本本地为.08764–.09911，Colab为.08764–.09012；两端所有轨迹与逐字段差异均保留。

HCSN sampling 的两份新源及 E2/affine/config 三个依赖与冻结版本逐字节一致。
四输入、每个21条强制路径的prediction/log law/cost误差均为0，概率质量误差不超过2.22045e-16。
四组梯度模式分别执行388条采样路径，完整参数向量最大差2.91434e-16，29个参数张量全部接图。
H2每context97条为固定配额的图对照，不是IID统计置信实验。
H32的32步/7步独立顺序计算及128请求隐藏标签不变性通过；log law包含正确STOP规则。
H4另按固定四context law独立有放回抽取128输入，执行一次SGD更新，29/29张量有梯度，
参数位移范数0.0005248637896。它验证实际更新，不声称自然学习改善。
其内部资格耗时7.8382秒，subprocess为13.3822秒。

两child的组合包执行24.4477秒；plan/execute/collect CLI合计205.4395秒。
state=COLLECTED，science submit=1，release=已释放且submit=1。
详细结果见 [R3](../../experiments/multimodal_output_portfolio/sampled_root_training_20261228/README_ZH.md)
与 [HCSN sampling](../../experiments/multimodal_output_portfolio/initial_state_hcsn_sampling_20261228/README_ZH.md)。
接口接受H=1..128，实际执行资格为H=2、4、32；128个请求不能写成H128执行。

## 一般标量 NDU 的连续敏感度

[GENERAL_NDU_SENSITIVITY_ZH.md](GENERAL_NDU_SENSITIVITY_ZH.md) 给出固定参考空间、固定有限时域、
三角结构及明确 C1/Lipschitz/八阶矩条件下的四阶解空间 C1 参数映射。
前向切向包含 encoder 初值和持续条件；反向切向保留 D_theta Z，再由含 f_Z 的随机伴随乘子消去。
一般 NDU 的外层原始输入聚合分别定义为固定线性平均、满足条件的可微泛函或前置揭示阶段 BSDE。
该证明不依赖把原始 NDU 改成 entropic profile，也不把固定反馈导数当成最优值或全局最优性。
完整独立数学复核见 [GENERAL_NDU_PROOF_REVIEW_ZH.md](GENERAL_NDU_PROOF_REVIEW_ZH.md)。

第五个 Colab CPU 作业对七参数仿射 driver 参考完成 54 配置 × 2 输入 × 7 坐标核验。
最大伴随积分误差 6.66134e-16，五点有限差分误差 1.30418e-12，固定输入 law 的线性聚合误差 6.66134e-16。
省略 f_Z 对应随机乘子的错误消融产生 0.4131125181 的最大误差；beta=0 特例的差异为零。
本地、独立副本和 Colab 科学源码完全一致；本地/Colab 的 25 个科学数值差异最大为 1.48e-13，逐项容差检查通过。
资格使用已知解析 U/Z 的数值积分，尚不是训练未知 BSDE solver。
程序内部耗时 1.05416 秒，进程外部 1.27440 秒，plan/execute/collect 合计 98.64330 秒；任务已收集并释放。
详细结果见 [一般 NDU 数值资格](../../experiments/multimodal_output_portfolio/general_ndu_sensitivity_20261228/README_ZH.md)
及 [GENERAL_NDU_PUBLIC_EXECUTION_RECEIPT.json](GENERAL_NDU_PUBLIC_EXECUTION_RECEIPT.json)。
第四、第五原回执的 kernel 计数取自 allocate 快照；最终 bind/release 均为 1，逐阶段说明见
[RUNTIME_COUNTERS_ADDENDUM.json](RUNTIME_COUNTERS_ADDENDUM.json)，原回执身份保持不变。

## 同时四模态过程与服务组合

`joint_clock_hcsn_20261228` 允许15种非空观测mask，按共同前态同时形成四组rates，
用四模态加idle的simplex份额缩放局部服务时钟，记录正形式remaining与独立spent。
固定有限输入law上的联合特征误差和服务价格可以完整微分。
H1/5/64三档各15种mask的独立矩阵指数最大状态差3.44169e-15，账本残差最大1.77636e-15；
隐藏值换成NaN或大值不改输出/状态/份额，隐藏输入梯度为0。
eta=0、1e-8、1三档各对29个参数张量检查一个方向，总87项五点差分最大误差1.97157e-11。
冻结实际分配的消融保持前向输出，但删除actor梯度；正确actor梯度范数0.0345427。

解析校准使用真实pinned channels，四均分的联合均值误差为0，任一one-hot及random-one-hot为0.002047915005。
正常有限softmax份额(.2475×4,.01)误差7.90517e-8，服务支出.99；
另由严格凸解析问题给出正价格下五坐标内点最优，图/CSV明确仅为B=1、H=1校准。
固定更长时域和常系数时，顺序one-hot可以累积相同终态；未推广为普遍的性能差距。

在15个合成训练输入上，固定种子281606/281607分别完成25次SGD、保留各26个迭代观测。
root成本分别.801154482→.656124146、.729008755→.646534804，两者都没有单步上升，每步29/29参数张量都有有限梯度。
初始化器、rates、readout和actor共同训练，以上下降不能归因于其中一个组件，也没有未见数据质量结论。
四个rates每步都执行，逻辑服务不代替真实MAC、内存、能耗或墙钟成本。

第六个Colab作业资格内部14.75908秒、子进程19.32202秒、CLI三阶段114.40596秒，已经COLLECTED/released。
四份科学源与原始归档一致；runtime/kernel/science/release均一次提交，kernel计数取最终phase。
原stderr的一条校准诊断scalar-conversion UserWarning保留，不是测试失败。
见 [joint-clock实现与结果](../../experiments/multimodal_output_portfolio/joint_clock_hcsn_20261228/README_ZH.md)
及 [JOINT_CLOCK_PUBLIC_EXECUTION_RECEIPT.json](JOINT_CLOCK_PUBLIC_EXECUTION_RECEIPT.json)。

## 原自然数据缺口

历史公开回执记录 E64：16 个 context、64 次 encoder forward、16×4×768 特征，原 8 train/8 eval。
历史 archive 身份为 1,747,280 bytes，SHA256 bf8aec643d9de8058c22e4c51fc26481d1ee0b33ffd6eb31c756e5aa2797b3fd。
这是恢复线索，不是已取得或重验该包的声明。

对已知本地历史目录和 ROG、desktop、pocket4、AI MAX、Mac 相关 NDU 根目录的有界检索没有找到精确 bank。
Library 中定位并读取了前次 NDU 审计报告；它只给出公开聚合记录，没有原始 bank。
检索范围不支持“全机器绝不存在”的结论。公共树的既有私有数据移除规则继续遵守。

后续需原私有包或其可信存储入口。输入格式已支持有 hash 的合并 F32LE 容器、显式模态名称和 context offset。
hash 校验绑定字节身份；原始输入来源、编码器身份与原划分仍需相应私有来源记录。
恢复后按固定三种子四臂协议训练，并保留完整结果、失败样本与同预算基线。

## 从当前原型到原目标的实施出口

1. 恢复原 E64 bank，完成预定特征域学习实验，检验初值、状态反馈和动作 law 梯度各自的贡献。
2. 将真实 decoder provider 接入 C1a，由实际执行结果驱动下一控制步，记录必需四模态交付、跨模态一致性与完整计算成本。
3. 对选定的原 NDU driver 建立适定与最优性条件，训练 encoder/body/decoder 时保留路径、law、停止与实际 reset 所需梯度，并为更新后的条件 kernel 收集相应数据。
4. 在固定输入、目标、风险参数和预算下比较直接模型、固定 schedule、均匀/随机策略与反馈策略，报告 root 效用、任务误差、坏尾部、完成率和时延。
5. 依据实际热点迁移 HIA 内核，把角色、执行、独立评价、参数采用和下一普通请求连接成可追溯的 cell 运行闭环。

## 计算与执行

优先使用 HeptaRuntime Colab；本轮六个成功 CPU 科学作业已执行、回收并释放各自 runtime。
第一组科学执行 9.5164 秒，覆盖 C2/C2b/E2；第二组 protocol 内部执行 10.9916 秒。
调度/启动/回收的端到端 CLI 时间分别另记，不用科学内核时间冒充总耗时。
Kaggle 当次 readiness 返回 HTTP_ERROR，没有记录为成功分配。
C2c 云端作业单独记账，科学资格执行 15.8456 秒；源码身份与原始结果已核验。
第四个作业的两个child、完整调度时间与释放状态见上一节，不重复当作两个独立Colab分配。
第五个作业的已知 U/Z 敏感度资格与实际耗时单独记账，未计成自然模型训练。
第六个作业的真实同时服务图与合成有限输入训练单独记账，没有把模型所声明的服务份额计作实际墙钟工作。

原 C2 v2 云端入口因额外 argv 在科学程序开始前失败，失败回执保留；后续修正封装后运行成功。
ROG Rust 使用独立工作目录和 target，保留构建/集成的失败、前置依赖修复与分阶段复验，具体计数见上文 C1 记录。

公开执行证据：[PUBLIC_EXECUTION_RECEIPT.json](PUBLIC_EXECUTION_RECEIPT.json)、
[E2_PROTOCOL_PUBLIC_EXECUTION_RECEIPT.json](E2_PROTOCOL_PUBLIC_EXECUTION_RECEIPT.json)。

HIA 当前安装能力的只读观察见 [HIA_INSTALLED_PROFILE.json](HIA_INSTALLED_PROFILE.json)；
原 E64 数据恢复的有界检索结果见 [E64_RUNTIME_RECOVERY_OBSERVATION.json](E64_RUNTIME_RECOVERY_OBSERVATION.json)。

## 已推送提交与本次集成快照

本轮已确认推送的研究实现与证据提交如下，按发布顺序列出；本主文/最终回执整合提交另由最终交付记录定位。

| 顺序 | GitHub 提交 |
|---|---|
| 1 | [cd550916](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cd550916833680829e0127467f9dc13a99974fda) |
| 2 | [f0a5b704](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f0a5b704972c76eed23f729cb69603aeee8e4b87) |
| 3 | [0c1a5c11](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0c1a5c11d94818196cf7aa8c506cbd6429f614be) |
| 4 | [1d119577](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1d119577a9d4437bc1045dd503811ac842b087a8) |
| 5 | [bc51ad0c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bc51ad0cdd100ee0864aa8b9dfbd78e092b18403) |
| 6 | [e0ff2d9d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e0ff2d9d2c6f0569d29f87dcfdc4c1da93e0f45d) |
| 7 | [c4526438](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c4526438808226c2aa8cc44764adcaa3054f4e8a) |
| 8 | [9a3a840a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9a3a840ad20dd0a01a04486b4610028d36660c72) |
| 9 | [0a8af105](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0a8af105479017d1a04a56afc265e0bec62aa5c8) |
| 10 | [6bb85878](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6bb85878eed3cacb0e1f11a18efcae0d610e734e) |
| 11 | [48a6b8a9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/48a6b8a973f320406be611dbc14c0791235738f8) |
| 12 | [d4a8fd38](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d4a8fd38bbf84a8abd4f0e4686bf6197f8f63b6d) |
| 13 | [e2803879](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e2803879c781ced257b1cb1c5fcabe0bc38e4aab) |
| 14 | [8beb3b7b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8beb3b7b6484828d9992d42f38625fe92f40b7f0) |
| 15 | [89d163d2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/89d163d27b29ea433cd22a4e784b2340d008d18f) |
| 16 | [9749e16b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9749e16bae533aed8c29a764744df797880a0297) |
| 17 | [afc601a6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/afc601a68bd82b644d2a5cdb192cb0b5c61ae24a) |
| 18 | [37419ad1](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/37419ad1ec192c5392c42098ad6df5a19fcd10bd) |
| 19 | [53fef548](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/53fef54828cbb1cb90632523e807b8a94516d3c9) |
| 20 | [af5bbba2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/af5bbba2dc2581758be31fed0d6dd8c81dfd5858) |
| 21 | [184bb8ad](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/184bb8ad506f50df7bdd4f5f27c92cc91e95dc66) |
| 22 | [b46b15eb](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b46b15eb8009597e4dda0f06fd6603537869bed5) |

C1 的九文件 gate 已完成，并在 c4526438、9a3a840a 两次提交发布；
C2c 云端 qualification、科学源 SHA、实际结果与 provider 回执已核对，在 0a8af105、6bb85878 发布。
两组均核验暂存区 Git blob、实际提交路径、普通 push 结果及远端 main；没有 force push。
见 [C1 发布回执](C1_PUBLICATION_RECEIPT.json)、[C2c 发布回执](C2C_PUBLICATION_RECEIPT.json)。

HCSN sampling两源与九项证据分组发布于48a6b8a9、d4a8fd38；R3的20文件按核心/实验推导/证据三组发布于e2803879、8beb3b7b、89d163d2。
后续普通fmt均exit0，已核验文件身份与tracked变更集合保持不变；原C1 Rust测试没有重复运行。
第一次sampling预检发现旧sparse checkout缺少既已发布的E2依赖，在fmt开始前退出；
从精确main取回并核对三个冻结依赖后恢复。
新文件在稀疏checkout外的暂存拒绝也保留；恢复只使用精确白名单的git add --sparse，公开日志精确add -f。
这些恢复没有改变Git认证、忽略规则或force push。
实际发布与格式记录见 [sampling发布](HCSN_SAMPLING_PUBLICATION_RECEIPT.json)、
[sampling格式门](SAMPLING_FMT_RECEIPT.json)、[R3发布](R3_PUBLICATION_RECEIPT.json)、[R3格式门](R3_FMT_RECEIPT.json)。
root另通过GitHub connector按固定提交回读关键源、manifest及原始结果，Git blob身份一致，
见 [SAMPLING_GITHUB_READBACK.json](SAMPLING_GITHUB_READBACK.json) 和 [R3_GITHUB_READBACK.json](R3_GITHUB_READBACK.json)。

一般 NDU 的两源、两份证明/审阅、14项证据按三组普通FF推送于9749e16b、afc601a6、37419ad1。
发布前fresh main没有额外并发变化；正常just fmt exit0、0.2797秒，27文件hash保持不变，没有重跑Rust测试。
root再次按37419ad1通过GitHub connector回读两科学源、manifest及完整证明，四项Git blob均与本地一致。
记录见 [GENERAL_NDU_PUBLICATION_RECEIPT.json](GENERAL_NDU_PUBLICATION_RECEIPT.json)、
[GENERAL_NDU_FMT_RECEIPT.json](GENERAL_NDU_FMT_RECEIPT.json) 与 [GENERAL_NDU_GITHUB_READBACK.json](GENERAL_NDU_GITHUB_READBACK.json)。

Joint-clock的16路径分四组普通FF推送于53fef548、af5bbba2、184bb8ad、b46b15eb。
发布前fresh-main门发现外部d58520d3新增四个二阶HCSN文件，先停止尚未开始的fmt/stage/commit，保留原始失败记录。
确认37419ad1为其祖先、四新增与本轮白名单无重叠，且upstream两源、E2模型及C1九源共12路径不变后，
publication checkout普通FF同步到新父提交，再按原白名单发布；没有reset被测checkout或覆盖外部代码。
just fmt exit0、0.2933秒，25项身份不变；root按b46b15eb独立回读model、qualify、manifest及原始结果，四项Git blob匹配。
见 [JOINT_CLOCK_PUBLICATION_RECEIPT.json](JOINT_CLOCK_PUBLICATION_RECEIPT.json)、
[JOINT_CLOCK_FMT_RECEIPT.json](JOINT_CLOCK_FMT_RECEIPT.json)、[JOINT_CLOCK_CONCURRENT_RECOVERY.json](JOINT_CLOCK_CONCURRENT_RECOVERY.json)
与 [JOINT_CLOCK_GITHUB_READBACK.json](JOINT_CLOCK_GITHUB_READBACK.json)。
四份并发新增代码的语义审阅另见 [CONCURRENT_HCSN_DELTA_ZH.md](CONCURRENT_HCSN_DELTA_ZH.md)。

发布期间 main 从 e0ff2d9d 前进到 280005fd。显式祖先检查通过；
除本轮 38 个既已发布路径外，该段相对审计基线只新增两个外部文档变化：
`docs/learning/NDU_FBSDE_SPEC.md` 与 `docs/learning/ALGORITHM_SPECS.json`。
完整差异已读，内容是参数场参考对齐，没有 Rust/Cargo/构建/测试配置变化。
它们不构成运行资格；具体身份见 [CONCURRENT_PARENT_DELTA.json](CONCURRENT_PARENT_DELTA.json)
与 [CONCURRENT_DOCS_IDENTITIES.json](CONCURRENT_DOCS_IDENTITIES.json)。

GitHub Actions 的实际观察与本地/ROG门分开记账。对 9a3a840a 的 push runs 读取时，
blocking-ci（52446942434）和 postmerge-ci（52446942394）都为 completed/cancelled；
没有把取消记录写成云端 CI 通过。后续最终提交的 Actions 状态按新的实际观察记录。
在科学源码头b46b15eb的实际读取中，blocking-ci 52457925117与postmerge-ci 52457925120均为queued、conclusion=null，
见 [SOURCE_HEAD_ACTIONS_OBSERVATION.json](SOURCE_HEAD_ACTIONS_OBSERVATION.json)。该观察不代表最终文档头或CI已完成。

## 最终文件身份核对

六个既有实验目录共143项明确身份断言全部匹配，120个不同本地文件在结束时重新核对无变化。
E2原先没有总manifest，本次新增其十文件的机械身份清单，原十文件未修改；原始两个Colab归档成员也分别核对。
本项只核对列明的文件、依赖和可定位来源，不重跑科学测试，不重新证明provider内部行为。
E2历史PROVENANCE中的一个inner runner独立原件未定位，其hash元数据仍标未核验。
完整范围见 [CANONICAL_MANIFEST_VERIFICATION.json](CANONICAL_MANIFEST_VERIFICATION.json)。
Joint-clock在独立的原始云档、四科学源和最终GitHub回读中另行核验；不把它混入上述六目录计数。
