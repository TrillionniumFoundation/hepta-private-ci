# Interval SSE 实际结果独立只读复核

日期上下文：2026-12-21，America/New_York。

**结论：通过本次保存结果复核，未发现需要修改原数值结果或成本声明的确定问题。** 固定16面包络、原320条程序检查、四个预定面严格余量及实际计量相互一致。本审阅没有运行区间核心、原检查器、模型、求解器或旧下界算法。

本次另外做了字节身份与已保存JSON标量关系核对：764条记录检查全部通过，其中包含完整203文件包、旧输入复用及已保存分数之间的比较。这个764是审阅记录数，不能加到原320条科学程序检查，也不是新增样本或重复实验。

## 1. 固定证据与真实终态

原包位于 main：
`/private/tmp/hepta-p15-interval-sse-d01ae8c518bc-v1/delivery-v1/p15-interval-sse-qualified-v1/`。

| 原件 | bytes | SHA-256 |
|---|---:|---|
| PACKAGE_MANIFEST.json | 89,880 | 0d858a051a160702cbd3004218f53a76d7175b7592e8b834e291c124832d0fb7 |
| RESULTS_20261221_ZH.md | 11,077 | cae83d78dd9dff1c84c625355f1b16a15ccc156e1531b43dfef66c95f7cec438 |
| execution/qualification-v1/RESULT.json | 48,309 | 009b19d3f999469ae882af770b771756da0b306c75ae467b7b737b368f0258ca |
| execution/qualification-v1/checker-output/RESULT.json | 65,484 | aa393d9096ab24f8881d3d7724665a1c3748ff8aaca0df8e6a074c6c90a1e3c0 |
| summary/WIDTH_AND_MARGIN_SUMMARY_V1.json | 30,151 | 24fae1e374495b748c64f91fa154362b32032729f518739d292ffcc24f5c9c21 |

203个regular成员的完整bytes、SHA、Git blob、宿主mode和实际文件集合已核同；不包含任何归档代码执行。

本审阅重新只读查询了两个原ROG job的权威终态，并与包内原记录相同：

- 编译 `1a29f2c55ac-d253-c416`：exit0，无取消、超时、自动重试。
- Q `1a29f2ff89c-d253-c473`：exit0，无取消、超时、自动重试。

编译使用V2源，只有一次rustc；Q绑定该次实际ELF，SHA `571e3cda461821e2c2902055cfe9582c703b9f828c760944373a77820e037913`，只有一次区间核心和一次保存参照检查器。V1只是保留的源码历史，不是一次失败数值事件。

## 2. 16面与四项严格下界突破

已逐面核对保存的lower、upper、prior_SSE、两侧slack及width分数。16面均满足：

\[
0\le L_{\rm interval}\le S_{\rm prior}(\theta)\le U_{\rm interval},
\quad
U_{\rm interval}-L_{\rm interval}={\rm saved\ width}.
\]

这里的S是此前同一实际binary64系数的精确物理SSE。它来自原固定记录，本审阅没有重新点乘2560行或求矩。所有16份实际系数字节摘要与原逐面记录一致，摘要表也与20个逐面/selected原件一致。

区间宽度从约9.51061451815e-12到9.14326392376e-11。16个包络成立不代表16个面都gain可行：Cell4/5/7只有mask3可行，Cell6的mask1/2/3可行。

| Cell | 原预定面 | 保存的旧精确lower − 新interval upper |
|---|---:|---:|
| 4 | 3 | 2.5020898287443665846416297407399445472122672178347 |
| 5 | 3 | 82.399427058345800715079560016352859171227544862111 |
| 6 | 2 | 19.461416852251101600198554425645575117221023674773 |
| 7 | 3 | 15.019191801748722207733393979041258051018243470994 |

四个差值的精确分数均严格正，均为所保存两端之差；最小余量来自Cell4/mask3。选面3/3/2/3及系数摘要与原SELECTION完全相同，selection_repeated=false。本事件没有根据新包络重选候选。

原checker RESULT实际包含320个名称唯一的检查条目，全部ok=true；coverage_gate_reached、post_identity_rechecks_completed均为true，structural_error=null。原320条包括字节、来源关联、浮点环境、维数、包络与选中界等检查，不能把320说成独立统计试验。

## 3. 原生计数与浮点环境范围

以下原字计数在native、checker、控制记录和summary四处完全一致：

| 工作 | 实际值 |
|---|---:|
| 读入原行标量 | 245,760 |
| 已固定系数 | 368 |
| 完成cell / face | 4 / 16 |
| 完成残差行 | 40,960 |
| 点乘乘法 | 942,080 |
| 平方端点乘法 | 81,920 |
| 端点加法 / 减法 | 1,966,080 / 81,920 |
| next_down / next_up | 各2,007,040 |
| 输出端点 | 32 |
| FP环境读取 / 探针 | 10 / 4 |
| zero_crossing_rows | 0 |

这些覆盖4×2560×24原输入字和16×2560条SSE行；作用对象是原23维物理特征与目标，未把QR缩放残差直接当作物理SSE。32端点来自原生保存文件，34个native文件、21个checker文件都保留。

MXCSR起点00001f80、终点00001fa2，改变的是允许的sticky状态；x87控制字均037f。实际10个观测时点与原native记录一致。它们没有证明时点之间不存在外部环境变更；适用范围仍要求冻结单线程、相容IEEE运算与渐进下溢、无内部控制修改。zero_crossing_rows=0也不能扩写为所有区间分支均有本数据动态覆盖。

## 4. 成本口径没有混用

| 原记录范围 | CPU秒 | wall秒 |
|---|---:|---:|
| 区间核心完整子进程 | 0.016992 | 0.0963854711 |
| 保存精确参照checker完整子进程 | 0.046648 | 0.1132636059 |
| parent身份前检 | 0.029035737 | 0.0299665090 |
| parent字节/FP记录检查 | 0.000724084 | 0.0015800649 |
| parent身份后检 | 0.031813603 | 0.0313358649 |
| Q受管理作业，最终控制写入前采样 | 0.197568 | 0.2789481820 |
| 本次rustc完整子进程 | 0.334328 | 0.3860607699 |
| 编译受管理作业，最终控制写入前采样 | 1.064429 | 1.4805743052 |

原生Instant的0.050114275是内层wall；不是CPU。checker内部记录的0.013899554 CPU / 0.034550825 wall也不是包含解释器启动、最终输出等工作的整个checker子进程。

Q parent CPU0.076726657及两个child CPU已包含在作业cgroup口径中；表中子项不能再累加进总项。cgroup CPU从unit创建累计，包含启动开销；最终控制JSON写入在采样之后，原文已准确注明，不把该值写成退出后精确总成本。Q峰值35,930,112 B是cgroup峰值，core13,600 KiB/checker24,652 KiB是各自wait4口径，不相加冒称同步峰值。

旧QR完整精确checker的0.413841 CPU秒已从原保存控制记录读回。该旧检查包含32次full-moment evaluation、16次delta quadratic及驻点/面内误差等资格工作；新0.016992只对应固定候选区间核心。覆盖不同，不能据这两个数宣称同覆盖通用加速比。新0.046648是复用旧精确参照的资格checker成本，也不能混称不依赖旧参照的生产验证成本。本片更没有测得端到端训练、授权、采用或付款成本。

## 5. 旧参照闭包及两项路径缺失观察

当前包的46个输入成员与输入清单身份全匹配；另加该清单自身构成47文件。45个成员又与其实际旧main源逐字相同；剩余一个原路径目前ENOENT：

`.../execution-mirror-scp-v1/f64-shared-qr-execution-v1/qualification-v1/exact-check/RESULT.json`。

当前包保留原件179,090 B / SHA `82fb740272355126325c7e85e27cd01ac3bc01a33f714417ba7039825548b676`，Git blob `7c28eadac78db8e3ed6c2d71b41513b74065c962`。本审阅实际读到的旧QR PACKAGE_MANIFEST和原QR控制回执都固定同一身份。因此不需重造结果或恢复旧目录即可核对保留原件；不声称原临时路径仍可读。

三个旧包manifest中两个可直接读回且身份相同；旧native-CE包的PACKAGE_MANIFEST当前也ENOENT。其两份CE引用数据仍能与实际旧源逐字比较，但本审阅不把缺失的旧CE manifest算成直接核验成功。44条输入关系另经仍可读的两个旧manifest核对。完整缺失路径和原错误保留在SAVED_RECORD_READBACK及READ_OBSERVATIONS中，不能把这些路径观察伪装成原数值失败。

两次早期独立元数据读取分别因上述ENOENT实际exit1；后续只改变可用性记录与核对范围，未重新调用科学程序。最终只读job `1a29f4e1761-d253-c754` exit0，764条记录检查通过。首次工具multi-read因89,880 B manifest超过单文件读取上限而返回INVALID_ARGUMENT，随后按实际大小改为标准库只读；没有修改原包。

## 6. 本次没有授予的新结论

区间结果复用既有rank、面内误差、KKT/可行性、旧lower及来源资格，不替代这些不同命题。原native程序自己也把independent_qualification标为false，后续checker才记录保存参照比较。

既有同模型96次前向、CE0.9382032984669353等证据保持原事件身份，本次新增forward、target、solver、重新选面均为0。既有32样本已曝光，不能成为新的确认集。本审阅也没有重新核全部CE轨迹或取得新硬件形式证明。

当前结论是固定输入、固定候选和声明的浮点环境合同下，保存区间与保存精确结果及成本记录相容。它不是source owner授权、runtime采用、泛化、proof-of-useful-work收益或普遍BP替代资格。原包及全部历史源码、失败观察、publisher均保持未改。
