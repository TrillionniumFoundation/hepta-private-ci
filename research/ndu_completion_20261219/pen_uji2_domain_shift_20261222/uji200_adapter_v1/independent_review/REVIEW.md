# UJI200 完整适配器独立静态审阅

## 结论与范围

对最终 DELIVERY_INDEX `1219ee4c83a723a8d9beee1bcef0d0c0e92cd0e9`（16,661 B，SHA256 `dfc7ee3abab2d537a59504b4075d053fd9d3d767e946be0d1a7deaed94dcee46`）限定独审完成。本次实际阅读范围内，未发现新的确定性正常路径阻断；不要求作者修改冻结候选。

这不是 UJI200 执行通过。修正 pair256 parity 的实际成功前件和新 200 对输出仍为空，AUTH 仍 approved=false。本审未执行 Python、AST、候选诊断、Rust、模型、HEADS、risk、fit、exp/log、Cargo、H 或宿主操作；未写 normal ref。允许的计算仅为 Git 原字节/SHA、精确补丁正反复原、JSON/source 身份关联及保存数据的整数计数、payload SHA 关联。

本审完整取回 28 payload、原 index/MF、3 个精确父文件，以及 data-only 的 RESULT/MANIFEST/DATA_RECEIPT/INFERENCE 四个原件：共 37 对象，每遍 638,896 B；末遍完整正文逐件相同。核心 run_uji200.py、pen_uji200_calls.py、pen_uji200_score.py、pen_uji200_inputs.py 全文审读；旧依赖只对本适配器实际调用的 Owner、Reader、Meter、FENV、checkpoint、runtime snapshot、gate 等路径作语义复核，不冒称全仓或旧未调用资格函数再次独审。

## 1. 精确来源、差分与准入

三个 patch 均独立以保存父字节作零模糊正向及反向重构：

| Patch / 目标 | Hunks | 新增 / 删除 |
|---|---:|---:|
| SUPPORT_DELTA / worker_checks.py | 2 | +2 / −2 |
| SUPPORT_DELTA / pen_checks.py | 5 | +6 / −6 |
| ENTRY_DELTA / run_uji200.py | 1 | +343 / −266 |
| CORE_CREATE / pen_uji200_calls.py | 1 | +241 / −0 |
| CORE_CREATE / pen_uji200_score.py | 1 | +145 / −0 |
| CORE_CREATE / pen_uji200_inputs.py | 1 | +174 / −0 |
| 合计 | 11 | +911 / −274 |

三个已有父分别为 `229e7805b9dfa31068c74f8c5165e7ddeb370e4d`、`e381ad5e9cbc7285b7966c44cd1691e1da14219c`、`437bcc48df2b8422248657f7a74e916c8366750a`。后者旧 native 文件并未覆盖；新入口单列。新三个文件从空文件精确创建，反向恢复为空。

17 个 freeze 成员、完整 SOURCE_MAP、18 件 materialization（含 freeze）、plan、AUTH、request 全字节关联相符：14 Python，18 native，249,435 B；28 payload 合计 372,660 B。SOURCE_FREEZE 为 `9308ca81385eee9fce290a5efd49ea956ce22ef0`，2,049 B / `7659a94995a21d2ae02af4e5a383fda542af02db38c0b831ede4e448d273024f`。

run_uji200.py 144–202 的固定根、隔离解释器、完整 flat source 集、原 Reader/Owner pin、AUTH schema/caps、import origin 门与模板接合。旧 byte_inputs 与 owned_command 原字不变。支持差分只把 command cap 10→200、Meter scans 96→512、单次目录/文件上限缩为各 4096，并将 Meter.report 的 samples 改为 JSON 值拷贝；因此后续 sample 不会反向改变已持久化 receipt 的返回对象。

pen_uji200_inputs.py 27–43 对两项实际前件要求完整 publication/H/RESULT/MANIFEST 与明确 H0、双 EOF、terminal/durable/complete、未取消/未超时。45–156 对数据产物和修正 parity 的 schema/原件/Owner/checkpoint 加以校验。旧失败 pair0 不能用作修正 pair256 成功；旧 original_H_exit_code=1、original_quality_passed=false 及 new_quality_gain=null 保留。修正 parity 的生产字段与其父 run_anchor48_parity.py 206–325 的实际写入字段已逐项核对，未见正常键名接线缺口。未把尚未返回的 H0 当事实。

## 2. 原数据、200 行屏障和失败顺序

额外完整读取的 data-only 四个已保存原件来自 Root 给定实际 publication `28a129d5a0540f9bd5a698888d10e77a0f980294`。未读取 LABELS.json、COLLISIONS.json 或 PEN_INVENTORY.json 的全文，也未重新转换或调用模型。

对保存的 INFERENCE 和 DATA_RECEIPT 独立核到：200 对、400 个 raw16、400 个唯一 ordinal、400 个逐 payload SHA 关联；20 位 writer，其中 UJI 5、UPV 15，每位 10 对且两 repetition 各 5 对。原身份记录仅含 geometry/ordinal/payload_sha256/session/source_line，没有 label/character/digit 字段。三个已取安全文件的全 pin 与保存 MANIFEST 完全相同。数据 RESULT 的 11,640/400/10,992 和原 12-case 完成字段符合 consumer schema；这只是既存 data-only 原件兼容性核对。

run_uji200.py 239–257 的统一 read 对三个敏感固定路径设置实际文件读取屏障。calls.run_rows 179–233 固定枚举原序 0..199：每对只启动一次原 Owner，保留五个原命令文件、两名称同 inode baseline 和 ROW；ROW 完整 fsync/readback 后才加入 predictions。200 个 Owner 与 ROW 均完成后，先持久化 PREDICTIONS，再持久化 OUTPUTS_COMPLETE；最后 admit_labels 和入口 295–300 才允许打开三个敏感文件。cleanup 只重读已经访问过的 inputs_before，硬失败后不会绕过屏障补读未知标签文件。

需要准确区分：旧 data RESULT 本来就含 collision_summary 聚合信息，准入在输出前读取并核验该聚合；严格延迟的是上述三个完整文件及评分标签。源码没有把此摘要用于选样、过滤或替换。故本审不把该文件屏障夸大为“执行进程此前从未看过任何 collision 元数据”或绝对信息隔离证明。

首次硬失败在 calls 217–223 保存当前 row/Owner/raw/checkpoint/ROW 的可用前缀，随后直接抛出，剩余项保持 not_started；没有补行、重排、重试或缩小分母。已尝试写入的 ROW 不覆盖；若 ROW 已完整提交但随后严格磁盘 sample 失败，保存 ROW 仍表示当时 native 完成事实，RESULT 行会另记外层失败，整轮不评分。

## 3. 真实 paid baseline、optional fallback 和数值边界

每次 packet 仅传原 raw32、固定模型/HEADS、原 training header data_sha256、固定 phase/deadline、checkpoint 路径，parity=None；UJI ordinal 只参与 I/O 路径/sidecar，不加入模型特征。模型/HEADS/独立 retained ELF 的实际字节与修正 parity 同 epoch 输入及 196 件 workspace 重新核验；不会改训练 header 冒充 UJI 数据身份。

calls.accept 64–177 检查：

- 原 model load、softplus 分支工作及原 15 维 limit/used/remaining/held/child-sum 守恒；实际 2 begin、12 point、2 paid Emit、child [4,8]、Complete/Emitted 及原始输入一致。
- 原两个 argmax 从实际 F32 words 以最低索引 tie 独立求出；right 的 10 个词和类必须保持。
- 新左头的 21 维 reservation 与 load/finite/scale/feature/head 前缀另计，risk 后 11 维为零；不删掉原 paid head 成本。
- 成功新左头必须完整有限 10 行、全部固定加载工作、stop4 与固定预算；可恢复 optional 失败必须是 native 真正返回的 baseline_fallback，保留 optional_error、已发生 reservation/load/head 前缀。未启动 optional 的情况限定为既定 finishing reserve skip；不从缺失或不闭合响应推定 baseline。
- 两个 baseline 名称必须满足原有限 checkpoint 协议、完整原字节 SHA、nlink=2 的相同 inode/stamp、所有 fsync/readback 旗标，并与原 paid 输出、模型身份、raw32、左 sum/last 全量关联。

divided8 43–52 的整数实现按 exponent 分支精确描述 binary32 除 8 的 RNE：正常指数减 3，进入 subnormal 时右移并 ties-to-even，保留符号位，包含负零与 subnormal 向最小 normal 的进位。F64 score 使用原 little-endian 有限词的 Fraction 解码，无新的浮点 exp/log。FENV 使用已资格原 snapshot/envelope，要求同一实际调用线程、RNE、MXCSR RC/FTZ/DAZ/masks 合格与前后控制相同；sticky status 单列。前后采样不是连续控制稳定定理。

## 4. 同 μ gate、writer 报告和 Mode B

score.saved_atoms 20–47 要求原 H1/QUALITY=false 与已经接受的只读 reconciliation 原件，并逐字核两条 exp160 参数、160-bit 分母及既存外包端点、原工作回执。没有新 exp、log、训练、risk 或阈值搜索。

原 gate bf08e33166929c42cb980e983518fd22f1d3eaaa 原字复用。n=200、ε=1/512。对每个共同根顶点 k、每个共同 atom a，差系数为
(511·Σ_i delta[i,a] + 200·delta[k,a]) / 102400。
先合并同 atom 的相关系数，再按系数符号选择上下端点；负数必须反向。max upper < 0 才是全部同 μ 的严格 joint moment 改善；两项错误 support 用同一个实际差行族计算。右输出路径完全一致，因此其 exact support 为零。all-fallback 的每个系数为零，不能误过 strict joint 门。

η=5，moment 在 (0,1]，故声明的 -max_upper/5 是该有限共同根族的保守 CE gain 下界；没有从两次独立最坏 μ 相减，也没有把一般递归非线性 NDU 化为顶点检查。gate 正常 200 vertices、600 coefficient terms、400 error terms；writer 报告 20 组、每组10对，仅描述性，不加后验最坏 writer 门或 IID/泛化结论。

Mode B 的范围明确保留：原有 acquisition/conversion/build 仍是独立已付费阶段；一次真实 baseline 是候选的已付费前缀，不伪造另一份独立 baseline 服务价格。candidate-only persistence/loading/readout 仍收费。原模型的 exp/ln 等工作没有因为 scorer new_exp_calls=0 而消失。物理价格、Mode A 不增成本、一般净成本效用和外部 delivery 均未认证。源码中的“delivered pair”只可按已闭合本地 native 返回理解；delivery_committed 仍为 null。

## 5. Owner、runtime 与预算

原 Owner 的实际 wait、双 EOF、ECHILD、group-absent、原返回码及 cleanup 门完整保留。worker_checks.command 45–110 从保存 receipt 与两流全读校验，返回对象的完整 JSON 必须等于持久 receipt。200 sequential commands 共用 work deadline；没有 200×90 秒的自动扩展。

当前 Python stdlib/Decimal 的 modules、实际映射文件与全文件 pins 在执行前后由原 runtime_snapshot 重新观察。所有业务模块、decimal、encodings.ascii 在 before 前加载，之后要求 whole snapshot 完全相同；不是用旧安装 inventory 当当前数值 epoch。Compiler snapshot 两遍仍要求原 97 objects / 637,943,421 B、原 metadata；只观测不编译。原 196 件 / 2,136,696 B workspace 首末完整重读；原目录不写。

独立整数预算核同：

| 项目 | 固定值 |
|---|---:|
| H / work / final 秒 | 600 / 540 / 580 |
| memory / CPU | 8 GiB / 200% |
| commands / 同时 child | 200 / 1 |
| 每 Owner / native deadline / tail reserve | 90 s / 60,000 ms / 1,000 ms |
| stdout reserve | 200×262,144 = 52,428,800 B |
| reserve 后 controlled read cap | 8,537,505,792 B |
| controlled read calls / write cap | 200,000 / 1 GiB |
| 每对8个逻辑文件上限 | 1,777,664 B |
| 200 对合计 | 355,532,800 B |
| 加全部 global caps | 381,026,304 B |
| evidence cap / 余量 | 536,870,912 / 155,844,608 B |
| 最终文件（含 MF）/ MF成员 / 目录 | 1,607 / 1,606 / 403 |
| root logical disk / scans | 2 GiB / 512 |

15 维及 21 维逐项乘200与计划全量一致。正常路径 200 portfolios、400 child begins、2,400 points、400 原 paid Emit、新头至多200、risk0；400 FENV samples 等单列。原 loader、checkpoint 与额外 parser/Fraction/输出观察都没有列成零成本。原 bio 计量不包括 Owner pipe/native 内部所有物理 I/O；这些有各自有界字段及最终逻辑文件账，报告没有冒称统一物理字节计数。

10秒 cadence 是同 Meter 完整 sample 完成后的抽样阈值，另有每对完成和最终严格扫描；不是硬实时连续峰值。最多512份 sample 的深拷贝回执及200份最多1MiB receipt 有限。固定上限不证明所有200次一定在540秒完成，也不保证40秒收尾足够；超时或尾部未闭合仍是失败，不扩帽。

## 6. 最终错误、不可变输出及实际前件

main 306–358 保留首个 phase error；首末 source/visited input/compiler/workspace/checkpoint/runtime 失败独立追加 cleanup，不能抹掉原错误。runtime不相同、partial output、Owner不闭合均不通过。最后 output_inventory 只接受固定名字、私有普通文件/原两硬链接例外、空 tmp 和有限目录；不删除、清理、重建失败产物。

362–400 先写/readback RESULT，再完整重读所有原始输出并比较前一次集合/pin/metadata，成功时必须精确1,606成员，再写/readback MF并检查 bio.CLEANUP。晚期 write/fsync/readback/manifest/close 异常走403–409，打印 late_error 并 exit1；不会回滚或改写已经持久化的旧 RESULT。因而一个先写出的 RESULT.passed=true 不能单独证明整轮成功：必须与实际 H终态/完整双EOF、末端 summary、MF及全原始流一起验收。源码和合同已明确这一边界。

独审没有填 corrected parity 的实际成功槽；也没有把旧 data-only H0 升格为 UJI 质量通过。完成机制可以返回 H0 且 quality_passed=false，此负结果必须保留；finite_empirical_B_acceptance、外部交付、物理价格和泛化仍为空，由实际结果及 Root 独立验收决定。

## 7. 交付证据

READS.json 保存37个源/依赖/保存数据对象的首末全 pin 与正文相等事实；STATIC.json 保存六目标11hunk精确重构、23组 metadata/预算关联和保存数据400 payload 关联。两者均为本独审独立产生，不沿用作者 STATIC_CHECKS 的 passed 字段作证明。报告不附候选替代 patch，因为限定范围未发现需要改冻结源的确定阻断。
