# 参数场训练：Hepta Runtime、Neuron 与 HIA 证据审查

观察日期：2026-12-14。该文件是并行子任务的源码与运行入口审查，不声称已逐行审计所有仓库、分支或整个产品。审查未修改 HIA 分支或已安装服务。

## 1. 固定源码

| 对象 | 固定 commit | 本次实际审查 |
|---|---|---|
| hepta-private-ci main | c88fb902634ee664a1598649d815648bb00eccfe | 顶层目录、codex-rs 的完整未截断树（11,561 entries，10,357 blobs），Neuro/learning 相关模块接口与以下关键实现 |
| hepta-runtime main | 00a715331133f8ea8e49a521036ddc321ce4363f | 完整未截断树（10,186 entries），AGENTS、README、cloud-compute/router 文档、native ridge/QR 实现 |
| Hepta main | 167e21a84ee86a46d62b0c9ec600eb25cfb42e14 | 完整目录树、README、CURRENT（12/13 current 与历史区分）、12/10 审计 |
| PFT 研究支线 | 6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3 | 12/14 cloud 记录、真实列分片 ridge、HIA Q24 partial/wide/two-host 和独立整数复核 |

主要源码：

- [head_learning_contract.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c88fb902634ee664a1598649d815648bb00eccfe/codex-rs/hepta-neuron/src/head_learning_contract.rs)
- [weight_edit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c88fb902634ee664a1598649d815648bb00eccfe/codex-rs/hepta-neuron/src/weight_edit.rs)
- [cell_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c88fb902634ee664a1598649d815648bb00eccfe/codex-rs/hepta-neuron/src/cell_update.rs)
- [task_head_native.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c88fb902634ee664a1598649d815648bb00eccfe/codex-rs/hepta-neuron/src/task_head_native.rs)
- [weight_ridge.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/00a715331133f8ea8e49a521036ddc321ce4363f/src/mcp/weight_ridge.rs) 与 [weight_ridge_qr.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/00a715331133f8ea8e49a521036ddc321ce4363f/src/mcp/weight_ridge_qr.rs)

## 2. 已实现的训练相关基础

HeadStatisticsV1 在固定 encoder、feature schema、normalization、target units、objective、prior、generation 和 action IDs 下，积累精确 Q48 i128 Gram/RHS。输入为 Q24、单位样本权重，附加 bias=Q24(1)；feature width≤64、action count≤16、总样本≤65,536。合并验证语义一致、样本集合不重叠、显式 action permutation，并保留未正则化统计量，因此可以在全局只加入一次 prior。它已提供分布式线性块求解的数学输入，但原 main 没有把这份精确统计量直接变成已有 CellHeadV1 候选的 solver。

compile_affine_weight_edit_v1 已用两次再正交化的行 QR 求 frozen-feature affine 精确约束的最小范数更新；参数/decoder/target event 有显式绑定，并检查秩、残差和 L2 预算。其范围是 feature≤256、output≤16、constraint≤512。它需要显式 feature/目标约束，不能仅由某个最终 token 推出原全模型权重。

Runtime 的 weight_linear_ridge_plan 已实现 bounded proximal weighted ridge 与 F32 导出。范围为 2,048 rows、64 features、8 outputs。正规方程中的正则项被 binary64 吞没时，未约束路径可走增广 centered Givens QR，保留原 lambda；joint trust-region 路径单独验收。输出只是未绑定候选，没有自动替换 checkpoint。

CellUpdatePortV1/propose_cell_update 验证 immutable dataset、来源 frontier、generation、trainable mask、预算以及候选不授予 effect authority。它是 proposal/owner 接口，具体 learner 仍由调用方提供。task_head_native 实现固定零状态的 nonlinear task head 前向，明确没有 optimizer。continuous_time.rs 管理微秒时钟、ZOH 区间和状态 identity；它本身不是 HCSN numerical kernel。plasticity.rs/temporal_credit/real_time_credit 提供有时间语义的 Q24 可塑性统计和比较器，不能与全层 endpoint inverse solver 混称。

## 3. 研究支线已经完成的实际实验

### 3.1 真实分布式 ridge

[保存结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3/qualification/pft-single-input-20261213/distributed_ridge/RESULTS.zh-CN.md)记录 n=268、d=512、q=46 的固定特征问题。ROG/Mac 分别计算列片 Gram，实际传输 Gram、dual 和恢复权重。分布式相对中央权重差 4.55799123470341e-13，真梯度残差 7.9095744360812e-12；另有独立原始方程重建。该材料属于历史实验，本轮未重新用 Mac 计算。

该成功比纯本机模拟更强，但两机均持完整训练 NPZ，且输入含模型真实 hidden states 与 parent gaps，观测信息强于只有 input/output。原启动 unknown、精确 alpha 的 1 ULP 平台差、Mac 数值 warning 均保留。完整观测跨度 1,853.852 s 含控制/取回/恢复；不形成训练加速或独立运营者证据。

### 3.2 HIA 真实整数计算

[two-host 原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3/qualification/pft-single-input-20261213/hia_q24_native_two_host/RESULTS.zh-CN.md) 已完成同一个 17,952-byte ELF 在 ROG/ai395 的 600 次 partial MAC 与 300 次最终合并，900/900 调用成功。每片256项乘加真实在 HIA机器码中执行，Python负责缓冲区、序列化、哈希和日志。独立审查从冻结fixture重算153,600个整数乘积、600个partial和300个最终值，与原始记录一致。

wide finalizer 避免 left+right+biasQ 的有界 i64 中间溢出，保证数学整体最后一次向零截断；另有2,837正常输入与12越界trap原记录。collector v2.1 修复 case.mkdir 失败后仍可能产生空成功汇总的具体问题，其单项回归未运行模型或HIA。

900次调用 ctypes 时间和5.329122ms；从首次部署上传至最后证据观察794.003s，所记录47次RPC时长和282.367s。两者范围不同，不能构造有效训练速度比，但说明在这些微任务上控制面与证据处理远大于算术。下一研究必须使用常驻worker、批量任务与真实端到端分母。

## 4. HIA 的实际用途

HIA当前适合承担可重复的确定性数据变换、Q24 bounded MAC、归并、校验与具体已支持profile的机器码生产。对参数场训练，最有价值的结合是保持算法和统计目标不变，把经过数学与数值审查的inner kernels转换为同一精确语义的可验证执行单元。HIA的类型/资源/borrow约束与明确产物身份可减少接口和dtype语义漂移。

HIA并不能增加端点观测的信息量，也不能消除参数gauge、非光滑reset或FBSDE识别条件。现有Q24 partial/wide只解决确定域整数内核；n个样本的Gram总和可超i64，因此不能把256项partial可用直接等同于全统计积累已经原生覆盖。全层浮点训练、GPU/NPU kernels、跨目标安装和whole-worker native所有权仍须独立完成。

[CURRENT](https://github.com/TrillionniumFoundation/Hepta/blob/167e21a84ee86a46d62b0c9ec600eb25cfb42e14/docs/CURRENT.md) 的12/13状态已明确 bounded leaf/selfhost pair合并，实际source pair的语言/Core/正式检查与Runtime CI成功；后继ARM/retention候选仍各有独立资格要求。它同时保留Python public admission/worker协议与custody、SQLite事务、Rust MCP/SSH、平台进程/loader的真实职责。不能将12/10报告的所有旧缺口当作仍未修复，也不能把较新局部成功扩成whole-product完成。

## 5. 当前云入口与实际观测

本轮通过HeptaRuntime host_list/effective_config发现7个配置host；实际在5个Linux host做了只读入口存在性探测。只有ROG有 hepta-compute、hepta-colab-account、hepta-kaggle-account。没有访问mac/main执行，也没有改变账户、凭据或provider配置。

ROG当前hepta-compute实际launcher使用v12-colab-live-capacity-6660/bootstrap_fixed.py与既有SDK venv。初始只读evaluate原job **1a274bb6d98-10ced-1935c** succeeded/exit0，31.416s，完整durable输出：三条Kaggle route均ready/submission_ready；三条Colab中一条ready且无runtime，一条有现成runtime需要显式binding并报BOOTSTRAP_OPERATION_FAILED，一条需要用户交互认证。该观察时点尚未分配GPU或运行科学任务。脱敏结果保存在cloud-readiness.json；后续本轮科学执行见第7节，readiness不是静态容量保证。

另一个直接入口的纯读evaluate原job **1a274b988f9-10ced-19329** 返回launch_unknown；原身份status观察找不到远端job目录，精确重试仍reused/未重派。这一未知历史保持，不以新纯读成功覆盖它。

研究支线的既有R1 Kaggle成功collected；R2存在原提交拒绝/恢复记录，R3虽分配T4但submit_local遇DISPATCH_LEDGER_INVALID后原runtime查无，endpoint CPU资格提交429后MAY_HAVE_BEEN_SENT。四个更早科学请求官方resume403。这些旧不确定请求不能通过新key重投来伪造原结果闭合。

## 6. 本轮可操作的最优增量

首要增量是连接已经存在的精确全局HeadStatisticsV1与现有CellHeadV1：全局prior加入一次、mean normalization明确、binary64仅用于提议、Q24已表示参数上的i128原始残差与强凸误差上界独立复核、精确整数delta预算、不可变候选交回原owner。root已在该接口实施，新增研究分支的真实验证见第7节；原main的状态与新增分支保持区分。

矩阵通信成本应单独核算。在p=65（含bias）、q=16时，i128 Gram+RHS固定部分是(65²+65×16)×16=84,240B/worker，另有sample ID集合、schema/目标/encoder绑定与传输开销。其样本去重集合不是常数空间。声称带宽/速度收益必须与同目标的集中求解、梯度训练和实际host延迟比较。

ROG已确认Rust1.96.0（符合main toolchain）、just、git及registry缓存；默认cargo1.100不用于覆盖pin。独立目录/run/user/1000/pft-rust-staging-20261214-v1写/fsync/readback通过，初次剩余约8.19GB。借用旧objects的只读reference创建了新clone。源码安装nextest遇网络重试后，在隔离路径安装了CI同版0.9.111官方发行二进制，核对GitHub release SHA256，再通过owned job取消不再需要的源码安装。未修改旧checkout。

## 7. 本轮新增的实际执行与回收

Native solver 在固定 e5497a989f495fca0994bc7f1a4bfc66bc03dbc6 上运行 `just test -p codex-hepta-neuron`：317 passed、0 skipped、6 binaries。测试计时7.146 s，含编译与runner共15.851 s。增加相关二特征+bias测试后的 e0ae2258d2485bb28199fad9496c095a86987cf2，运行 `just test -p codex-hepta-neuron head_ridge`：8 passed、310 skipped；不能把它改写成318项全部运行。随后 `just fix -p codex-hepta-neuron`、`just fmt --base c88fb902634ee664a1598649d815648bb00eccfe` 均exit0，补丁只有rustfmt改变，root已取回并推送。完整记录见 `rust-validation/VALIDATION.json`。

后继固定39bc0180232acf033cd6ea1ca5d2d5093509c187增加显式encoder-owned feature box输出域分析。仅运行 `just test -p codex-hepta-neuron cell_head_box`：9 passed、318 skipped；之后fix与以c43def49为base的fmt均exit0，未在格式化后重跑测试。完整原始日志和格式补丁见 `box-validation-20261214/VALIDATION.json`。这个域分析不证明真实encoder始终落在声明box内。

首轮新Colab CPU数学任务 request `pft-affine-reward-cpu-20261214-27970-v1` 已完成原身份 `PLANNED → REMOTE_TERMINAL → COLLECTED`。execute 86.635 s，collect 29.808 s，provider终态succeeded、compute_succeeded=true，末事件确认artifacts保留与资源reconciled。第一次execute命令误带CLI不支持的`--json`，argparse在dispatch前以2退出；保留原失败，在同科学request上纠正argv，未创建替代科学request。

云上执行冻结的两个独立worker，外层source100,319B/SHA256 552c5d043fe1c1660a6b400e0b6ee3e6293b72200e437ba956bd5d7bc25fdaab。Colab Python3.13.18、NumPy2.4.6、SciPy1.16.3、mpmath1.3.0。两worker并发子进程，总墙钟8.646 s，均exit0。这是有限数学资格验证，未运行LLM训练，也不是训练加速的分母。

回收83,054B ZIP，SHA256 823e3d9ff2176429623111938ede97f8e3ec77ba21d6a96470301a8b039b6028；对24个内部文件逐一核对byte数与SHA、核对外层source和两worker原字节身份。Affine组得到24目标、96分片配置、792 moment-order、1,584 endpoint-order、1,440局部预测检查，精确端点最大误差0；reward组86 binary64、18高精度、4锐等式、5计划拒绝，声明的全部数值门通过。原作者另外进行了独立readback，未用worker exit0替代数学结果复核。详见 `cloud-round-20261214/ARTIFACT_VERIFICATION.json` 及原始extracted结果。

旧云请求的unknown/403/429仍保留，新的小型CPU成功不代表它们被恢复。新CPU只读evaluate可观察不同account identity hash的Colab与Kaggle入口，但ready会随时间变化，也不独立证明provider数据隔离或多方训练隐私。

## 8. 后续资格的真实回收与尚未闭合项

全局多子步尾界的97题已在原Colab任务计算成功，其中六件artifact按原manifest实际取回且本地再次核bytes/SHA256，包括empty stderr。原科学结果93,100B/SHA256 d5baceb04e8ee96e13c0e9c8b5b9b6bf1adbf10a6bc42793916b3a3803103f31，作者独立readback的19项检查通过。它不是首轮86例的重复分母。原第七件global_tail_check.py要求10,096B/f8b804f5…，首次content mismatch后原路径404，实际失败字节未取得，SDK表示形式的怀疑没有升格为定因。原七件合同仍未COLLECTED；后续原provision官方reconcile返回FIXED_RUNTIME_NOT_FOUND，不能称其仍在运行。相关有限科学证据与生命周期缺口分列于cloud-global-tail-20261214/CURRENT_STATE.zh-CN.md。

耦合可达性资格已独立Colab执行并COLLECTED：6固定问题（4硬可达、2硬不可达、6soft解），12合并顺序包含8个非空双分片与4个空第二分片恒等。原3产物和11ZIP成员全部核验，独立作者复核科学字段一致；不是大模型训练。见cloud-reachability-20261214/。

严格区间参考的原controller曾launch_unknown。保存原job目录不存在、systemd无unit/PID、官方科学request无provider effect三组证据后，原key仍不自动重启。官方retire_unobserved已fence未来原launch且保留历史unknown。恢复同科学request时被其他用户流程的账户锁拒绝；只读定位，没有杀进程、改锁或读cmdline/env。该流程自行结束后，原plan由正规execute标为EXPIRED且仍无provider effect。随后用新鲜evaluate为ready的另一Colab身份建立明确独立fallback，source/protocol原字节不变，实际COLLECTED；3产物、16ZIP成员全部核验。实际7固定算例、40四则Fraction检查及6有理exp检查，9个criteria全部true，gradual-underflow guard通过。原EXPIRED与新fallback的科学成功分开记录，见cloud-interval-20261214/CURRENT_STATE.zh-CN.md及fallback/。

真实ROG→Colab→ROG分片链也已闭合有限资格：两个宿主各生自己384行，只发送统计；最终ROG只接收两份统计且无seed/raw rows。两端反向收包得到同一完整candidate SHA256 a60a6fb871c65f27b35a694d6a1b901801f3e5e5ae472594d4ee6964ae6a3ff5，精确正规残差0/1，7拒绝项均成立，但语义伪造统计仍可通过结构校验并改变解。统计JSON55,634B，三阶段3件artifact封装总146,419B，均不等于总WAN流量。可观察控制span约1816.25秒，Colab控制CLI合计158.97秒，核心计算单列，不能包装为训练加速。见peer-round-20261214/README.zh-CN.md、CONTROL_SPANS.json及三份独立实际阶段审阅。

原生consumer衔接又在固定936a122c9ee85e34fbc6c1125b38578f52d4b198上完成实际ROG资格：cargo build example成功，当前全crate327 passed/0 skipped，3份冻结fixture及25项检查全部通过；零预算与破坏Gram正确拒绝，原consumer6个probe通过、1个宽域probe拒绝。该实验用完整行见证建立HeadStatistics，未声称stats-only import。最初新sparse worktree漏scripts导致just启动失败，未开始测试，原失败完整保留；补检出同commit脚本后继续，未改代码/预算。fix/fmt仅example格式，原编译源316cc7…和后格式源1547f0…明确分列，未fmt后重测。完整证据见native-peer-conformance-20261214/README.zh-CN.md与VALIDATION.json。

以上工作没有修改HIA分支，没有关闭内容hash校验，没有以本地数据填充缺失的云artifact，没有把未知或部分collect改写为成功。后续仍需区分固定特征资格、原生consumer衔接、真实动态模型训练与全参数可辨识性。
