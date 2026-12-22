# Native226 数据独立性、目标来源与同 226/92 BP 比较合同

日期：2026-12-21。状态：源级审计与后续实现合同；本包没有运行新模型、生成新目标、训练、重新拟合或新确认评估。

## 结论与必须纠正的表述

1. 当前 P15 的 y 不是外部 AI agent 的可观察教师轨迹。它是训练标签驱动的解析输出误差、固定读出逆问题和内部可达轨迹构造共同产生的 drive 目标。可以说当前 Direct proposal 不调用主体网络 JVP/VJP；不能说全链梯度无关、全链 BP-free，或已验证外部 agent 轨迹模仿。
2. 当前 32 条是已曝光训练诊断。其原初始化祖先已用全部 5,999 fit 行训练；1,495 development 行用于 checkpoint 选择。官方 3,498 test 行也有更早实际评估记录。没有一块现成 PenDigits 分区能仅凭重新命名或重新抽样成为本轮新盲测。
3. 同 226 参数 profile、同 92 可训练坐标的 BP 尚缺实际反向实现与资格。旧 166 反向可复用 law/phase，但不能直接当新 profile 的梯度。新 60 个系数初始为零时仍必须获得 feature 梯度；照抄 primal 的零系数 skip 会造成真实实现错误。
4. 已有固定编辑的 32 条实际 free-forward CE 改善保留；它不是独立泛化结果，也不是 BP 训练时间比较。下面冻结一个可实现的匹配基线，后续必须单独取得真实资格；本包不提前报告通过。

所有文件身份见 [READ_SOURCE_PINS.json](READ_SOURCE_PINS.json)。原训练归档与白名单文本恢复见 [ORIGINAL_TRAINING_SOURCE_PINS.json](ORIGINAL_TRAINING_SOURCE_PINS.json)；完整索引与样本映射见 [exposure/KNOWN_EXPOSURE_INDICES.json](exposure/KNOWN_EXPOSURE_INDICES.json)。本轮仅解码原 split 的整数索引、读源码/旧结果并核原字，没有重新执行 normalizer 或科学脚本。

## 一、输入来源和可审计曝光范围

### 1. 固定编码，不是新数据生成器

原 [study.py](sources/dataset-provenance/original_study_source.py) 的 normalize 函数将 16 个坐标列按 f32 重排为 8×2，再除以 50、减 1；追加首帧零差分和后续坐标差分，以及固定的 8 点位置序列。五列为 x、y、Δx、Δy、位置。编码器不拟合全体数据均值或方差。

原 [编码器](sources/dataset-provenance/encode_original_training_inputs_20261221.py) 从固定源只提取 normalize 的 AST，并核原训练 NPZ 与 split 原字。输出 [data.rs](sources/native226-reference/data.rs) 将八帧每帧重复十次，80 个数值 tick 内依次提供同一五维记录；它不是 80 个独立样本，也不是物理传感器时间。

固定输入：
- 官方训练派生 NPZ：98,647 B，SHA256 f2fa113df27bcb7b79f8131e0477b7560b5d44c6788aeccd9bbe92bcb9e47160。
- 原 split：11,905 B，SHA256 ebfc06efe1a440a93699e851fe9a31801e87290337905a02ad7781ef06732e20。
- 当前 fit_inputs.bin：965,859 B，SHA256 02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b。
- dev_inputs.bin：240,715 B，SHA256 ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6。

原 split seed 20261208851，逐类别排列后按每类 floor(n/5) 分到 dev，其余 fit，最后排序。实际整数解码确认 5,999+1,495=7,494，互斥且覆盖原训练文件。这里的 split 不等于本轮未曝光。

### 2. 祖先训练和更早评估已覆盖全部原文件

原 287,343 B training_seed271_initial.tar.gz，SHA256 1ab993099dd0be33c78316837a4edd29f5377957fa7f7ae4f188a9eae40f4fd6，在固定 Git 对象中恢复；没有导入或执行训练代码，也没有反序列化模型。原归档 42 个普通文件的清单全部保留，只取 8 个必要文本及原 split。

[train_validation.py](original-training-source/training/train_validation.py) 每 epoch 对全部 fit 行排列并遍历。实际 [qvi_271_REPORT.json](original-training-source/training/results/qvi_271_REPORT.json) 为 20 epochs、480 updates、selected_epoch=20；原协议用 0/5/10/15/20 的全部 dev CE 选择 checkpoint。其参数经原导出链成为 reflected 系列的初始化，而不是新的随机未训练模型。

更早固定 7a7083b3 的 [FIT_DEV.compact.json](sources/head-study/FIT_DEV.compact.json) 对两个模型各生成全部 5,999 fit 特征，使用 dev 选择 head 方案。[TEST_RESULT.json](sources/head-study/TEST_RESULT.json) 又实际评估两个模型各全部 3,498 官方 test 样本及各自 7 个方案；它本身明确 fresh_blind_claim=false、UNKNOWN_PRIOR_EXPOSURE_NOT_EXCLUDED。当前不能把这个早已曝光的 test 重新称为新确认集。

这说明已知工程历史中的曝光，并不证明当前 P15 直接训练了官方 test 标签，也不证明已查尽全世界所有历史。最小可靠结论是：在本次可追溯链内，旧 fit、dev、官方 test 都不具备新的盲测身份。

### 3. 近端样本与索引

原 batch.rs 的 24×32 调度是 fit position = (37×(32r+j)+17) mod 1000；保存的 fit diagnostic panel 是同一排列前 256。原 reflected parent 的执行记录包含 24 轮/768 个 VJP 与 61,440 reverse steps。S42/S51 协议及后续 P15 使用的 round0 是前 32 条；本审计没有用协议代替未读实际结果，全部 5,999 的祖先训练证据已经独立足以排除“剩余 fit 盲测”。

当前 32 fit position：
17,54,91,128,165,202,239,276,313,350,387,424,461,498,535,572,609,646,683,720,757,794,831,868,905,942,979,16,53,90,127,164。

其官方训练文件 0-based 行号：
18,68,114,164,204,249,293,333,378,432,479,528,570,617,660,712,759,802,844,898,938,981,1034,1079,1119,1161,1209,17,65,113,163,203。

完整 5,999/1,495 映射及 32/256/768 面板已存 CSV/JSON。P15 每 Cell 的 2,560 行是同 32 条的 80 个状态点；四个 Cell 共享相同任务，不能把 10,240 行当独立泛化样本。当前四个 SSE 面 3/3/2/3 在 226 CE 前冻结，能支持“本次未根据 226 CE 选面”，不能消除之前设计/样本/架构的曝光。

## 二、P15 目标 y 的完整来源

直接来源：[direct_targets.rs](sources/reflected-original/direct_targets.rs) 的 Head::new / Head::target / Head::reachable / Templates；[direct.rs](sources/native226-reference/direct.rs) 的 force_example / generate。已核原源码 SHA 与固定 Git blob。

令当前保存 free-forward 的 logit 为 z，真实训练标签为 c，固定读出矩阵 W∈R^(8×10)，p=softmax(z)。目标程序先计算

\[
e=e_c-p=-\nabla_z CE,\qquad
d=(WW^\top+I_8)^{-1}We.
\]

Head::target 第 343–353 行明确是解析 CE error，不是外部教师输出。每批建立一次 8×8 Cholesky，再逐例求解；检查相对残差≤1e−9。将 d 的无穷范数限制到 .02，再根据 80×4 个严格可达 q 条件选择单个 β=min(1,bound/2)，没有正的 β 下限。

Templates 用两个固定时间形状 φ、ψ 将调整后的 8 维 mean/final displacement 映射为每个 upper Cell 的边界位移。force_example 的每一步使用

\[
b^*_{t+1}=b^{base}_{t+1}+\Delta_t,\quad
v^*_t=(b^*_{t+1}-b^{forced}_t)/DT,
\quad q_t=(b^{forced}_t+v^*_t/\rho-LOW)/SPAN,
\quad y_t=\log q_t-\log(1-q_t).
\]

要求 q 严格位于 (0,1)、边界与速度有效，再执行真实 reflected population law；lower 速度取原轨迹并检查 lower 状态一致。八列 X 是这个内部 forced old state 上的 [1,self,lower0..3,−Call,Risk]。因此 y、X 都带有目标构造的信息；它们不是部署时自然可得的外部轨迹观测。

随后 [p15_saved_collocation_v1.py](sources/collocation/p15_saved_collocation_v1.py) 的 run_cell 第 742–746 行从保存九列的最后一列取 y，构造额外 15 项，不重新生成目标。新 SSE 事件继续使用这个固定 y；它改变拟合目标/正则选项，不改变 y 的来源。native226 的实时 forward 只读实际 old state 产生 23 列，不读保存的 y 或 forced state，这是已经完成的实现边界。

**准确术语：** 当前 Direct 的主体 proposal 路径无 body JVP/VJP；其目标仍含 CE 输出梯度、固定读出线性逆问题和人工指定的时间形状。其原初始化还来自 BP/Adam 训练。可以研究用这种混合机制减少主体反向成本；尚未证明能替代全栈 BP 或从外部 agent 轨迹自动学出 foundation model。

## 三、同 226/92 比较的精确模型身份

[PROFILE_LAYOUT.json](sources/native226/PROFILE_LAYOUT.json) 与 [p15_profile.rs](sources/native226/p15_profile.rs) 定义新研究 profile：
- 总参数 226=166+60。
- 仅 upper4×23=92 可变；原 134 位冻结，包括读出 90 位。
- 原 upper32 控制位仍对应 bias/self/lower4/Call/Risk；新增 upper4×15 实时二次项。
- upper gain 索引 36..43 存实际有效 f64，floor=1e−8（0x1.5798ee2308c3ap-27），没有 inverse-softplus。
- lower gain 索引 28..35 仍是原 raw-softplus；它们冻结。
- 八个控制器同步读取同一 OLD state。P15 五变量为 upper self+四个 lower normalized boundary，经 clip 后取 i≤j 的 15 项。没有新当前输入通道、上下文或初始化语义。

原 forward 的求和顺序、零扩展 skip 与 signed-zero 处理必须原字保留。候选 BP 仅追加私有反向/训练观察模块；原 forward 位语义不因新增反向改变。更新时通过 from_fixed_edit(original166,&theta92) 重建并逐位核 frozen134，不能通过旧 raw-gain 编码往返。

已完成的固定 SSE 编辑在同 32 条上 CE 0.9484320275065059→0.9382032984669352，正确数 21→21；96 次 forward 包括 32 原、32 零扩展 parity、32 编辑。此处只引用原 [结果报告](sources/native226/RESULTS_20261221_ZH.md)，没有重跑。它说明一个已曝光训练面板的实际 CE 改善，准确率未提高。

## 四、可复用的 native adjoint 与缺失链式导数

旧 [reverse.rs](sources/reflected-original/reverse.rs) 绑定原 Network166 和自身产生的 retained primal；不能传入 Network226 或任意伪造 trace。可复用原 [law_pullback](sources/reflected-original/reverse_law.rs) 的有限体积/FIFO/反射质量与 end-frame reset 规则，以及 [phase_pullback](sources/reflected-original/reverse_phase.rs) 的实际 Call/Risk 状态链。

旧 phase 解析导数对原近零多项式分支只在截断精度内对应；不是整个浮点程序处处精确 C² 的定理。新资格必须沿用这项边界，不能以旧 166 梯度检查代替新 226 检查。

令 n_i=2(b_i−LOW)/SPAN−1，c_i=clip(n_i,−1,1)，upper drive 为

\[
d=\theta_0+\theta_1n_{self}+\sum_{\ell=0}^3\theta_{2+\ell}n_\ell
-\theta_6 C+\theta_7 R+\sum_{i\le j}a_{ij}c_i c_j.
\]

原 law_pullback 给速度伴随量 \bar v。定义

\[
q=\rho\,SPAN\,\sigma'(d)\bar v.
\]

速度还有独立的当前自身边界项 −ρ·\bar v，不能漏掉。23 个系数的增量梯度是 q 乘对应实时 feature；尤其有效 gain 的两个梯度是 −qC、qR，**不乘旧 raw gain 的 sigmoid**。

对多项式状态部分，

\[
S_i=2a_{ii}c_i+\sum_{j\ne i}a_{\min(i,j),\max(i,j)}c_j,
\quad
\bar b_i\mathrel{+}={2q\over SPAN}(\ell_i+\kappa_i S_i),
\]

其中 ℓ_i 是既有 self/lower 线性系数，κ_i 为 clip 导数。phase 的 observation seed 是 (−qθ6,qθ7)，须通过旧 phase_pullback 回传 active、age、boundary。不能把 Call/Risk 固定为常量特征来省略真正的动态 BP。

clip 内部 κ=1，外部 κ=0；等于 ±1 时实现选用原 flags==0 的 κ=1 分支值，但不得称为两侧经典导数。数值检查应选严格内部或不跨相同 piece 的样本；碰到不可微边界明确拒绝该资格，而不是调容差隐藏。

**零系数陷阱：** 原 primal 对 a_ij=0 跳过乘加是位级 parity 手段。参数方向导数 ∂d/∂a_ij=c_i c_j 仍然存在。反向若也跳过这一参数梯度，60 个初始零参数将被错误冻结。只有状态导数中的 a_ij 因子可以自然为零。

固定读出将 logit seed p−e_c 传到八个 mean/final features：final seed 只放最后一个 post-state，mean seed 每个 post-state均除以 T，再按逆时间 law/control/phase 顺序走。固定134仅禁止更新参数，不允许截断影响可训练参数的状态依赖。

最小新增接口：
1. 私有 Linearization226 绑定 &Network226、输入、自己经 forward_observed 得到的 initial/ControlStep/Forward；不接受外部 trace。
2. pullback92(&[f64;10]) 返回 [[f64;23];4]、reverse_steps/branch 诊断。不提供写入其他134的通道。
3. projected_step92：有限梯度/步长检查；仅两列 gain 做 max(floor,θ−lr*g)，其余可训练维正常更新；借 from_fixed_edit 核原134保持。
4. 独立资格/诊断 driver，明确 qualification 与 training 两种事件；默认不训练，不能把编译成功当梯度资格。

## 五、固定比较合同：两种问题必须分开

机器可读合同见 [COMPARISON_CONTRACT_V1.json](COMPARISON_CONTRACT_V1.json)。

### A. 保存设计的 SSE 问题

固定 X23、内部 y、同两项 gain 下界，目标是 ||Xθ−y||²。解析法、Schur 法与梯度法若比较，必须同目标、同设计、同约束。此梯度是普通固定线性回归梯度，不能冒称经过完整动力学的 BP。本项目已保存该固定设计的精确/可行解证据，本审计不再重复求解。

### B. 同 profile 的完整动态 CE 训练诊断

拟定唯一有限 baseline：
- 与编辑臂相同的原166初始化与零扩展226、同92可训练直接坐标、同134冻结、同gain floor。
- 相同且已经曝光的 round0 32 条和标签；不把原24轮768条滚动数据与这32条混为等数据。
- full-batch projected SGD，lr=.01，固定24 updates，无 momentum、无线搜索、无额外候选、无 dev/test 选 checkpoint，endpoint=24。
- 所有 epoch/失败保留；中途 CE 只是曲线，不选最好结果；读取新确认集前必须冻结最终参数。
- 这是一种预先固定的 BP 基线，不代表所有 BP 超参数最优。编辑臂使用内部 drive SSE、BP 臂使用动态 CE，最终比较是相同输入/参数自由度下任务结果和成本，不是相同训练目标的优化器优劣证明。
- 不把本轮 BP 的 CE 指标反过来选择既有 P15 面；原编辑参数与面已冻结。任何额外搜索必须新版本、计入信息与成本预算。
- 源码与运行合同先交独立审阅；目前没有新训练结果。

### C. 最小新反向资格（尚未执行）

使用已曝光 fit position17，固定两个步长 1e−5/1e−6；一例 zero-extension 初始化和一例固定小幅非零 P15 的 interior-gain 模型。用实际模型产生 primal，做92坐标有限差分及固定方向导数检查，保留所有坐标/步长误差，不挑最好步长。两项 gain floor 另做可行单侧检查，clip端点不能套中心差分。先冻结具体扰动、容差、调用计数和资源；未通过不得训练。

必须覆盖：零 P15 系数仍有 feature 梯度、非零 P15 的状态反馈、直接有效 gain、post-step mean/final 时序、冻结134与同源forward位级 parity、错误shape/nonfinite/invalidgain拒绝。独立 law/phase 原资格可复用其已测内容，但不能免除此226链资格。

## 六、成本与信息预算

当前 native226 的 child CPU .095638s / wall .626864s 是96次 forward含输出的事件，不是训练成本。其唯一 compile、首次准入失败、实际 observer/保存/复核均另有记录；不得将 forward 时间与 BP 训练时间直接相除。

完整编辑成本至少分开记录：
- 共用初始化的历史20epoch BP训练（两臂可作为共同前置成本；若讲全链不能删除）。
- 原 retained task forwards、解析 CE error、8×8 factor/solves、可达性约束与 replay。
- forced law/phase、collocation 保存、P15设计、16个候选面与选择/精确资格、失败及重复读取。
- 固定编辑构造、真实 free-forward 验证、参数/来源完整性与输出。

完整 BP 成本至少包括实际226 primal、真实reverse、92梯度聚合、投影/参数重建、任何评估、拒绝与资源开销。两臂均报告初始化是否共用、已存在制品的发现成本与复用成本，不把缓存读取当第一次发现成本。跨机器/编译器/不同计时范围的历史小计只能并列说明；若要声称时间优势，需要另冻相同硬件/源/输入和同质量门槛的计时合同。此次只准备代码，不重跑编辑路线。

数值控制器的标签/内部目标与外部 agent 轨迹是不同信息。后者还需要真实可观察轨迹格式、许可、缺失动作/状态处理、当前来源验证与单独的评价任务；本次 digit 研究并未提供这些证据。

## 七、可接受的新确认输入与冻结顺序

原两份官方文件目前均不能提供本轮 fresh blind claim。可行的后续路线有条件：
1. 独立收集此前未用于模型/协议/特征/面选取的新数字记录，保存采集来源、writer/episode分组、原记录与标签流程；在获取确认结果前冻结两候选、编码器、指标、失败处理和统计单位。
2. 对旧记录施加冻结后新抽样的合法扰动，仅可确认该条件扰动分布的鲁棒性；不能称为新writer或原任务分布泛化，且标签保持必须有依据。
3. 新随机种子、未看标签、不同文件名、同fit剩余行、相同样本更多tick均不自动产生独立确认。

独立性来自采样与信息隔离合同，不来自字节哈希。若无writer身份，只能给记录级描述并声明无法建立writer-disjoint资格。对未来独立任务组才适用相应配对区间；当前32是开发诊断，不提供独立泛化置信结论。

冻结次序是：实现/梯度资格→预定训练endpoint→冻结两候选→取得确认输入与标签→唯一确认评价。任何候选或指标调整后，已揭示的确认集合变成开发数据；不能继续使用原 fresh 名称。

## 八、本轮实际工作与剩余资格

本轮实际：恢复一个固定训练归档的必要原字；读取42个源/结果快照并核 SHA/Git blob；只解码原 split 整数、生成曝光映射；推导匹配反向接口。没有新 forward、target generation、fit、training 或确认评估。

尚未闭合：新226反向实现/数值资格、预定同32完整CE baseline、可审计新确认数据、同质量完整训练时间比较。批准实现候选与冻结源不等于批准启动训练；后续源码和资源合同独立保留，不覆盖本报告。

此报告支持一个具体工程方向：保留原生动力学、增加真实可训练的60维控制表达，再对匹配92维BP与结构化编辑作可审计比较。它没有证明用户增长必然形成 foundation model，也没有将内部标签驱动的控制研究写成真实agent轨迹在线训练已完成。
