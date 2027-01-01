# Pocket4 实际 Checkpoint：116 臂缓存权重实验与输入故障诊断

日期：2026-12-29，America/New_York。科学对象是实际 Laya 子模型的 PRICE 头；所有样本均已在历史训练与选择中暴露。

**新增结果**：116 臂后又完成完整缓存 PRICE 下游 CPU 重放及 W1+head 联合到达界。粗三角界已经排除全部 31 个错误样本的类别翻转，见第 9 节；此结论仍限定于实数合并权重模型与原预算。

## 1. 已完成的结果

已完成 **92 臂原保守预算实验、24 臂完整父球补充实验、458 项身份与标签检查**。两个实验只在隔离目录创建真实 adapter 文件并验证逆向恢复，原 Checkpoint 和特征文件保持不变。全部 116 臂的已见分类命中均没有改善。完整父球内，直接求解和同容量归一化 SGD 能降低原始概率损失，结果相近；没有证据证明直接编辑普遍优于训练，也未证明交易收益或 NDU 改善。

最强负结果具有数学边界：对固定捕获的 h3、共享 scorer.3 线性权重及原历史父模型范数约束，31 个错误样本的真类翻转都不可达，最低间隔/可改动上界比值为 **44.0613006785**。该界不排除 scorer.1、编码器、状态表示或不同模型架构的修改。

现场运行的是 Laya 训练/评价守护程序；读取时实际 RUNNING=0、ADMITTED=0，累计 COMPLETED=114。守护进程存活不能表述为正在梯度训练。这份实际模型也不是已经接入 First-Passage、Reset、Call/Put、Belief、Continuation Q 或 NDU 的 Hepta Neuron Checkpoint。

本目录不提供原始市场数据、特征向量或 adapter 全体权重。[92 臂结果](RESULT.public.json)、[24 臂结果](full_parent_ball/RESULT.public.json)、[绑定检查](BINDING_AUDIT.public.json)保留全部方法与数值，没有筛选最佳臂发布。

## 2. 模型身份与真实前向依赖

| 对象 | 固定身份 |
| --- | --- |
| 基座 | convaiinnovations/laya-multilingual；revision e4e9ddf21a7b1903b7acffd8814ad4307bf63a67 |
| 基座文件 | 643,835,514 B；SHA-256 9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204 |
| 实际子 adapter | 9,988 B；SHA-256 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |
| 子 manifest | 4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9 |
| 历史父 adapter | 9,572 B；52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73 |
| 历史父 manifest | e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904 |
| feature manifest | a05a2d95e7f34f256c503294752fb96dfd943d5974cdb6d84b6452730dc50a1e |
| 原训练 dataset | 3d433188692b36ae93cef13192a79397f64e256a6788e0adc401b188e47452e9 |

PRICE 在 7 个选项表示上共享一个标量 scorer，不是 7 行独立分类矩阵。hidden size 为 768；本轮只修改 model.scorer.3.A 的 768 个 F32 元素，固定 B 与上游参数。

| 模块 | A、B 形状 | 有效结构 |
| --- | --- | --- |
| scorer.1 | [2,768]、[4,2] | 在 768×768 层的 4 行施加 rank-2 修改 |
| scorer.3 | [1,768]、[1,1] | 共享 1×768 PRICE 打分头 |
| act_head.2 | [1,64]、[2,1] | 2×256 ACT 头中前 64 列的 rank-1 修改 |

ACT 表示 ACT/ESCALATE，即父答案是否正确，不是 BUY/SELL。PRICE 概率的 top-1、top-1/top-2 差、熵、选项数还进入 ACT。detach 仅切断梯度，不取消数值依赖；修改 PRICE 后不能复用旧 ACT 隐状态。本轮没有这样复用，也没有评估 ACT。

实际目标是 300 秒未来 mid-price 的 7 档分类 CE，没有已执行轨迹把其转写为手续费后收益或 NDU。114 个完成作业不是累计连续训练：每个作业从固定父候选开始、重置优化器，仅四个 epoch 内连续继承。

## 3. 暴露边界、身份补审与标签

32 行全部曾用于 TRAIN、测量、校准和选择，类别数为 [0,5,8,9,5,4,1]。时间顺序 16 行拟合/16 行重放面板也不是 holdout：当前子模型已训练过全部 32 行。五个 seed 只改变 minibatch 顺序，不提供新样本或统计独立性。

2026-12-05 capture 保存 32×7×768 child h3 与 logits；原 receipt 有 35 次 full-model forward，其中 child native control 仅 3 个索引。本轮新 full-model forward=0。实际 Checkpoint 实验是被身份绑定的实际缓存头重放，不是重新执行完整 GPU 模型。

458 项检查核对了 current/parent scorer.1.A/B、scorer.3.A/B 与 capture 的逐字节一致，冻结 scorer base/LayerNorm 与实际基座的 F16→F32 张量一致，以及 candidate/job/capture/CPU_INPUTS/base 身份链。父 adapter 确实只有 4 个 scorer 因子、无 ACT adapter，故父 ACT=基座有实际文件依据。

32 个标签与原 forward receipt、实际 TRAIN 行集合、原 dataset 重建一致。0…6 对应 (-10,-3,-1,1,3,10) bps 升序边界，问题选项同序；32 个七选项 mask 全有效。捕获 logits softmax 对原 raw_probs 的最大误差为 4.2722335947e-8。未重跑 tokenizer/encoder，不能扩大为对任意模板与序列化缺陷的全面排除。[全部检查](BINDING_AUDIT.public.json)通过。

首次补审误假设 base manifest 有 base_id 字段，在元数据阶段 KeyError；修正为真实 verify_snapshot 的 canonical digest 后通过。已保留[失败源](failures/binding_audit_v1_failed.py)、[失败回执](failures/BINDING_V1_FAILURE.public.json)、[两个执行终态](BINDING_EXECUTION_RECEIPTS.public.json)。没有因该错误改动科学结果或 Checkpoint。

## 4. 原 92 臂：保守球与有限步训练

设计为 2 个面板 × 保护开/关 × 23 臂。每格包含 direct 1、2 个损失 × 2 个优化器 × 5 个 seed 共 20、范数匹配随机 sham 1、no-op 1。Adam/归一化 SGD 每臂实际执行 512 步线性头梯度、batch 8；不是把代数解改称训练。direct 使用 SVD 与对偶参数二分，0 梯度步。

方法具有相同 768 个坐标、独特标签、起点与约束，但计算次数不匹配，优化器未在独立数据上调参，只是预声明有限步基线。Adam 与归一化 SGD 的相同数值学习率不代表相同步长范数。

生产约束相对**原历史父模型**每层 0.005、全局 0.0025，固定层已用预算必须计入。原 child 相对变化：scorer.1=0.0003084495、scorer.3=0.0046883841、ACT=0.0016627908、global=0.0003313350，均通过。不能从 child 重新开始一份 0.005 预算。

原实验使用 child 内接球半径 0.99×(R−父子距离)=0.0001284708724；它只是父球的保守子集。protected 将最早 4 个拟合行的中心化 logits 作为零空间约束。原 92 臂只记录保护漂移，没有独立硬门；实测最大 3.7465776703e-7，不是位级不变。

下表为 all32_seen 无保护结果，训练方法取五 seed 均值。其他面板及范围见 [SUMMARY.public.json](SUMMARY.public.json)。

| 方法 | 原始 CE ↓ | Brier ↓ | 命中 | 单臂提案时间 |
| --- | ---: | ---: | ---: | ---: |
| unchanged | 2.350429449 | 0.982979086 | 1/32 | — |
| direct | 2.349602328 | 0.982726988 | 1/32 | 55.48 ms |
| Adam，平方目标 | 2.350220141 | 0.982915994 | 1/32 | 33.21 ms |
| 归一化 SGD，平方目标 | 2.349602370 | 0.982727022 | 1/32 | 26.36 ms |
| Adam，CE | 2.350213659 | 0.982914003 | 1/32 | 33.27 ms |
| 归一化 SGD，CE | 2.349602276 | 0.982726852 | 1/32 | 31.45 ms |
| norm-matched sham | 2.350455069 | 0.982986891 | 1/32 | 未单列 |

同平方目标 SGD 已接近 direct，不能只选较差的 Adam 宣称闭式方法胜出。protected direct CE=2.350428079。时间 16/16 面板无保护 direct 的重放 CE=2.593279770、0/16，基线 2.594495703、0/16，仍无命中改善。

92 臂共 5.8501 秒 wall、5.4397 秒 CPU，0 GPU。嵌套 F32 CPU 基线对捕获 logits 的最大误差 4.7683715820e-7，32 行 argmax 一致，但非逐位相等。[执行终态](EXECUTION_RECEIPT.public.json)为 succeeded/exit 0/durable output。

## 5. 24 臂：完整父球连续参考与实际 F32 写回

补充设计为 all32_seen × 保护开/关 × 12 臂：direct 1、平方目标归一化 SGD 5、CE 归一化 SGD 5、no-op 1。原 92 臂未改动。

记 e=w_child−w_parent，P 为保护条件的零空间正交投影，原父球半径为 R。约束 δ=Pδ 且 ||e+δ||≤R 等价于：

δ=−Pe+u，Pu=u，||u||≤R*=sqrt(R²−||(I−P)e||²)。

原 child 初始化必须是 δ=0、u=Pe。将最小二乘目标平移为 r+XPe 后求 u；梯度提案 v 的投影为 −Pe+clip_R*(Pv+Pe)。独立推导见 [FULL_PARENT_BALL_DERIVATION_ZH.md](../FULL_PARENT_BALL_DERIVATION_ZH.md)。

未收缩完整父球的 F64 连续最优参考单列、未写入；全部实际候选统一在 R_guard=(1−1e-6)R* 中求解/投影。该余量是工程规则，不是已证明的 F32 舍入上界。实际写回必须通过 head/global 范数、有限值、protected 中心化 logit 最大漂移≤2e-6 三类门，失败臂保留、不调整半径重试。实际 24/24 全部通过。

| 保护 | 方法 | 原始 CE ↓ | Brier ↓ | 命中 | 提案时间 |
| --- | --- | ---: | ---: | ---: | ---: |
| 无 | unchanged | 2.350429449 | 0.982979086 | 1/32 | — |
| 无 | direct，带数值余量 | 2.339325530 | 0.979593985 | 1/32 | 46.16 ms |
| 无 | 归一化 SGD，平方，5 seed 均值 | 2.339326023 | 0.979594479 | 1/32 | 28.92 ms |
| 无 | 归一化 SGD，CE，5 seed 均值 | 2.339324614 | 0.979591771 | 1/32 | 31.88 ms |
| 有 | unchanged | 2.350429449 | 0.982979086 | 1/32 | — |
| 有 | direct，带数值余量 | 2.350407334 | 0.982968159 | 1/32 | 36.14 ms |
| 有 | 归一化 SGD，平方，5 seed 均值 | 2.350407938 | 0.982968686 | 1/32 | 48.74 ms |
| 有 | 归一化 SGD，CE，5 seed 均值 | 2.350407360 | 0.982968385 | 1/32 | 54.91 ms |

无保护时，未收缩完整父球参考平方目标 0.588681289294；guarded F64 解 0.588681309091；实际 F32 写回 0.588681310807。未收缩参考 stationarity residual 为 7.04e-15，保护版 1.74e-15；保护连续约束误差约 9.22e-15。这仅支持给定正半径、固定 h3、平方代理目标的数值最优性，不能称全模型、NDU 或所有边界情形的通用最优。

完整父球允许更大的概率改善，原小球确实低估了可得改进。但扩大后仍无命中改善，同平方 SGD 仍接近 direct；CE 训练的 CE 略优于平方 direct，也符合目标不同。新 SGD 学习率为 R_guard/20，旧实验为内接球半径/20，跨轮比较必须披露其改变。

24 臂共 4.9356 秒 wall、4.6906 秒 CPU、0 GPU、0 encoder forward。最大 protected 漂移 3.7465776703e-7，低于预声明门。完整参考、几何、每 seed 和逆恢复 SHA 见 [结果](full_parent_ball/RESULT.public.json)，[执行回执](full_parent_ball/EXECUTION_RECEIPT.public.json)确认终态。

## 6. 校准对照与固定头不可达性

CE/Brier 来自 raw PRICE softmax，未应用生产 calibration。温度、符号及常量概率是机制对照，不属于获准权重预算内候选，也未部署。

| all32_seen 对照 | CE ↓ | Brier ↓ | 命中 |
| --- | ---: | ---: | ---: |
| 原始子模型 | 2.350429449 | 0.982979086 | 1/32 |
| 温度 2 | 2.094706479 | 0.901994031 | 1/32 |
| 温度 10 | 1.966933954 | 0.863205511 | 1/32 |
| logits 符号翻转 | 1.959416192 | 0.866049157 | 6/32 |
| 均匀概率 | 1.945910149 | 0.857142857 | 0/32（固定平局规则） |
| TRAIN 先验，每类 +0.5 | 1.667926099 | 0.793592541 | 9/32 |

均匀分布的 0/32 因 np.argmax 固定选第 0 类、该类标签数恰为 0；不是均匀随机分类的期望准确率。正温度不改变 argmax，能解释概率过度自信，不能解释命中修复。符号翻转只是极性诊断，不证明标签错误或表示已修复。

历史生产记录的校准后子 Brier 约 0.79498258、先验约 0.79503616，两者均 9/32，model_weight 约 0.039751。概率分数改善可由趋平或先验混合解释，不能自动归因于新的行情能力。本轮先验与生产先验配方不完全相同。时间 16/16 面板仅用前半拟合先验时，后半 CE=2.367690595、Brier=0.962195924、2/16，仍为已见重放。

不可达性不依赖优化器。对每个错误预测 j≠y，令 a=h3_j−h3_y。任意 w∈B(w_parent,R) 满足 a·w≥a·w_parent−R||a||。31 行均有 a·w_parent/(R||a||)>1，最小 44.0613，因此至少该竞争类仍高于真类。共享 bias 在差分中抵消，protected 进一步缩小可行集。

R=min(每层头预算,全局剩余头预算)=min(0.00208218787784,0.0486081216016)。这个实数界针对完整父球，并非原小球。原生浮点舍入的形式化误差上界尚未证明；116 次 F32 重放命中不变另有实际记录。该界不覆盖上游 scorer.1、编码器或状态表示修改。

## 7. 当前输入故障与 E5 尚缺证据

2026-12-29 20:58:19.613 EST：feed/collector 均运行，配置目录和 period 绑定一致；当前片段 237 FAILURE、0 QUOTE，全为 SOCKET_CONNECT_FAILED。尾 5 条均 native exit 4、stdout 0 B、stderr 22 字符，来源为 STDERR_DIAGNOSTIC，故尚未到行情解析。source readiness 24/24 INPUT_UNAVAILABLE，最后合法 quote 为 2026-11-03 23:59:12.990 EST。[行情证据](FEED_DIAGNOSTIC.public.json)

21:03:53.352 EST：execution 为 activating/auto-restart、exit 6，近期错误 IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID；gateway 瞬时 running，但近期有 TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT、exit 7。socket inventory 有 execution.sock/events.sock listener，无 tools.sock。4097 条 execution.sock state 02 项不能解释成独立客户端数量。实际 operator CLI 的 native 分支连接 tools.sock，与 feed 失败一致。[网关链](GATEWAY_CHAIN.public.json)

这是有证据的执行恢复→网关就绪→采集连接故障链，不是采集器单纯停止，也未发现可由权重修改修复的解析错误。各样本不是原子跨文件快照；短尾错误码不能重新证明全部账本的具体分支。

旧 E5 审计精确路径为 research/wsp_continuation_20261225_3b67/pocket4_status/readonly_diagnosis/README.zh.md（[链接](../../wsp_continuation_20261225_3b67/pocket4_status/readonly_diagnosis/README.zh.md)）。其 source commit 是 9682ccade08f936c1ffe48952e3036d06244a684；关键文件 HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp，blob 2c25816274a91aa33021b3b5a4d39cbd92aaa503；启动顺序文件 ib_paper_execution_runtime_composition.cpp，blob 0a0ea2de3c42e7c941440444e8a272d0b0891688。

该旧审计固定 47,519 行/53,092,563 B OMS，SHA-256 1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80。检查点后有 accepted、place_sent、PreSubmitted，但无对应提交的完整执行闭合或合格零成交取消闭合，对应 accepted && !completedOrders.contains(order) && !zeroFillCancellations.contains(order)。旧审计不是本轮新的 broker 终态证明。

本轮按原 job 配置只查旧审计 extent 之后的字节：当前仍 53,092,563 B，mtime 仍在 11 月初，新增 extent=0、新记录=0、实际读取新增字节=0，metadata 稳定。没有重扫全 ledger 或再次验证旧完整 SHA，也没有发现可闭合 E5 的新终态。[新增记录检查](OMS_APPEND_CHECK.public.json)

仍缺能与原 command/req、correlation、account、instrument、side、service epoch、connection epoch、client 身份一致绑定的权威成交完成记录，或符合原合同的严格零成交取消终态及 quantity/remaining 证明。相同数字 order_id、PreSubmitted、未看到 fill、连接失败不能替代这些字段。本轮未查凭据，未下单/撤单，未改服务、源指针、guard 或 ledger，未用替代行情冒充原 feed 恢复。

独立资源门也仍在：MemAvailable=5,750,951,936 B<8 GiB，trainer-admission 报 HOST_AVAILABLE_MEMORY_BELOW_8GIB、HOST_FULL_MEMORY_PSI_PRESSURE。缓存头实验用单核、512 MiB 限额完成，没有启动重型 GPU worker。这不是行情或收益恢复的证据。

## 8. 上游缓存与交付边界

[UPSTREAM_CACHE_INVENTORY.public.json](UPSTREAM_CACHE_INVENTORY.public.json) 确认 32 行均有 scorer_1_input_after_frozen_layernorm `[1,7,768]` F32，当前文件 SHA 全匹配；features 形状相同，首行 LayerNorm check 逐字节相等。实际结构为 LayerNorm→RowLoRA Linear(768→768)→GELU(approximate=none)→RowLoRA Linear(768→1)，所有 scorer 参数完整捕获并已绑定。因此无需 encoder 即可重算 scorer.1→GELU→scorer.3 的完整 PRICE 下游，但必须先核 CPU/GELU 基线误差，不能编辑 W1 后继续用旧 h3。本文 116 臂不包括此后新增的表示级研究。

ACT 不完整：当前 manifest 没有 pooled encoder `[B,768]`、完整 ACT 输入 `[B,772]` 或 ACT 激活；40 行 ACT 也不等于 32 行 PRICE。尽管权重可从基座提取，不能猜测 pooled；需与输入/Checkpoint 绑定的 pooled、重新计算的 PRICE 四统计量及 ACT 权重才能回放。

已闭合的是：实物身份/cache/标签检查、固定头的同容量有限步比较、完整父球几何、隔离 adapter 编辑及逆恢复。116 臂所有非目标字节保持不变，inverse 恢复原整文件 SHA；这是 Python 文件实现，不冒称本轮调用了原生 HIA artifact API。

仍未闭合的是：未见前瞻质量、NDU/手续费后收益、原行情恢复及所列 Hepta Neuron 模块在真实模型上的权重映射。新观察=0；旧样本不能换个划分称未见；Laya forward 不能被 toy 数学模块代替。

复现需要已授权 learning-root、capture、job、父/子 artifact；公开包不含私有向量。源码、协议、全结果、成功/失败回执及 [FILE_MANIFEST.public.json](FILE_MANIFEST.public.json) 的逐文件 SHA/字节随附。后续质量和收益判断必须依赖来源契约正确、时间成熟的新观测，本轮没有授予上线权限。

## 9. 新增表示层结果：按证明停止无效训练分支

[表示层报告与推导](representation_reachability/REPRESENTATION_REACHABILITY_ZH.md)和[独立审查](representation_reachability/INDEPENDENT_REVIEW_ZH.md)给出完整证据。两组 32 行 scorer.1→GELU→scorer.3 CPU 基线通过预声明 h3≤5e-5、logit≤2e-5、argmax全部一致的门；child/parent logit 最大误差分别 1.9073e-6/2.3842e-6。

在原 parent 每层 0.005、global 0.0025 预算、固定当前 ACT 下，仅 W1、仅头、W1+头联合都排除 31/31 错行。联合粗三角界最小 margin/bound=5.555807811、最小剩余 margin=0.122427233；利用 GELU 二阶导抵消界后分别为 36.317136391、0.145463540。R1/R3 是耦合球的外包络，不是可同时用满的候选；任意四行矩阵扰动也只是包含实际 adapter 的保守放宽。

内部耗时 0.303724 秒 wall/0.275541 秒 CPU，0 encoder/GPU/参数修改。按事先声明，“界未排除才做小规模表示层 direct/梯度比较”的条件不成立，故没有再盲目加训练。这个新结论比固定 h3 头界更强，但仍不是原生 F32 全域误差证明，也不覆盖 encoder、支持集/预算变更、ACT、校准或 NDU；观察到的基线误差不能充当全域舍入上界。[完整逐行结果](representation_reachability/RESULT.public.json)
