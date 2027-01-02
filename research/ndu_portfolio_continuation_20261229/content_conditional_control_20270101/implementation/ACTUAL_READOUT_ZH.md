# R4：真实内容、经验响应与持久 owner 的实际接线结果

## 1. 结论与不能扩大解释的边界

固定 R4 源码完成了一次有界实际资格：两项正常请求与一项独立进程崩溃恢复，均经过真实 `JointForward`、四成员 `JointOwner`、预算、输出 outbox 和重放。四成员是 controller、decision、image、video；实际神经输出只有图像和视频两种模态。共生成 156,864 B，执行 30 次神经根调用；没有训练、未来 target 访问、terminal 评分或 native 调用。实际完整资格通过，但本轮没有测量质量优势。原始依据是证据包中的 `results/QUALIFICATION.json`、三个 `RESULT.json` 及 `SUPERVISION.json`。

必须同时保留三项限制：

1. `bear` 与 `blackswan` 的合法 past 字节及数值特征不同，但都属于 **cell 0**。前者训练 capture 被自排除，支持集为 10；后者是 validation capture，支持集为 11。观测到的经验价值差异来自此支持集变化，不能说已经验证跨 cell 内容响应。全部路径都选择 `image1_video4`，没有动作变化、生成后条件律更新或质量收益证据。
2. 崩溃发生在 **slot 0 已提交、尚无输出字节** 时。它验证模型状态提交后由新进程恢复并继续生成，不覆盖已输出图像或视频后的崩溃恢复。
3. 崩溃路径保存了四次原始读取的字节、计数、身份及预测器耗时，但退出前没有持久化两次 paid past 读取的逐次耗时。该两项耗时未知；整体运行时包含其工作，不能以零补齐。

## 2. 固定身份、实际环境和执行上限

R4 `SOURCE_FREEZE.json` SHA256 为 `10b06c7bb48167d704bc54c218fcab846c08e8ccc92df3a512c4fe9d3737224f`，绑定 113 源文件、801,431 B。17 个输入总计 859,559 B；原位输入、只读复制输入与源码在运行前后逐文件相等。旧 native 的三个已知位置缺失，因此本轮使用明确新身份的 Decimal reference backend，不继承原 native 的区间、成本或数值资格。

实际环境为 Python 3.12.3、Torch 2.9.1+cpu、NumPy 2.3.5；1 CPU、线程 1/1、进程 AS 16 GiB。运行时核实整组 `memory.max=2147483648`、`cpu.max=100000 100000`，当前 PID 属于该组。科学入口上限 240 s，整树监督上限 300 s；没有自动重试。监督科学时长 18.06689139798982 s，外层运行时长 18.125363829007256 s。subreaper 确认 ECHILD、无遗留后代后才收集证据。唯一科学进程完成 exit 0；内部故意崩溃子进程 exit 77，恢复子进程 exit 0。依据为 `RUN_RECEIPT.json`、`SUPERVISION.json` 和 `results/QUALIFICATION.json`。

## 3. 两请求的实际响应及选择

| 路径 | capture | cell | 支持数 | last_rgb_sum | temporal_abs_sum | 所选计划 |
|---|---|---:|---:|---:|---:|---|
| normal_0 | bear | 0 | 10 | 274621 | 15674 | image1_video4 |
| normal_1 | blackswan | 0 | 11 | 267603 | 30465 | image1_video4 |
| recovery | bear | 0 | 10 | 274621 | 15674 | image1_video4 |

| 路径 | 所选 generation 点值（显示截短） | 含 setup 外层的点值（显示截短） |
|---|---:|---:|
| normal_0 | -0.019740219739277022924682126555 | -0.019483785317610913243827326090 |
| normal_1 | -0.019629455895004664793337811180 | -0.019375182971157210595614339515 |
| recovery | 与 normal_0 完全相同 | 与 normal_0 完全相同 |

各路径十个计划的完整 Decimal 字符串、F64 转换及所选键保留在原始 `PAID_VALUE.json` 和 `INDEPENDENT_READBACK.json`。选择遵守有限目录的 F64 点值最大化及目录顺序并列规则；这不是实数全局最优证书，也不证明经验 bank 的条件校准。恢复保持原 law、task、model、语义前史及已付费前缀；实际四成员 epoch 各加一，执行使用新 frontier。见 `RESTORE_GATE.json` 和两个恢复 ENTRY 回执。

本轮每个请求 90 位 Decimal、每根 280 次二分；每根计入 2 次括区检查、280 次二分及 1 次末残差。十个计划八槽共 80 根，所选值再付一根共同 setup 外层：

`setup_fee = 1,000,000 + 81 × 283 + 3 × 100,000 = 1,322,923 ticks`。

最后一根计算 `H⁻¹(V_generation − setup_fee / 10¹⁰)`，其自身费用预先包含在上述固定 81 根中。两个表列处于不同递推层，不能把其数值直接相减解释为新增质量收益。三次预测共 243 根、68,769 次残差评价。独立读出只在 110 位精度重算这 243 个已封存根的残差，没有新增求根或模型调用；最大残差 `1.03248530885612097534982751E-84`。残差小不能替代条件律校准、严格区间或策略最优性证明。

## 4. 实际费用、读取和生成

每条完整路径的八槽 generation ticks 为 `[14975520,5331680,3662720,3616640,3662720,3616640,3662720,3916640]`，总计 42,445,280；加 setup 为 43,768,203。最后一槽含 300,000 cleanup/close ticks。每条路径实际 24 个 owner operations、2,506,240 dense MAC、476 block events、10 次神经根调用及 52,288 B 新输出。三路径总计 7,518,720 MAC、1,428 events、30 次神经根调用与 156,864 B。声明 ticks 不是实际硬件全成本；dense MAC 也不含全部标量、IO 与 SQLite 工作。

每条完整路径先两次读取 past：初次 query 和预测后 freshness 检查；随后 image 初始化读取一次 image，video 初始化再读取一次 past，共四次原始读取。normal_0 两次 paid 读取分别为 0.005265871994197369 s 与 0.004961803992046043 s；normal_1 为 0.007199465995654464 s 与 0.004700135003076866 s。三次预测器 host 时长分别为 3.656102683991776、2.4195995280024363、2.4283207100088475 s。恢复子进程没有重新读取原始输入、bank 或重算预测。崩溃路径丢失的两次 paid 读取耗时仍保留为未知。

每条路径 outbox 是一张 28×28 图像（3,136 B）和四张 3×32×32 视频帧（各 12,288 B），均为 little-endian float32。图像的目标数据 frame 3 在生成 slot 1 输出；视频目标数据 frame 4–7 分别在生成 slot 1、3、5、7 输出。数据 frame 编号与八槽生成时钟不同。normal_0 与 recovery 的执行侧完整输出 SHA 为 `ec927bf198b674e04e4c1c38222a4efbc1aacef7f201b3fa26922efae0a88293`；normal_1 为 `a26af3d8645ebd2cb8003efebdabc72c63dbb22184c2083b2e51e492ee559cd4`。

输出和重放的私有二进制原件留在实际执行端。上述 SHA 由冻结的实际执行及收集代码产生；本地读出核对公共原件中的输出记录、重放记录和私有文件 manifest，**没有回收或重新散列未包含在公共包内的 `outputs.bin`**。本地确实重新核验的是公共 ZIP、61 个公共成员及其 SHA。两次 outbox 重放不新增模型调用或预算；本地 ack 依次 true/false，外部投递确认仍为 false。不能把本地 ack 当成外部已收到媒体。

## 5. 恢复与独立核验范围

恢复前缀真实执行 2 次神经根调用、983,552 MAC、284 events；恢复后缀 8 次、1,522,688 MAC、192 events，合计与正常 bear 相等。恢复核对所选价值、四成员语义状态、remaining budget、operations、逐槽费用及输出；纯防重放 epoch 通过真实 restore receipt 映射，控制器审计含实际时间，因此不要求整份 controller payload 字节相同。旧 epoch 的实际 admission 与响应均被拒且 ledger 不变。两正常请求各运行 18 个纯合同负例，包括元数据自洽但改变 profile 的拒绝；没有新增模型或根调用。

复核脚本 `audit/readback_actual.py` 检查上述源/输入前后身份、全目录响应、81 根结构、setup、自洽残差、费用/operations、四成员恢复和 outbox 记录。脚本实际读出通过，结果在 `INDEPENDENT_READBACK.json`。这些是有限资格的具体证据；尚未闭合跨 cell 决策改变、生成后合法新信息更新、已输出后的 crash、自然语义质量、音频/文本及产品普通任务自动采用。

## 6. 原始证据使用方法

`ACTUAL_PUBLIC_EVIDENCE.zip` 是远端 `PUBLIC_REVIEW.zip` 原字节，仅改发布文件名：182,420 B，SHA256 `75bb54c5671596e44da8b599f40837c00a0d7cee3bf3c3b10417650ae9bce44c`。`PUBLIC_EVIDENCE_MANIFEST.json` 也是原件：9,615 B，SHA256 `9f79359708b58b766819ee01e76372777b188dbeebbececd491f16716a95a294`。包内 61 个公共原件共 961,437 B，全部 member SHA 与 ZIP CRC 已核验；未包含私有 tensor、原始媒体、SQLite 或私有绝对路径。请解包到独立目录，再使用 `audit/readback_actual.py --originals <解包根> --output <新读出文件>`。脚本不运行模型、逆求根或远端任务。
