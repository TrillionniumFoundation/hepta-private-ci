# Hepta Neuron 与 HeptaTrader 的权重边界

截至本轮核查，最能解释“算子验证通过、总体价值仍不足”的证据有两条。历史 fit11 的同一组 Q 权重在开发图上提升，在新图上仍会损害根价值。真实 EUR.USD 特征上的读出在预测重置时保留了日内信号，首达方向却无法稳定迁移。两者的共同教训是要把表征、读出、动作、未来路径和全局目标逐段验算。它们来自不同的模型和评估任务。

## 固定版本与模型身份

[主分支快照 03d4c780](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/03d4c78009b7bf05cb228671362ca09264eb29a2) 经 GitHub 按 commit 读取。下列研究目录从历史提交读取，不能按同名路径假定已经在该主分支部署。

| 对象 | 已确认的对象与证据 | 适用边界 |
|---|---|---|
| 原生编辑 | [codex-rs/hepta-neuron/src/weight_edit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03d4c78009b7bf05cb228671362ca09264eb29a2/codex-rs/hepta-neuron/src/weight_edit.rs) 与同目录 lib.rs | 以来源、编码器、状态模式、解码器和目标五项摘要绑定请求。求固定特征、固定目标的最小范数仿射参数候选。调用方仍须鉴别数据来源、回读存储字和验收端到端目标。 |
| 原生标量 NDU | [codex-rs/hepta-ndu/src/recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03d4c78009b7bf05cb228671362ca09264eb29a2/codex-rs/hepta-ndu/src/recursive.rs) | 有限路径至多 512 事件。即时项和终值都须在边界内，折现因子在零与一之间。Q32 先乘后取最近偶，再加即时项并投影。输出权限 DENY_ALL。 |
| 历史 pocket4 Laya | [4c4a10c5 下的参数审核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c4a10c5faeea9619a217045e1087e3b0e8a13c0/qualification/wsp_pocket_weight_calibration_20261202/PROOFS_AND_FINDINGS.md) | 适配器 2,379 个 F32 元素，六个张量，属于 PRICE 和 ACT/ESCALATE。历史 32 条用于训练的原始 Brier 改善 0.0006998825，经已拟合的居中校准仅余 0.00000020218，类别决定不变。该数字不能代替当前训练状态或未来收益。 |
| 研究网络 fit11 | [1bd33b04 下的六个环节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1bd33b0416a43e0021e26a8996994d8490b1481d/qualification/wsp_structured_weight_research_20261202/SIX_ROLES_AND_REMAINING_GAPS_ZH.md) 及[实验汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1bd33b0416a43e0021e26a8996994d8490b1481d/qualification/wsp_structured_weight_research_20261202/README.md) | 原模型 SHA-256 为 cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b。输入 85 维，48 个 tanh 单元，4 个仿射输出。研究用提交奖励取决于终点符号。 |
| 独立 ScaleNet 归档 | [2276725f 下的状态与身份](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2276725fe26a443ccc592c04f1f5c448228f0173/qualification/wsp_pocket4_current_scalenet_20261130/README.md) | 11 月 30 日记录的是 Flickr8k 多模态实验，另列当时的金融数据门。不能从该进程推断 HeptaTrader 开启训练。 |

历史 Laya 底座 SHA-256 为 `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204`，适配器为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。R13 与 R14 的特征和读出沿用这一来源，当前新实验可核对的是封存的七维 PRICE 输出及后续读出权重。在这些材料上不存在可直接命名为六个环节的六组底座张量。

## 六个环节的诊断

| 环节 | fit11 与主分支的可检查结构 | 本轮历史回放得到的决策 |
|---|---|---|
| 状态表示 | 43 个公开量、33 个质量分量、9 个预测量组成输入，隐藏向量加偏置为 49 维。历史存储设计矩阵满列秩。若在全部旧行上要求实数 logits 逐个不变，则每一列编辑属于零核，只允许零编辑。 | R14 对七类 PRICE 作去均值镜像分解，再与历史路径、点差、报价年龄、时间和后验交互。四组特征都出现过方向误差贡献变号，不能把某一组在某一时钟的提升推广到全部。 |
| First-Passage / Reset | 原始八个物理参数经约束映射生成三张 33×33 矩阵，再产生十二张转移缓存表。仅读取缓存的运行路径看不到未重新编译的元数据改动。 | 历史首达方向特征在未穿越时有回退，历史复位位为代理。另用未来 300 秒的真实路径做标签，严格区分首次触达方向、重置后双向运动、固定双边界均触及。 |
| Call / Put | fit11 的 SUBMIT 分数为 1−2p 和 2p−1。原生编译器允许终点符号单个互补分数、首达含生存三类、曾触达两个边际或四类联合分布。 | 保持两侧优势之和，编辑差值时仍可改变是否执行。固定执行时点与自由择时的反事实分离了这两种效果。ACT 表示接受回答，不能解释成买卖方向。 |
| Belief | fit11 的第 4 行 B49 经过 sigmoid。真实行情实验用历史波动后验。 | 去掉后验组后，四个时钟上的重置日内误差改善都减弱，但给定触达后的方向仍不稳。波动信息适合进入风险与路径建模，方向收益须独立验收。 |
| Continuation Q | fit11 的 Q147 选择 WAIT、READ、REPAIR。历史固定编辑在 16 开发图上根均值由 0.23775 增至 0.29166，另 128 图有 6 个负根、468 个负状态，119 图整模回退。 | 新研究用每小时四槽、两次权利的优势读出。从父策略真实后续路径构造方向目标。只把方向目标里的续值归零，主编辑的触发动作未变。共同项和已有续值仍在，不能推出 Q 整体冗余。 |
| NDU | 研究图按终端奖励减费用计。主分支是带边界、单位和折现的多种工具。 | 回放逐路径递推截断效用，另验原始支付、预截断与拆分事件三种传入方式。简单预截断即时支付会改变价值。两事件等价变换及有限路径核对见配套实验。 |

## 对 Agent 的实现要求

1. 按已验来源生成依赖图，至少明示实际参数、只读统计量、解码器、缓存编译器、数值类型、是否影响动作。若动作对拟改目标局部或全域不敏感，先以路径或界证明，再缩小搜索。
2. 对冻结特征，主分支 `compile_affine_weight_edit_v1` 支持最多 256 个输入特征、16 个输出和 512 条约束，以增广行二次重正交 QR 求解。其算术是 binary64 分开乘加。下述 540 个耦合方向参数由专用线性求解器处理，不能直接送入一个现成的宽度 540 请求。分块分别求解也会遗漏共享即时方向与分槽续值的交叉约束。
3. 对固定的单调有限 DAG，若所有状态共有下界 L，终端值至少为 L，且实际执行动作在各状态满足 TₐL≥L，则按逆拓扑归纳有 V≥L。可用它替代“全部旧 logits 保持”的过强条件。若实际选择是共享权重的 argmax，需要同时验证分支可实现性、存储精度、并列规则及未访问状态。固定数据上的证明没有自动覆盖新分布。
4. 对居中校准 q=π+λ(p−μ)，若 λ 在可行区间内且按平方损失重新求解，纯均值平移被消去，正比例缩放被系数的逆缩放抵消。先在校准后和真实决策上验收横向变化，能避免在不可见方向反复训练。
5. 候选先在隔离内存回读，记录旧字和更改后字、哈希、来源、预算、动作差异和价值门。失败恢复旧字并验证字节身份。本轮 540 字只在研究缓冲区回滚，未授权实盘选择。

新增结果、逐层证明、复算命令见 `neuron_work/README.zh-CN.md` 与同目录脚本。历史提交中的实验均按历史证据引用。
