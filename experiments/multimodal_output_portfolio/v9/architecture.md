# 从四路初值到交付的接口与实测

**建议沿用共享编码器，把训练和推理统一在同一套可执行动作与观测时序上。** 对每个请求先生成共同语义状态和四个有类型的候选前缀。控制器可请求新信息、更改候选内容、决定发布哪些模态以及何时停止。训练用最终交付及其代价评价完整轨迹，推理只用当前可见信息和学出的条件律。一个仅能决定「下个算力分给谁」的控制器仍缺少内容决策。

本页按固定提交核查[主干](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/lib.rs)、[组合研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/audit/README.zh-CN.md#L16-L20)与[七类细胞候选实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20b7b262be07cee065db8b0a4c89e9c865073757/scripts/hepta_cells/population.py#L1-L13)。后两者的实验结果单列。主干文件统计见[清单](audit.json)，下列源码链接给出判断依据。

## 哪些功能可以直接连接

| 环节 | 已实现的边界 | 对本方案的影响 |
|---|---|---|
| 原始输入 | [Q24 投影器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/multimodal_stem.rs#L17-L31)每槽最多 4,096 输入、1,024 输出，含掩码的总宽度至多 4,096。每个投影器至多 262,144 参数。[缺失模态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/multimodal_stem.rs#L343-L419)补零，末尾追加掩码，全缺失拒绝 | 先做分词、音频分帧和视频时空分块。明确「零观测」「未观测」和「用户不要求输出」三个不同状态。长序列保留可寻址的原始条件记忆 |
| 共享特征 | [SharedEncoderDriver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/shared_encoder.rs#L143-L223)每次请求执行一次，结果供多个细胞读取。[绑定检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/shared_encoder.rs#L260-L330)要求按共享编码器的域重算输入及输出摘要 | 将 stem 来源、模型版本和量化比例另行保存。切勿把 stem 的摘要当成共享编码器的输入摘要 |
| 时钟 | [HCSN 时间约定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/continuous_time.rs#L1-L45)按左端输入、右端读出，区分积分时长与预测期限 | 每条数据携带最后可见采样时间。控制器时间、音视频物理时间和解码器的步数分别记录 |
| 读出与路由 | [CellHeadV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/cell_head.rs#L11-L40)至多 16 个动作及价值、不确定度两行。每值限于正负 8。[Circuit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-intelligence/src/cell_circuit_route.rs#L186-L259)可选择一个子头或弃权 | 16 个四位掩码可共用一头。若再加停止或买信息，需要分层或多个对齐的头。词表、图像和波形由独立解码器处理 |
| 数据和参数更新 | [固定特征训练统计量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/head_learning_contract.rs#L17-L34)限宽 64、65,536 行。[权重编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/weight_edit.rs#L1-L36)用 QR 求固定表征下的仿射最小范数修正，支持 ContinuationQ 和 NduValue | 先在冻结表征上对续值、校准和保留样本施加线性约束，再检验实际解码和回滚。该解的最小范数性质只适用于给定线性系统 |
| 单请求执行 | [MP1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-ndu/src/modality_portfolio.rs#L126-L156)固定初始化 3,584、最多两次 8,704、预留 330,240 MAC。共 351,232。[选择和确认](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-ndu/src/modality_portfolio.rs#L176-L304)只许单路细化或四头一起发射 | 用于短程回放。多路同步改变、动态省略模态、可变价格或长序列需要扩展协议。模型工作单位与协议 MAC 逐项分账 |
| 既有数值基线 | 主干 [v6](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/experiments/multimodal_output_portfolio/v6/CONTINUATION_NATIVE.md#L1-L7) 是两行线性续值夹具。[任务头](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/task_head_native.rs#L1-L18)的固定布局围绕文字、图像及其关系 | 两者可以回归测试接口。自由语言、语音合成、高分辨率图像与长视频生成仍依赖各自训练的模型 |

### 研究分支已经走通的范围

1. [v7 的 Process](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v7/joint.py#L90-L131)把 4,868 个特征编码为 32 维，利用内容、电压、平滑重置和声学后验推进状态。四头给出 16 类文字、1,024 个音频数值、16×16 图片及同分辨率四帧视频。视觉输出沿用基准图加残差。[Rust 适配器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v7/runtime/joint_cells.rs#L200-L274)将输入按列分块，把解码按行切成 1、64、48、192 片。这里共 305 个读出分片。它要求所有模态到齐，缺失时直接报错。[冻结模型回放](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v7/runtime/TRAINED_CELLS.md#L5-L25)对 448 条请求做过量程修正。仅第一秒特征就曾达到 8.47856，移植时须重测范围。
2. [v8 决策器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/runtime/decision.rs#L205-L327)接收 16 个请求，分两次发放 8、4 个观察名额，再按联合掩码分配读出块，确认费用及文件摘要。[生成和文件回读](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/runtime/execute.py#L72-L103)在外部模型主机完成。[计时记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/runtime/README.md#L45-L59)显示中途版本采集与识别占 96.894/97.772 秒。控制器自身的提速对该工作负载的端到端影响很小。
3. [独立确认](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/validation/README.zh-CN.md#L12-L29)中，416 条新请求来自 13 人，中途熵相对首秒熵的风险差为 −0.000151，8 人改善，单侧精确检验为 0.29053，预定联合标准未通过。[两部影片的开放词汇试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/open/README.md#L1-L24)中，带 Hepta 表征的风险为 0.91909 和 1.10610，删除该表征后为 0.91304 和 1.08109。任务是转写与媒体描述量预测。保留简单熵策略、去掉 Hepta 的同型控制器及上下文预排这三类强对照。
4. [v8 连续时间估计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/merton_train/README.zh-CN.md#L1-L21)已给出一个可辨识性例子。观察最优份额不足以识别初态概率与共同初始质量。训练还要提供终端质量、初态统计或条件价值监督。该三状态模拟器的局部结果不能直接外推到媒体编码器。

## 七类细胞怎样服务四路输出

[候选七角色图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20b7b262be07cee065db8b0a4c89e9c865073757/scripts/hepta_cells/sign_operation_circuit.py#L8-L64)实现的是符号任务。[模式和回执协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20b7b262be07cee065db8b0a4c89e9c865073757/scripts/hepta_cells/OPERATION_EDGES.md#L9-L57)允许一个细胞以不同操作共享状态，保留来源和前序回执。下表给出向多模态生成迁移时的分工建议。

| 角色 | 每次决策的输入与输出 | 验收方法 |
|---|---|---|
| PERC | 将获准读取的原始前缀编码为共享语义、时空坐标、缺失掩码和四路初值 | 置换未来数据，首步全部状态及动作须保持相同 |
| MEM | 保存不可撤销的已交付前缀、可修订草稿、KV 与帧缓存、共享语义锚点 | 重启回放核对输出前缀、缓存版本和计费 |
| PRED | 给出动作条件下的联合观测与内容增量分布，保留共同冲击、失败和首达重置 | 在未用于拟合的轨迹上校准联合概率，分离同源噪声与实际跨头影响 |
| CTRL | 组合风险偏好、预算、内容候选与停止价值，求一个可执行动作 | 小问题与全策略枚举核对，大问题报告可行目标值与界 |
| VERIFY | 检查请求要求、声画同步、事实冲突、输出有效性及费用 | 记录按人或任务簇独立的质量判断，拒绝用同一打分器独立验收自身 |
| ACT | 只执行获选的读取、修订或交付，返回实物摘要、时延和新状态 | 重试去重，保留失败与超时，已发布部分不可无痕改写 |
| LEARN | 在轨迹结束后分别更新表征、动力学、解码器和控制器 | 冻结评价偏好，按生成版本复评、独立验收、保留回滚点 |

**初值必须保存做决策所需的证据。** 若两个等概率输入要求相反的文字且编码为同一状态，后续不再有能区分二者的观测，任意随机解码的准确率至多为一半。可将编码器输出写成共享状态、按位置读取的条件序列及四个初始隐变量。用相同前缀预测后续可观测分布和每个动作的联合损失，检验压缩后能否近似保持这些量。新信息到达时应更新信念和未交付草稿。

**真实训练按可执行动作分阶段。** 先用因果前缀重建、跨模态对齐和下一段预测训练编码器与四路解码器。再在同一冻结前缀上采样候选修订，随机分配部分可行分支，并保留行为概率、联合结果、停止和资源开销。由此拟合条件转移、效用及尾部损失。用精确小树或有界搜索提供价值及动作监督，跨头校准后再蒸馏。重新训练条件转移时保留分支概率对参数的导数。离线资料若从未尝试某一动作，须补充采样才能识别其反事实收益。

推理时先给必选模态预留解码、同步、校验和写出预算，再对剩余资源求解。连续份额可用于提议候选。实际执行仍须投影到整块、整帧或整段动作，投影后重算可行性与价值，执行一步后再依据可见反馈求解。模态同时受共同情景驱动时须对同一情景的联合输出评分，相互独立的四个排序无法反映跨头冲突。

## 新增的 HIA 数值内核与 Rust 回放

[v8 的 HIA](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/hia/README.zh-CN.md#L3-L17)已实现四个请求、八种掩码下的预算递推。[本次内核](pair_choice.hia)处理另一种决策。每次输入深度、余额、四位可行掩码、停止值和四对已包含概率的有符号分支贡献。HIA 检查范围与余额，拒绝禁用分支的非零贡献，取停止及可行动作之中价值最大的一个，同时返回第一名和第二名之差。并列取停止、文字、声音、图片、视频中的首项。宿主提供分支和分数，HIA 保证所实现的局部算术可复核。

**单步误差。** [适配器](hia_choice.py)用共同的二次幂缩放输入，使每个绝对值至多为 $2^{53}$，再取最近整数。缩放后的分支和误差至多为 1，停止项至多为 0.5。第一、二名差严格大于 2 时不会改变最优动作。否则以原始 binary64 的精确二进制有理数重算。即使两个有限数做浮点相加会溢出，这一比较仍有效。设 $B=2^{53}$，禁用项使用 $-2B-1$，检查乘加之前将越界的输入替换为零并保留拒绝标志。合法返回上界为 $8(4B+1)+4<2^{63}$。保证从给定的分支贡献开始，不含上游模型误差或概率乘法的舍入。

**整棵树。** [短程线性优化](hia_law.py)取模型预算 3、预留 1、各头成本 1/2/1/2，最多两次细化。模型预算与 MP1 的固定 MAC 费用分别约束动作。每个终止前缀的贡献已经包含到达概率。全树用同一比例将各终止项缩放到绝对值至多 $2^{51}$ 再取整。深度 $d$ 的子树至多有 $2^{2-d}$ 个叶，每个完整策略的误差至多是叶数的一半，取极大值保持此界。因此任一节点的动作间隔不超过 $2^{2-d}$ 时全树用有理数重算。若两项的最优后续具有完全相同的终止状态多重集，它们对任一组终止系数给出同一和，可只保留先出现的一项。子树有歧义时，重算恢复全部候选。该等价性要求费用和终止回报只依赖这里的状态。遇到顺序相关的切换费、发布前缀或缓存，必须先将其纳入状态。

**传输。** [MP1 适配器](mp1.py)可直接发送五个原始分数。为消除原生选择器的 $10^{-12}$ 容差对微小增益的影响，HIA 路径仅将胜出项编码为 1、其余为 0，递推保留原价值。Rust 复核这个动作、余额、版本、分支摘要和封存结果。其独立验证范围止于收到的表格。回放使用固定测试数据，不能证明解码器如实执行。真实承载需另存每次预测的分支表、可见前缀、偏好、模型、随机种子、原始输出与实际成本。

[复核结果](hia_results.json)采用与 v7 相同的 [65 个固定 Git 对象](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v7/runtime/hia_blobs.json)，编译为 Linux x86-64 机器码。共调用 29,957 次，其中 96 次与解释器交叉核对。下列工作量均属数值与协议验证。

| 验证 | 结果 |
|---|---|
| 整数边界 | 4,096 次与独立整数规范相同，其中 1,620 个无效输入被拒绝 |
| 单步选择 | 普通、刻意近并列、极端指数各 4,096 组，全部与精确和一致。分别回退 0、3,840、1,305 次。直接浮点求和选错 0、2,807、2 次 |
| 整树选择 | 固定模型与改变单价及观测精度各 256 次。每次枚举 13 个状态上的 11 个确定策略，512 次全对。合并相同终止集合后，有理数回退由 415 次降至 0 次。普通浮点实现有 71 次选择了不同但等值的策略 |
| Rust 跨进程回放 | 128 个会话，261 次选择，650 行回复逐行核对通过。原生可执行文件 SHA-256 为 `aaee756639c87fb7c3b39d482f20c4ba4d3e92381118fd5556cd0b5377630895` |

**复现。** 在本目录使用 Python 3.12 与 NumPy。机器码复核使用 Linux x86-64、GNU ld 和固定的 [Hepta 源码](https://github.com/TrillionniumFoundation/Hepta/tree/4eb5d1242f49745f5bceb2134e2db5f189952478)。将 `MP1_BINARY` 指向已构建的 [ndu-modality-portfolio](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-ndu/src/bin/ndu-modality-portfolio.rs#L1-L10) 即可生成并核对同一批回执。单元测试可独立运行。

```sh
python3 -B -m unittest test_mp1 test_hia_choice
python3 -B check_hia_choice.py "$HEPTA_SOURCE" --rust "$MP1_BINARY"
```

HIA 适合承担整数决策、预算和可跨后端对照的算术。动态规划遍历、训练、条件概率估计、媒体解码与回执持久化仍交由宿主。[配对计时](media.md)在固定交付件下比较了 HIA 加 MP1 与直接 MP1 两条集成路径。后者在四轮中均更快。

## 主干 Hepta Neuron 对真实 CREMA-D 前缀的投影

[原生程序](crema_stem.rs)把固定长度的输入包交给主干的 `ModalityProjectorV1` 和 `MultimodalStemProjectionV1`。在 HeptaRuntime 的 Linux 工作机上，离线构建所用 `hepta-neuron`、`hepta-infer-core`、`hepta-types` 目录逐项与归档比对，Git 树分别为 `5a9df7d0307c12a7f615d7bb9ffebc3caec4802e`、`4a5b4473c9e6494c73d9a63deac425114ab77e6b`、`b2228e0a216790cd8701840d8a72494db271a6d7`，与本次主干快照相同。独立 Cargo 项目没有改动这些 crate。

每一时刻，输入依次是四位词组编码、四行各 40 项频谱、首帧和当前帧各 100 个灰度值。音频投影按频带对四行求平均，其余三块采用恒等映射，末尾另附四位缺失掩码。本文的图像与视频共享第一帧，文字只作词组提示。既有词表以外的提示共用一个未知类别。测试集词组与拟合词组隔离，不能从这里推断对新词义的泛化。

取 $Q=2^{24}$，字节 $x$ 在原生端表示为 $xQ/256$。四项平均仍是整数倍 $Q/1024$，因此输入、均值以及掩码均可用 Q24 精确表达。[Python 接口](crema_stem.py)恢复到原实验使用的 255 分母，首时刻使用静帧，后续使用当前帧。事件状态更新和读出训练仍在 NumPy。每次请求仅接收指定阶段获准使用的前缀，按长度 1、3、5 顺序重算状态，独立验证时另测全部缺失组合。

[逐项验证](check_crema_stem.py)覆盖 27 人、646 条片段、5 个时刻以及每个时刻的 15 个非空输入子集。共 48,450 次投影、12,015,600 个整数特征值和全部来源、清单及投影摘要均与独立计算一致。全缺失、输入截断、掩码越界、无效文字、缺失槽夹带非零值这五类输入均拒绝。完整观测时相对原浮点编码的最大绝对误差为普通版 $2.23\times 10^{-16}$ 以内、事件版 $2.78\times 10^{-16}$ 以内。详见[汇总](crema_stem_results.json)。这些子集是同一批素材上的算术验证。缺失模态下还须另行检验预测质量。

在有权读取原缓存、已安装 Rust 1.96.0 与依赖的 Linux 主机，从本目录运行下面的命令。`SOURCE` 指向上述主干源码根，`CACHE` 为含原始三个拆分的派生缓存目录。不同链接环境可能改变二进制摘要。

```sh
export RUSTUP_TOOLCHAIN=1.96.0
work=$(mktemp -d)
binary=$(python3 -B build_stem.py "$SOURCE" "$work/stem")
python3 -B check_crema_stem.py "$binary" "$CACHE"
```
