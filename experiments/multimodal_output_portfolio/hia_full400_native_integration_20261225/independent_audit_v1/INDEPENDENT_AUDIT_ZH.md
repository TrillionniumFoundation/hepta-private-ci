# HIA Full400 集成独立只读审计

## 结论与审计范围

这组证据闭合了一个明确而有限的执行链：保留的 HIA 无符号整数 `floor_actor(u8) -> u32` 原生 ELF，实际决定 Emit/A/B 与费用报价；Python 消费实际返回值，再调用原 NumPy 编码器、完整 400 维状态、创新核、QVI 步进和输出头。它没有调用 Rust 浮点执行器，也没有把 400 维 F64 模型编译进 HIA。

首次 stdlib 原件审计通过。64 个松散 Git 文件的 blob、完整母档 65 个 payload、公有 ZIP 64 个 payload、133 个上游闭包 payload、138 个输入与两版执行源码清单全部逐字核对。172 条完整正路径的 348 个 HIA 实际返回、账本和质量汇总可由原件重建。520 个数组、146,424 个 F64 字，在 dtype、shape、C-order 数据字节层面与保留的原 N=1 参考数组完全相同。

存在一项必须保留的来源缺口：v2 的 `GIT_FREEZE_RECEIPT.json` 原封复制 v1，仍指向 v1 的提交和源码清单。本次固定分支历史显示 v2 首次 Git 发布晚于实际执行，不能报告成“v2 先推 Git 后执行”。本地源码冻结记录及执行前后同一清单可以核对；这与 Git 先行发布是不同证据。该缺口不改变已保存数值的逐字一致结果。

本次只读取 ZIP、JSON、NPY、源码和 Git 元数据；没有导入科学模块、加载 ELF、调用 HIA、重新 forward、训练、解码媒体或重跑资格。原件未修改。主核验脚本首次运行 0.462 秒，外层 0.573 秒。

审计固定点：`f2744208ea40a056303bd1c8832b9bad3752b00e`，目录 `experiments/multimodal_output_portfolio/hia_full400_native_integration_20261225`。细节见同包 `RETAINED_AUDIT.json`、`RETAINED_SCALAR_AUDIT.json` 与 `GITHUB_SOURCE_OBSERVATION.json`。

## 1. 执行层分界

| 层 | 实际实现与已验内容 | 证据不支持的扩展 |
|---|---|---|
| HIA 决策核 | 一个保留的 Linux x86-64 ELF；输入 u8，输出 u32；输入编码桶、剩余 horizon、预算类别；实际返回决定动作与完成动作后的余额 | 任意 F64 向量处理、神经编码器、学习到的线性 critic、完整状态树或全语言原生化 |
| 宿主绑定 | 精确 SHA/大小/ELF ABI 检查，同字节复制到 sealed memfd；实际 seals=15；立即绑定 ctypes u8/u32；无替代函数 | 对 Python、ctypes、OS、loader 或全硬件的端到端证明 |
| 状态准入 | 掩码观察字节、generation、余额和完整 400 维状态组成精确公开键；只接受已导出的已知状态 | 对新输入的泛化；完整 400 状态使 HIA actor 自动成为状态依赖策略 |
| 物理模型 | NumPy F64 prepare/initial_state、选择的创新概率核、每段 16 次 q.step、实际 terminal heads | Rust 物理后端、HIA F64 后端、GPU 加速、模型加速 |
| 概率与评价 | 固定两条已知公开 synthetic observation，枚举实际消费的离散桶及创新符号；保存完整路径质量与费用 | 新数据、自然四模态、holdout、随机数发生器质量、全局无限状态最优性 |

非终端 HIA 策略始终为 `(14, 1, 1)/16`，终端强制 Emit。完整状态键用于拒绝未知状态，不把这些状态特征交给 HIA 核产生不同策略。原学习 actor 参数保留，但这次在线路线不调用其 softmax。此处的“native”是整数 ELF；目录名不能被解释为 Rust full400。

该新 profile 使用 cap40：初始化 1、每次 controller/准入 1、选择创新核 1、每个 tick 1、末端两头 2。因此完整路径费用是 `4 + 18N`，N 为 0、1、2；对应 4、22、40。它不能直接替代旧 all8 的 4/21/38，也不能冒充 Tree400/cap39 或另一个 HIA route_quote 的费用合同。ELF 报价仅用于核对完成后的余额，不重复记费。

## 2. 首轮矩阵与保存数组

| 检查 | 原件重建结果 |
|---|---:|
| 每 context 完整消费桶路径 | 86 |
| context 总数 | 2 |
| 正路径总数 | 172 |
| 深度 0 / 1 / 2 | 28 / 112 / 32 |
| 折叠桶后物理路线 | 42 |
| 实际 ELF 返回 | 348 |
| 选择创新核调用 | 176 |
| 实际 QVI tick 调用 | 2,816 |
| 正路径 prepare / initial / heads | 各 172 |
| 决策边界的完整 400 维数组 | 348 |
| 输出头 42 维数组 | 172 |
| 总保存数组 / F64 字数 | 520 / 146,424 |
| 正路径无权重费用 | 3,856 |
| 已付费未知输入拒绝 | 2 |
| 本矩阵合计费用 | 3,858 |
| 条件期望费用 | 209/32 = 6.53125 |
| 最大单路径费用 | 40 |

每个已保存决策边界数组与原 N=1 参考逐字相同，所有输出数组也逐字相同。这不是“所有 2,816 个 tick 的每个中间态都另存并逐字对照”：原件保存的是 348 个决策边界全状态；tick 数由实际调用记录与账本支撑。不能扩大数组覆盖范围。

只用已保存质量与质量权重重建得到：moment = 0.12832875312368433；外部净 CE = 0.5132899809861702；总输出 CE = 0.5165810725529202。与保留的 lookup 参考汇总相同，折叠概率最大误差为 6.938893903907228e-18。该结果验证执行一致性，没有产生新的质量收益。

10 个前置拒绝均为 0 物理费用、0 ELF 调用。另一个未知公开输入在完成初始化后，状态键查找失败：初始化 1 + 准入尝试 1，共 2，余额 38；ELF、创新核、tick 和输出头均未开始。这个失败前缀确实保存。没有把未来未开始的操作收费，也没有把已开始的失败准入免费处理。

完整 v2 外层进程 exit 0、已 reap，科学阶段 3.195 秒，外层 3.452 秒。环境是本地 Linux x86-64、Python 3.12.16、NumPy 2.3.5，记录中的线程环境为空值；不能把它当作固定单线程性能实验。没有申请 Colab/Kaggle。

## 3. 两类首次失败必须分开

| 身份 | 实际首轮状态 | 允许报告的范围 |
|---|---|---|
| 上游 trap 版 floor actor v1 | 评价进程 timed_out，exit124，终态已确认；service 仍记录 unknown；未形成完整域成功报告 | 已有 Core/encoding/lowering 证明仍保留；实际完成调用数未知，不能记为 0 或全域成功；未证明超时原因就是 trap 开销 |
| Full400 集成 v1 | `fcntl.F_SEAL_WRITE` 未导出导致 AttributeError；在 CDLL 加载和任何物理路径之前退出 1 | 0 ELF 调用、0 物理调用、0 保存数组；原失败 stdout/stderr/qualification/terminal 全留存 |
| 上游 sentinel 版 floor actor v2 | 独立新候选、新合同；256 个 u8 输入完整评价 | 本次只读再核 baseline/candidate 各 256 native + 256 VM 记录，全部返回满足独立整数公式；共 512 native 与 512 VM，96 合法码、160 sentinel 拒绝码 |
| Full400 集成 v2 | 新 loader 兼容 revision 后首次172矩阵成功 | 同一 ELF、模型、输入、费用、阈值和矩阵；没有把 v1 首失败改写为成功 |

上游 baseline 与 candidate 的 Core/ELF 相同；原评价 outcome=unchanged、adopted=false、net optimization benefit=false。因此不能从这两份调用计时宣称优化收益。上游 v1 失败及发现过程的累计成本不完整，原件明确记录 unknown，不能把缺失费用补为零。

## 4. v1/v2 loader 修订核验

v2 只增加 Linux x86-64 UAPI 常量适配器，并由 `native_binding.py` 调用：F_ADD_SEALS=1033、F_GET_SEALS=1034、seal 位 1/2/4/8。若 Python 实际导出同名常量，则必须类型与数值一致；仍走真正 fcntl 系统调用，并检查观察到的 seals 恰为 15。不是跳过 seal，也不是换成未验证的 ELF。

`bundle_identity.py`、`case_table.py`、`stage_inputs.py`、INPUT_MANIFEST 和 WORKLOAD 逐字未变。`native_lazy_runtime.py`、`verify_full400.py`、`launch.py` 只有 v1→v2 身份字符串变化。全部输入 138 件一致，模型和实际 ELF 一致。功能改动仅为 `native_binding.py` 与新增 `linux_uapi.py`。

ELF：13,720 B，SHA256 `d9b37062138dd78386e7f3983b18e1a0b6f4a8992ceea401a18d38dc6512ea68`。
Core：`0e91cc915a68fcc5a27675658d8af84ad2e7c5a13c9cba9cf01438072deb2839`。

独立 lowering receipt 的5个命题覆盖 caller 合同非空、模型内存界、SysV 栈/保存寄存器、模型终止、Core 到最终 ELF 的 return/abort/调用者字节对应。其范围是已识别单个 unsigned scalar acyclic final ELF，依赖已声明的 caller/loader/checker/Z3/机器模型假设。这些假设没有在本次得到全栈证明，也没有把并发、信号、硬件故障、任意调用者安全或 NumPy 物理推广进去。

## 5. Git 来源缺口与交付信息

v1 源清单 `9d41e644...`，14 个执行文件；v2 清单 `8a86fc814...`，19 个执行文件，两者逐字核验通过。本地 v2 执行前后 source/input 清单相同，PREEXECUTION_FREEZE 有独立兼容修订授权记录。

但 v2 GIT_FREEZE_RECEIPT 与 v1 完全相同，仍绑定：

- commit `2a93b00d9edb0bf3d3a90e1b7803976e1d548d02`；
- source manifest `9d41e644e3d59f91777abde050b90276221fc4979f2673f5caa42974a2c12427`。

它没有绑定实际执行 v2 的 `8a86fc814bb83cfd71b7989d3a517eb42281aef827a2d23b7b59c748d5c9d56b`。v2 REQUEST 的创建时间为 2026-12-25 16:29:52.397 UTC；固定分支所查 v2 路径首发布 commit 为 `df7ec5bb2fe42ca8075265ffbd4f57035eaafa58`，committer 时间 16:36:47 UTC。因此现有记录支持本地冻结、随后运行、随后 Git 发布，不能称为 Git 先行冻结。保留原 receipt，另附这份审计即可；事后重跑不能修补这次的历史顺序。

`frozen_inputs/native/HIA_BUILD.json` 中有少量构建 argv / process_guard 的绝对 home 路径。它们属于交付隐私与可移植性信息，不是科学阻断。本审计不覆盖原件；如另做匿名 build 摘要，必须列明删改字段，并同时绑定原 build SHA `3f5bc473a9b2fe4ccc865474534cfafeb4bd72f5fe045774ef0df51fd721fe78`。

## 6. 尚未闭合的下一执行边界

目前可以准确报告“真实 HIA scalar actor 已控制并核对 NumPy full400 路径”。下面几项仍需各自新冻结和原件，不能用这172路径代替：

1. 与已资格 Rust Prepared400/Tree400 的实际 owner/carry 连续接线；本组没有调用 Rust。连接时必须明确 cap40 的创新核费用与旧 cap38/cap39 的不同，不能复用错误报价。
2. 状态依赖的已训练策略或 critic；本组是常量 floor 策略与已知状态准入表。15维F64特征、6路评分及完整树不在此 u8 ABI。
3. 新输入与自然媒体；两个 context 已知，未知精确键的行为是已付费拒绝。没有独立 holdout 结果。
4. 更广泛失败持久性；当前明确覆盖10个前置拒绝及1个已付费未知键失败。QVI中途失败、异常FFI返回、进程被终止时的完整前缀并未通过该矩阵逐一验证；未知费用不得当0。
5. 硬件收益；本组费用是抽象单位，FFI纳秒记录不是整模型加速证据。既有独立硬件成本实验应按其自己的模型/语言/host范围引用。

## 7. 原件与可复核入口

完整原档 `hia_full400_native_integration_20261225.zip`：9,333,424 B，SHA256 `e46696a223d6c1717896656e4bca4a7c2021771a812f813af124e65407b6b631`，65 payload + manifest = 66 members。Library file ID 与母档身份见 `EVIDENCE_LOCATOR.json`。

Git 公有 ZIP `HIA_Full400_Public_20261225.zip`：149,949 B，SHA256 `1f278e582d310a4a169f90a1e95b25c7cf819e6a9f8ab70af060925bf7c49fa4`，64 payload + manifest = 65 members。松散 Git 目录正好64文件，较大的 WORKLOAD/完整 qualification 和二进制 ELF 只在 ZIP 内，不能拿松散目录直接核原ZIP清单。

本审计的 stdlib 脚本随包提供；它只读取原件。主 `RETAINED_AUDIT.json` 保存520数组的实际/参考成员名及数据SHA，另有标量全域观察审计、Git路径历史、执行日志和完整审计包清单。无需重执行科学即可复核。
