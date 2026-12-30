# Predictor 的世界版本兼容与分桶计数

**只保留旧 32 个增量，不能恢复进度分段后的历史。** 这里实现两种可复算的迁移。完整历史可追溯时，保留原有 32 个计数并增加 72 项。旧历史不含分段证据时，旧接口照常更新，四个新桶从切换时刻开始记账。两条路径都能退回旧读出并保留切换后的标签。

实测仅用自造对话和自造容量样本。原版 HIA V9 在独立 Python 进程完成 106 次调用，与 V8 重建的整份输入输出记录摘要一致。没有读取新语料、重算旧语料准确率、执行完整 0.1B 前向或签发正式资格。这里的新版端口仅输出每个预测时域所需的四个整数。新的概率权重或校准规则需要单独验证。

## 原规则规定了什么

审查固定 [主线 31c959d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/31c959d1f5e25e6bd8399aba1e321dad7fbd489d/codex-rs) 的 [九件清单](predictor_revision_main.sha256)。本节是代码核查，未在本试验执行 Rust 资格判决。

- [指标定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31c959d1f5e25e6bd8399aba1e321dad7fbd489d/codex-rs/hepta-types/src/cell_role_gates/metric_kind.rs#L189-L251) 将 `PredictorWorldRevisionCompatibility` 编为 25，单位 Ppm。角色还要求 NLL、Brier、多步误差、校准及 OOD。[回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31c959d1f5e25e6bd8399aba1e321dad7fbd489d/codex-rs/hepta-types/src/cell_role_gates/metric_receipts.rs#L14-L42) 要求非负且不超过百万、样本数非零、观测有摘要。[策略](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31c959d1f5e25e6bd8399aba1e321dad7fbd489d/codex-rs/hepta-types/src/cell_role_metric_policy.rs#L78-L145) 绑定画像、零变化基线、未来窗口及每个必需指标的阈值。枚举没有指定如何数一次世界版本试验。不能把同一状态的多次读回相加，直接签发一百万 Ppm。
- [Neuron 接收路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31c959d1f5e25e6bd8399aba1e321dad7fbd489d/codex-rs/hepta-neuron/src/cell_role.rs#L231-L299) 要求按请求摘要找回已提交的所有者操作，再核对角色、Cell、代际、提议者、独立证据所有者和观察工件。实验中的摘要不具有该效力。
- [Cell 分裂合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31c959d1f5e25e6bd8399aba1e321dad7fbd489d/codex-rs/hepta-types/src/cell_split.rs#L125-L171) 的 Partition 或 Custom 变换需源、目标模式和映射摘要。Copy 或 Reset 不接受非零映射摘要。正式分裂还有[严格后继代际、至少两子体、独立评估者等要求](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31c959d1f5e25e6bd8399aba1e321dad7fbd489d/codex-rs/hepta-types/src/cell_split.rs#L351-L421)，以及继承、路由、终止端口、资源账、回退前身和外部评测回执。[运行时](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31c959d1f5e25e6bd8399aba1e321dad7fbd489d/codex-rs/hepta-runtime/src/cell_split.rs#L651-L691) 还需已提交检查点、指定权重及代际写入栅栏，未完成的准备或迁移在重开时会被隔离。这里的内存路由开关不承接这些职权。

## 世界、观测与反例

沿用 [冻结模型](lifetime_model.cjs) 的观测时点。相邻的用户发言合为一段 U，每个系统发言 S 都作预测。令 $t$ 为当下 S 之前的用户段数，$g=[t≥2]+[t≥5]+[t≥8]$。上下文仍为 $c=4u+2a+q$，依次取最近用户收尾、当前系统收尾、当前系统问句。对话关闭后才取该 S 后的用户段数，把 0、1 至 2、至少 3 段分别标为 $j=0,1,2$。改变分段点、用户连续段定义、关闭规则、语义抽取、标签时域或先验时必须重新估计可迁移信息。只有进度细化且标签定义不变时，下述证明适用。

旧 [合成演示](predictor_probe.cjs) 的 `labels` 逐条累计 U。若把每个 U 当成一条消息，遇到连续 U 时就与冻结模型不一致。新 [计数器](predictor_revision.cjs) 从后向前按连续段计算未来，在长度 0 至 5 的全部 9,331 条六符号历史、29,860 个 S 上，与冻结模型正向计算逐项相符。若沿用逐消息计数，至少一次的标签差 0 个，至少三次的标签差 800 个，涉及 672 条历史。原 HIA 标量图只消费给定的未来数，本身不判断消息如何分段。

设 0 为普通用户、1 为用户收尾，2 至 5 顺序为系统位 00、01、10、11。以下两条合法序列各有 5 段 U 和 6 条 S。

- A 为 `0 2 0 3 2 0 2 0 2 0 2`。
- B 为 `0 2 3 0 2 0 2 0 2 0 2`。

即使保留旧的每条 S 的有序三元组（上下文、近时域标签、远时域标签），两份记录仍完全相同。唯一问句在 A 中已过两段，在 B 中只过一段。c1 的旧近时域预测均为 12/13。若用同一组旧先验分别检验各桶，第一桶在 A 为 11/12，B 为 12/13。远时域分别为 8/12、9/13。它们只是证明不可辨识的探针。把四份含先验的分子分母相加会得到错误的 45/49，必须先剥离各桶伪计数，归并后只加一份先验。

## 可保留的信息及代价

设每个 $(g,c)$ 对应三类增量 $(x,y,z)$。原两时域的成功和失败增量可恢复为 $(y+z,x,z,x+y)$，逆为 $(F_0,S_0-S_1,S_1)$。须有 $S_0+F_0=S_1+F_1$、$S_0≥S_1$ 且四个增量均为 0 至 65,536 的整数。分段无关的原量由各桶求和得到。原量即使不再作为首选输出，也必须单独检查总容量。某桶可以继续自增时，旧总量可能已满。

- **完整迁移**要求可信的四桶统计或可核对的闭合历史。先验和旧总量保持原位，只存前三桶 72 项，第四桶等于总量减前三桶，任何负余数拒绝。仅汇总匹配不能证明桶分配正确。换桶但未更新已知摘要会被拒绝，若生成者同时控制所谓可信摘要，错误分配仍可通过。
- **向前迁移**使用单独冻结的旧计数作为未分配历史。再保存四桶 96 项，仅合并切换后的新观测，核对未分配量加新桶等于当前旧总量。若外部未分配量可靠，也可扣回最后一桶。本实现多留一桶用于独立核对。既不能把未知旧例均分，也不能把新统计称作全历史分层结果。
- **最小性范围**为按事件线性可加、能对无界计数做精确线性恢复的统计。在每个桶分别取 $t=1,2,5,8$，构造命中各上下文和结果的 S，在原处复制该 S 一次。用户段边界、所有其他标签均不变。实测 96 对合法历史的计数差恰为 96 个单位向量。故新统计有 96 个独立方向，旧按桶求和的秩为 24，缺 72 个方向。这不是有限上界下的最少字节证明，也不要求每个任务都保留全部计数。
- **输出端口**为 `localStats(state,c,past)`。按近、远时域各返回 `[s,n,b,m]`，依次为本地全部桶成功数、全部桶样本数、当前桶成功数、当前桶样本数。均不含伪计数。只要新读出是这四个量和固定外部参数的确定函数，就可精确重建其输入。若把历史分布当作外部先验，必须另行固定其证据及数据边界，避免同一段历史重复加权。聚合统计无法复原在线历史预测、单例删除、合并前的发言原文、更细的时间段或其他窗口的标签。

## 权重与生命周期实测

保留 [原布局](predictor_zh.md) 的 `blocks.0.out.weight[34:46,167:183]`。原读者仍见相同 12 行。新计数的第 $k$ 位对应物理行 $29+k$、列 $183+24g+3c+j$，事件号 $176+24g+3c+j$。五位十三进制小端，各位取值 0 至 12，按原容量限制读写。新逻辑表为 1,017 × 988，原列起点向后移 5。扩展要求先在 24 层保留第 29 至 33 输出行，检查偏置为零。整块预留 491,520 字节，首层行片 20,480 字节。额外计数实际分配 360 或 480 个 F32 坐标，分别为 1,440 或 1,920 字节。未含宿主副本、历史、摘要和未分配基线。该布局只针对本次冻结的 0.1B 分支。

[实验](predictor_revision_test.cjs) 先用 96 段作迁移依据，再处理 96 个关闭事务，共 544 个新 S。两条路径从 V1 进入 V2，32 次提交后切回 V1，再过 32 次回到 V2，最后再提交 32 次。每次路由切换都要求排空和严格后继代际。旧路由期间继续双写。每个检查点重读 JSON，独立按原模型重计，256 组旧读出和 256 组分桶探针均逐整数相符，路由另核对 64 组旧预测及 192 组新统计。若切回后只写旧计数，则需保留可重放历史或重新起算，不能恢复原来的全时段细分。

| 迁移路径 | 事务 | 旧动态数位改写 | 新数位改写 | 改写值字节 |
|---|---:|---:|---:|---:|
| 完整 | 96 | 468 | 298 | 3,064 |
| 向前 | 96 | 468 | 329 | 3,188 |

按整段关闭后改变的 F32 坐标计费，未计地址、旧值、存储和传输。两条路径都从初态重放完整增量，再逆序恢复，分别检查首层 17,408 个 F32。逆序恢复只检验局部参数可逆性。实际路由回退不应删除已提交观测。28 个负控涵盖缺历史、错误绑定、版本和代际、重放、非法符号、超量、未关闭、跨行及跨层改写等。第二个 S 超限时第一个试写未发布。旧检查点和独立预期摘要同时回滚仍不可检测。此测试没有断电恢复、跨主机同步、可信外部时间或真实事务日志。

[分区读回](predictor_revision_slice.cjs) 按先前的冷启动近似计算完整迁移、向前迁移和容量压力三种切片。每组核对 1,017 个地址，新增 5,085 和原有 12,204 个位置无错误舍入，最大绝对偏差分别不超过 0.000301 和 0.000186。只重算有效驱动与指定输出，不保证一般跨时隐藏状态、完整父权重或 ACT 轨迹。预留新行会改变模板。正式应用还需要对真实父体确认地址空闲、所有层偏置、旧激活、完整摘要和回退链。

[原版 HIA 验算](predictor_revision_native.py) 从上述三组物理读回的整数数位重建旧计数和四桶，另按合成对话逐位置枚举复核前两组。使用固定 [V9 原件](https://github.com/TrillionniumFoundation/Hepta/tree/809f3523b585a33f2229db941de052cce9b35be8/hepta) 和 26 件源码摘要。旧图完成 24 次旧查询、16 次旧更新提案、64 次分桶更新提案，每次 1,379 步，另 2 次饱和后的更新被拒绝。原版 Python 运行的 106 组输入输出记录 SHA-256 为 `a69aa55de5c37d27a8a084383f4b0b49f26dd73e97922cc55e122eb356a53b33`，与 V8 独立整数预期相符。原版 VM 的 106 项是抽取的定点测试。完整生命周期和分桶路由在 V8 执行，其中原图通过受限解释器运行 700 次查询、2,259 次更新尝试，含一次预期陷阱。宿主负责计段、分桶、计数投影、物理补丁及提交。旧图不会独立判定这些操作是否合法。

## 复验

在本组目录执行，依赖现代 Node.js 和 Python 3.12。原版 VM 的 `VM` 目录应含同版 `hepta/` 与 `hia-vm-sources.sha256`。本次 V8 使用相同的 CommonJS 模块及 SHA-256 适配器，Python 端以隔离进程从固定字节加载函数。下列命令从文件入口复算。运行前先校验清单。

~~~sh
set -eu
umask 077
R=$(mktemp -d)
sha256sum -c predictor_revision.sha256
node predictor_revision_test.cjs > "$R/result.json"
cmp "$R/result.json" predictor_revision_results.json
node predictor_revision_test.cjs --edits > "$R/edits.json"
node predictor_revision_test.cjs --fixtures > "$R/fixtures.json"
node predictor_hia.cjs > "$R/graph.json"
python3 -IB predictor_revision_native.py "$VM" "$R/graph.json" < "$R/fixtures.json" > "$R/native.json"
cmp "$R/native.json" predictor_revision_native.json
~~~

`edits.json` 按完整、向前两条路径存储帧。每帧含代际、关闭序号、历史摘要和若干 `[物理行,物理列,旧值,新值]`，均为零基。独立取得固定主线工作树后，可在其根目录对 `predictor_revision_main.sha256` 使用 `sha256sum -c`。本轮仍缺正式独立窗口、外部世界版本证据、生产所有者和全模型执行验收。
