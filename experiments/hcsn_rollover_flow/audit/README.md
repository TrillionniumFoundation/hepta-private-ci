# 仓库审计与实现边界

## 覆盖

锁定于美东 2026 年 12 月 12 日 22:06:31 的远端分支头清单，对应 [main 的 03d4c780](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/03d4c78009b7bf05cb228671362ca09264eb29a2)。上轮基准为 `f4ef9f57`。清单摘要与后缀集合见 [snapshot.json](snapshot.json)，主线按前两级目录统计见 [components.csv](components.csv)。[逐项问题表](issues.csv)延续上轮 B、H、N、R 编号。表中“沿用”只说明本轮未复算该旧命题。

| 层面 | 本轮处理 | 范围限制 |
|---|---|---|
| 分支 | 7,237 个名称，按已有工作约定跳过 301 个名称含 hia 的分支，余 6,936 个，含 758 个 HCSN 名称 | 不改动、检出或审查排除分支的独有内容。分支名筛选会漏掉别名 |
| 目录树 | 6,730 个不同头提交、6,681 个根树、81,033 个不同树，212,262 条不同路径、95,270,107 次分支文件出现 | 审计当前各头快照，不逐历史提交重放。路径重复按对象和树去重 |
| 主线 | 12,531 条文件路径，含 6,817 条 Rust 源路径。12,311 个不同文件对象逐一重算 Git 对象 ID 和 SHA-256 | 内容完整性、主题扫描和下面各模块的人工查验分开统计 |
| 支线增量 | 相对旧对象集新增 381 个文件对象，全部复算，另有 85,170 个已有源码与文档候选对象重新读取并核对大小与摘要 | 后缀清单见 JSON。所选主题路径与源后缀集的 12,040 个额外候选全含在这批内 |
| 合计 | 233,491 个不同文件对象中，97,862 个重新验算，共 1,629,198,294 字节 | 其余 135,629 个与上轮对象 ID 匹配，复用旧清单的大小及 SHA-256，没有重读其 17,833,721,841 字节 |

自动审批拒绝整批下载剩余二进制与归档。这批历史内容可能含浏览记录及设备原始资料。本轮没有继续批量获取它们。未逐行审查所有程序，未构建所有分支。对主线与新增对象做关键词检索，HX、反传、多模态和直接写入各命中 262、149、61、19 个候选。支线重读部分中，HX 类检索命中 5,878 个对象。关键词可重叠，命中只用于定位。主线相对上轮按路径比对仅 `codex-rs/hepta-matrixd/src/runtime/recovery_tests.rs` 不同。

**方法。** 对各分支头读提交中的根树，复算原始 Git 对象头与内容的 SHA-1。以目录前缀、树 ID 为键，把引用同一树的分支位图合并，按层遍历并在子路径传播。叶子按路径与文件对象 ID 合并位图，置位数给出重复出现次数。跳过 gitlink，不跟随符号链接。主线再按原始路径字节排序，以 `Git ID、SHA-256、字节数、路径` 的制表分隔清单核验。[verify.py](verify.py) 可在含基准提交与完整主线对象的克隆中离线重放主线核验。支线为当时的快照统计，未把私有分支清单、二进制或用户输入复制进研究目录。后续引用变化不会自动反映在此处。

## 已有成果与空白

| 位置 | 核对发现 | 对本研究的影响 |
|---|---|---|
| [QVI](../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs) | 固定 166 参数、8 个单元、40 个活动格和 8 个年龄格的 CPU 研究推理 | 两个训练检查点在 1,495 条开发输入分别复现，分类差异为零。新双贴合层另有参数格式 |
| [笔迹相位](../../../codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)和[只读读出](../../../codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs) | HCSNPD01 轨迹输入与七特征影子岭回归是两个接口 | 不可把本次任意宽度读出写入旧格式 |
| [连续时间计划](../../../codex-rs/hepta-neuron/src/continuous_time.rs) | 左端更新输入并在区间上保持，右端读出。时钟、预测窗口、合约剩余期分别处理 | 接入时应持有快慢状态和前一投影，声明神经时间映射 |
| [多模态入口](../../../codex-rs/hepta-neuron/src/multimodal_stem.rs) | 最多 32 个 Q24 仿射投影槽，缺模态补零并附掩码 | 本次数据为预提取摘要，仍需训练和校准原始模态前端与跨模态映射 |
| [权重编辑](../../../codex-rs/hepta-neuron/src/weight_edit.rs)与[信用分配](../../../codex-rs/hepta-neuron/src/plasticity/real_time_credit.rs) | 冻结仿射层的行空间求解和局部时间信用是不同路径 | 固定表征可累加正规方程。改动底层后必须更新上层统计并重测旧任务 |
| [R22 原生通道](../../../tools/hcsn/native_value_channels_r22_20261102) | 原始正侧定价核和导数在限定区间内可复核 | 支持的回收率与输入范围不含新振荡器。双贴合需要独立表和负侧分支 |
| [候选](../../../codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs)、[监督器](../../../codex-rs/hepta-automation/src/hcsn_job.rs)、[读取方](../../../codex-rs/hepta-agentd/src/hcsn_pen_model.rs) | 训练、提交候选、加载与激活有独立责任边界 | 本研究只新增隔离的实验。未接管签名、持久模型或在线推理 |
| [未知生成器](../../hcsn_unknown_generator_r19_20261101/REPORT_ZH.md)与[独立实现](../../../research/rrsnn_v4/hepta/README.md) | 已有项目覆盖首达、重置、比较和反例，未见稳定跨新规律通过的证据 | 下游分类和局部门的胜负不能推出任意任务迁移 |

**支线对照。** [早期研究状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4191cc51137c8ae096bfa5d940199f96b2c7645f/HEPTA_RESEARCH_STATUS.md) 的 24 项预设改进门槛均未通过。[四层研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4191cc51137c8ae096bfa5d940199f96b2c7645f/experiments/continuous_spiking_network/REPORT.md) 已有 229 次计划试验、58 次推理测量，报告双通道独有收益未分离，最高 1,601,540 参数的真实长历史任务仍近随机。[连续边界维护](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/59a94df2cc773047d9a0f641347eb200b2567a39/experiments/continuous_boundary_flow/MATH.md) 检验的是已知模型下的有限期任务。以上是对历史研究记录的审阅。

[PR 8336](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8336) 核对时尚未合入，头提交 `c405650b` 有 969 个变更文件。[原支线直接增益写入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/math/hx_direct_gain_edit/FINDINGS.zh-CN.md) 已对给定内部目标求控制器与反馈增益，本次补充从训练数据选择目标、反演受迫轨迹及评估下层重写。[该支线参数映射复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/math/hx_admissible_map/POST_EXECUTION_REVIEW.md) 记录过特定参数实体化后边界重构偏差最高 7.910553%。本次固定双贴合工作点及 R22 核验未覆盖该支线所有极端参数。

## 首轮云端资源核对

经 HeptaRuntime 发现 Colab CPU 和 T4 在授权检查报告 `AUTH_KEYRING_LOCKED`。Kaggle CPU 和 T4 就绪检查通过，分别发送离线数字训练复验与 GPU 合成梯度／计时任务。两次均在提交阶段返回 `HTTP_ERROR`，原请求后续检查仍为 `RECONCILIATION_REQUIRED`，提交效果未知，无完成结果或释放回执。未重复提交。不能判断提供方是否接受或计费。上述首轮训练、时间和误差数据均来自 Linux CPU，未将以前的 GPU 结果混入。

离线重建两份任务源的方式如下，路径从研究目录算起。这里的命令仅写出自包含脚本，不会提交任务。

```bash
python flow/bundle.py cloud_digits /tmp/hcsn_cpu.py
python flow/bundle.py gpu_sequence /tmp/hcsn_t4.py
sha256sum /tmp/hcsn_cpu.py /tmp/hcsn_t4.py
```

CPU 与 T4 脚本的 SHA-256 分别为 `43a0383218d9078865c6acb602c411796ca0d931d611efc94aa0c8b9d086a6da` 和 `484e33dc5f06ca8ca5856d608998479a825b5d5250b30cd504e8c7511f1d433e`。GPU 脚本需要 PyTorch 和 CUDA，本轮未能在 GPU 上核验。
## 12 月 13 日跨分支增量

[凌晨 00:29:44 纽约时间的第二次扫描](refresh.json)覆盖当时的 6,952 个分支名称。排除相同的 301 个 HIA 分支后，6,651 个头对应 6,476 个不同提交、6,439 个根树，遍历 79,231 个不同目录树，共 92,503,697 次普通文件出现，归并为 232,721 个不同文件对象。相对首次快照，纳入范围新增 10 个名称，10 个名称指向不同头，295 个名称已不在远端清单。本研究只推进自己的研究分支。新增对象数包含这个研究分支自身截至扫描时的输出。

[最新扫描的主线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/98a3f57d140d50f3c5d6f75b666c196f5c54443a)与冻结基准的 Git 根树均为 `dfe7380266d0f13952089dae1e4d29013a06a095`。12,531 条文件清单逐字节一致，原主线内容核验继续适用。两轮扫描间增加的 1,171 个文件对象中，对 1,068 个源文件、文档与文本数据重新从内容计算 Git 对象 ID 和 SHA-256，共 13,214,929 字节。余下 103 个只定位到树与文件对象 ID，包括压缩包、数组、编码载荷与 HIA 工件。文件夹统计各列依次为新增对象、重算对象、重算字节。文本摘要按对象 ID 排序，每项为十六进制 ID、一个空格、内容 SHA-256 和换行。远端头清单取 `git ls-remote --heads origin` 同时刻的输出。目录树覆盖与对象核验均不能替代逐行语义审阅。

- [Cell 日志读回](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/534f50eaa43f7f1e07fc82e1e950e9d9b1e92a65/codex-rs/hepta-neuron/src/cell_journal_readback.rs)针对完成确认的日志。[Cell 拆分](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a843d9aeaee7b6d68fed1de3a5712939722ad317/codex-rs/hepta-neuron/src/cell_split.rs)只投影已提交检查点。两者都不能把离线编辑自动提升为运行中的新模型。新驱动采用冻结窗口和独立读出摘要，线上发布、路由与并发交接仍须另验。
- [多模态输出分配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54d88766abcdf72399b77e1e2dcf93a24a2adacf/experiments/multimodal_output_portfolio/v8/runtime/README.md)用分时回执、声学观测和选择预算。它解决多路输出的资源选择，与此处的编码端事件预算可组合。目前实测为两个独立系统。
- [WSP 离线研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33e89be1a921a350d336634c3ab38904355d2500/qualification/wsp_gauge_replay_20261212/README.md)加入了检查点复验与时序迁移。这里把旧域变化、编辑次序及重放成本列为独立指标，避免从局部拟合推断线上收益。


## 后续资源与计时口径

第二轮从美东 12 月 13 日 00:00 左右开始。先通过 HeptaRuntime 评估 Colab 与 Kaggle，分别检查原申请。Colab 这次进入分配阶段，未观察到实际分配，内核提交计数为零。Kaggle 的 HTTP 错误仍要求对账。多次查询都没有获得可核验的完成或释放回执，未重复提交。资源状态及费用仍不能确认。[字节网络](../sequence/README.md)使用独立的 Linux RTX 4060 执行 CUDA 训练。其余表按目录注明 CPU 或数值证明环境。

实际主动推导、编写实现、审查与试验的持续时间独立于 CPU/GPU 累计时间。没有按小时拆任务，没有挂一个定长计算充作持续研究。连续 20 小时这一要求仍未完成。已知未决条件和证据范围见[逐项记录](issues.csv)。

## 第三次远端核对与 R16

[美东 12 月 13 日 01:33:16 快照](final_scan.json)有 6,942 个头。继续跳过名称包含 HIA 的 302 个分支。6,640 个纳入头对应 6,465 个不同提交、6,428 个根树。遍历 78,918 个目录树，共有 92,389,324 次文件出现，合并得 231,466 个不同文件对象。主线仍为 `98a3f57d140d50f3c5d6f75b666c196f5c54443a`，12,531 条清单与第二轮逐字节一致。相对第二次快照，5 个非排除头新增、11 个移动、16 个消失。全部 376 个新增对象为程序与文本记录，已重算 Git 对象 ID 和内容 SHA-256，合计 3,959,714 字节，包含本研究分支在该时点的新增结果。历史大对象的范围限制如上。没有把三个快照相加作为独立文件数。

最近增量中的 WSP R16 对本研究有三项影响。以下摘录项目内对照，未将其运行次数并入本实验。

- [单检查点定位](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e94644f7143e8dd17c0a8607d366b69fc2a5ae70/qualification/wsp_gauge_replay_20261212/wsp16_weight/README.md)以中心化的输出行几何和通道方向归一化对抗 ReLU 的等价重参数化。该方法按预设规则调整偏置或一行权重，成立范围依赖输入盒和模型结构。当前报价单元多了相同标定相消和双稳态问题。对单元做物理参数修改前，需要验证新状态轨迹和接收区间。直接把读出行范数当作真实发放强度不可靠。
- [云端编辑及梯度对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e94644f7143e8dd17c0a8607d366b69fc2a5ae70/qualification/wsp_gauge_replay_20261212/r16/cloud/README.md)给出的同位置测试 NLL 分别为原件 .77461、发布编辑 .77832、闭式读出投影 .77404、梯度法 .77398。恢复已知补丁的低秩方向与在一个未知检查点上发现有益编辑是两件事。它和本目录的[预测后再编码](../directgate/README.md)共同支持先提出候选，再用完整网络接受或回退的做法。
- [动作可达上界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e94644f7143e8dd17c0a8607d366b69fc2a5ae70/qualification/wsp_gauge_replay_20261212/r16/reach/README.md)先界定给定输出和选择器的可达范围。这一做法可移植到神经元训练。在[隐式反演](../implicit/README.md)中先检验每一步驱动上限，再检查全部反解的预激活是否落在共享输入矩阵的列空间。仅有逐点反演公式仍不能保证共享矩阵可实现整条轨迹。

到最后一次查询时，Colab 仍未观察到分配，内核提交为 0，Kaggle 仍为提交状态未知。没有以成功、已停止或零费用记账。
## 第四次快照及新并行进展

2026 年 12 月 13 日 07:35:55 UTC 的[第四次分支统计](fourth_scan.json)含 6,903 个头，按既有约定排除 302 个名称含 hia 的头。其余 6,601 个头对应 6,426 个提交、6,389 个根树、78,708 个不同目录树、231,732 个不同文件对象，分支文件出现 92,037,273 次。主线提交与第三次相同，12,531 行清单比较一致。对比第三次，未排除的头有 6 个新增、45 个消失、7 个移动。新增 542 个不同文件对象，选取其中 533 个源码和文本对象重算 Git ID 和 SHA-256，计 5,095,357 字节。余下 6 个二进制、2 个数值归档、1 个压缩包只核树中标识。这是远端时点比较，包含本研究分支当时已发布的结果。统计未包含此后本报告本身的更新。

- [Cell R10 的 HIA 实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3c032738df7ddf25504e3d9b21c3dee1db17483/research/cell-r10/hia/README.zh-CN.md)记录了七个小型整数函数的原生执行，每个函数另有 4,096 个测试输入。状态和回退由宿主管理。它支持把接收比较、候选选择、逐条校验做成整数函数。本文的具体接收器只完成独立翻译验证与源码解释，不能把另一组整数函数的运行当作本接收器已部署。
- [Cell R10 的逐类保护](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3c032738df7ddf25504e3d9b21c3dee1db17483/research/cell-r10/retention/README.zh-CN.md)中，未知请求复核改善了总体指标，仍有一个旧类误拒超限。因此编辑保护要同时检查单类、跨源和旧分数。本文固定输入上的分类间隔只能保护既有判决，不能保证新类开放集识别。
- [WSP R16 实际字节回写](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48ae491fbd72ae09909427e41e15c8f55b80ebfc/qualification/wsp_gauge_replay_20261212/r16/device/README.md)用冻结基座和因子求出一行参数，按 F32 写入副本并按原顺序重读核对。[有限半径编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48ae491fbd72ae09909427e41e15c8f55b80ebfc/qualification/wsp_gauge_replay_20261212/r16/physical/README.md)明确分开标签拟合与后续终端评价。本文的[绝对量 FP32 反例](../distributed/MIXED.md)进一步说明要对最终数值表示复测。训练的权重表示、传递的脉冲表示、读出选择不能混为一个舍入问题。
- [多模态输出组合 v9](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e94129f6bd8ac6e04945d9d0b8c2452b8ac814e1/experiments/multimodal_output_portfolio/v9/README.md)在对应的小型真实前缀任务上观察到普通特征优于固定事件特征，风险控制与中性控制的差异区间跨零。相应的 HCSN 试验要分开报告固定前端、学习对齐和决策效用。这里的字节损失、按人分类和模拟记忆检验不等同于四路生成质量。

## 复核范围补充

美东 12 月 13 日 02:49 再次查询两笔 HeptaRuntime 申请，两者仍显示 `RECONCILIATION_REQUIRED`。Colab 分配未确认，内核提交尝试数为 0，Kaggle 记录提交阶段的 `HTTP_ERROR` 及未知结果。未另行发起相同申请。后续 CPU 复算与已取得的 Linux 显卡训练记录按来源单列。连续研究时间尚未满 20 小时。

第四次树扫描之后，增加[静息恢复和一拍障碍](../charge/PREFIX.md)、[真实串行回放与整数通信](../charge/STREAM.md)、[最短时长](../reset/OPTIMAL.md)、[隐式求导](../reset/SMOOTH_PLAN.md)和[原生规划](../runtime/README.md)。这些结果属于本研究分支的新增内容。当时问题表共 54 项，其中 26 项在注明条件下通过、17 项只部分解决、5 项沿用既有结果、3 项开放、2 项沿用反例、1 项给出反例及可解条件。没有按“出现一种构造即解决通用模型”计数。

## 第五次快照及同仓结果

[远端快照](fifth_scan.json)取于 2026 年 12 月 13 日 08:38:43 UTC。分支头 6,824 个，仍按既有约定排除名称含 hia 的 302 个头。其余 6,522 个头对应 6,349 个提交、6,312 棵根树、78,397 个不同目录树、232,428 个不同文件对象，共 91,292,308 次文件出现。主线仍为 98a3f57d，12,531 个路径的对象清单同第四次逐字节一致。排除上述头后，本次新增 7 个头，移除 86 个，另有 6 个移动。树中新增 859 个文件对象，重算 833 个文本与源码对象的 Git ID 及 SHA-256，共 16,050,574 字节。21 个压缩文件、2 个外部编码文件、2 个数值归档及 1 幅图片仅核树中标识。本分支的远端增量也包含在内，同仓并行工作有后续变化时需按此时点理解。

- [Cell R11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3e4280509d512ddc080fd9f9641e51b932ad216/research/cell-r11/native_stream/README.zh-CN.md)记录 14 份 HIA 程序和七类角色，执行 23,257,021 次原生函数调用。覆盖整数路由。带指数运算的后续轮次另有浮点实现。这支持将候选比较和拒答放到 HIA，动力学积分和浮点评分继续单独验证。本研究接收端在宿主上复核同源 HIA 代码，不能借用该分支的原生运行次数。
- [逐类保持](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3e4280509d512ddc080fd9f9641e51b932ad216/research/cell-r11/retention11/README.zh-CN.md)沿用 549 条复核队列，改变一个决定后在既有面板上使 150 个旧类都达到误拒目标。已看过的面板依然需要新输入复测。[内容寻址](../charge/GEOMETRY.md)在原组没有误收陌生查询，换成另外 16 个字典则出现 38 次，反映了同一风险。
- [分散训练 R15](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/af5d7fdf4b0869291fabb545ba2b83ba6fdf9235/qualification/decentralized-cell-learning-r15-20261213/edit/README.zh-CN.md)对直接编辑做增量发布，保留首选，传输量从 27.015 MB 降为 6.990 MB，本机时间从 1.899 秒升到 2.575 秒。相同压缩用于 BP 仅需 2.375 MB。与[实际补位核算](../charge/WIRE.md)一样，比较方法必须计入返回指令、编码和等待。
- [全模态 v9 的新记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2be31584ee5c93a9c8050b92e443e7570d48520/experiments/multimodal_output_portfolio/v9/README.md)将一次到齐与逐步到达的输入分开。在后者可以等待新输入时，事件版本受益。训练事件驱动和阈值仍未超过同宽线性模型。低分辨率四头实验没有覆盖自由语言、可听语音或长视频的生成质量。

美东 03:38 第十次通过 HeptaRuntime 查询这两笔申请。Colab 仍未观察到分配且内核提交次数为 0，Kaggle 仍为提交结果未知。未重复发起，不把未知结果记为已回收或零成本。新增复验由 Linux CPU 与 RTX 4060 进行。此次研究仍未满连续 20 小时。

## 独立复核以前沿用的命题

本轮新增[不应期](../refractory/README.md)、[移动边界与反射](../walls/README.md)、[事件梯度](../events/README.md)、[五参数周期辨识](../orbit_fit/README.md)。上述五项对当前版本和指定构造有直接证据，旧版具体试验和参数表仍应按其自身记录理解。另对[同拍末端反馈](../events/FEEDBACK.md)和[有限矩历史](../refractory/MOMENTS.md)重新证明反例，给出增益范围或有限时段近似。

N10 新增[连续锁相与逐边扰动](../moving/LOCK.md)、[启动标定](../moving/LAUNCH.md)、[定时设计](../orbit_fit/LAG.md)。区分初态充分激励和已锁相两种情形，区分可观测全链与只看终端。给出同构单链定理和补充源连接后的统一误差界。网络未知、端点不全、失谐、变时延或共用观测噪声需要按条件另行分析。

[更新问题表](issues.csv)共 54 项。32 项限定通过，16 项部分解决，3 项有反例及可解条件，3 项开放。每一行都指向本分支可查的证据。开放的 B16 是全模态规模与能耗，N05 是云端执行完整性，N06 是持续研究时长。已给出反例的 B06、B10、B11 均不按原来的无条件命题通过。美东 04:05 第 11 次经 HeptaRuntime 查询仍为 `RECONCILIATION_REQUIRED`，Colab 对应分配未知，Kaggle 对应提交未知且保留 HTTP_ERROR。尚未获得这些请求的计算产物。
