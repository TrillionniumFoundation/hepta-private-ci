# 非凹四输出有限全局界：v1r1 数学＋双角色 finite owner

**SOURCE_ONLY；没有运行候选。** 核心是并列 `nonconcave_portfolio_global_v1r1` 的完整九件，MF `2b368f87a46ec4e985e3a6e48e4dfb8596bf628c0b7f199bc3556356b426cfad`。它仅修旧 a07c 的 NG-B01/02，四例和原数值算法不变。源审不是全局 gap 达标、运行成功、云资格或训练改善。

## 两种明确来源、同一数学

`RUN_FINITE.py` 是本地入口；root 先核完整 source ZIP/目录、签独立 ROOT_REVIEW，再用交付中的 argv 生成 canonical shell。它不调用 H 或云 API。root 须保存真实 exec normal、原始工具返回、退出状态、全部 stdout/stderr；程序内部 PID/hostname/时钟不是外部调度证明。

`COLAB_ENTRY.py` 仅适配现有正式 `private-ml-cpu600-as16g-art96m-v1` / `hepta-colab-private-inputs-cpu600-v1`，不注册 profile、不 allocate、不绑定未知 runtime。输入为 SOURCE.zip 与 ROOT_REVIEW.json。代码核平台输入/资源身份、完整冻结源，再运行同一 `RUN_FINITE.main`。账号由 root 在新任务首次 plan 之前明确选择，不自动轮换。

两路线均在两次**顺序、不同 PID** 的 subprocess 中执行 `RUN_ROLE.py --mode producer/reader`。reader 分支只 import `verify_global_saved`，不 import `global_allocator`、不构造平方根。root 的四项事前旗标批准精确机械规则；producer 的完整生命周期/原件/源前后成功后才派生 reader request。此派生不是未来人工观察，不设置 root_actual_admission。

## 完整结果与失败

每例原 2,048 split、Q96、epsilon、目标和最长边规则均保持。另固定每例 35 秒软边界时钟，整个 role 180 work + 30 close / 210 absolute。软截止只在一次完整精化之后检查；此时可返回有合法全局界的 HOLD_DEADLINE。reader 不独立声称已观察该 producer 截止触发。COMPLETE→CAP→DEADLINE 标签顺序严格核验。

每个 JSONL 记录全部保全；逻辑行可以跨 3 MiB 分片。producer 的四例共享工作总写帽 30 MiB，不额外均分成每例7.5 MiB；单例最多可占余下共享额度。若完整四例不能在这些有限资源内完成，异常/关闭路径保存现有原件和失败前缀，不能截记录、少跑某例、补 final 或冒称 HOLD。每个有效记录有原有 8,192-bit 有理数上限；新增 1 MiB 行帽大于固定形状最大记录的保守字节界。

成功 producer 保全四条完整迹、输入、五个原始输入域负例的完整输入与实际拒绝、各例软时钟、source-before/after、request/root review、PROCESS/INDEX/RECEIPT。reader 核完整四迹，再做一个已保存七行构成的 cap-zero 正对照和 16 个注册变异。cap-zero 对照是显式新 metadata fixture，不是第五个主算例或新求解。

每个变异保留：完整基迹的精确 pin、原始 expected input 全文、typed 替换路径、完整替换值 JSON、完整变异后记录 JSON、完整变异迹编码的 SHA/长度以及实际拒绝码。基迹的所有行已完整保留，因此这是可逆保存表示，不是摘要或截断。N01 的 `2048.0` 保留为 JSON 浮点字面量；不能用整数 2048 代替来声称测试了类型混淆。

## 归档与读取

所有 role 原件、source 包/原文、批准原文、完整四条 stdout/stderr、生命周期和机械 gate 都放入一个普通 ZIP_STORED **逻辑流**，顺序写入固定 14 件 `ORIGINALS.part00..13`，每件≤3 MiB，空尾片也实际创建。不是 multi-disk ZIP，没有第三份完整 ZIP 工作文件。manifest 含完整逻辑 SHA/字节、每片 offset/长度/SHA/捕获 token、全部成员 pin/token；完整时逐成员 CRC/EOF/SHA 再核。

`READ_COLLECTION.py` 只核完整收件与 source/角色元数据，不运行数学。新的本地拷贝不能冒认旧 remote inode；原 token 作为保存事实保留。本地 route 还需 root 的实际 exec 原件；Colab route 还需官方 plan/execute/collect、owned runtime 关闭、最终平台 attestation 和完整日志。当前 collector 不代替该外部准入。

普通失败尽力在同一 absolute deadline 内关闭并保存。不可捕获 SIGKILL、断电、磁盘 I/O 故障或硬关闭可能只剩已 fsync 前缀；没有完整 manifest/EOF 的部分绝不标成 full。bootstrap 入门失败不启动 role；平台输入原件和日志由正式协议及 root 保全，不声称尚未生成的工作档已 collect。

## 阅读顺序

先读 core 的完整 patch/REVISION/THEORY；再读 `RUN_ROLE.py` 与 `ng_mutations.py`；随后 `ng_io.py`、`ng_trace.py`、`ng_owner.py`、`RUN_FINITE.py`、`ng_archive.py`。`COLAB_ENTRY.py`/`PREPARE_PRIVATE_INPUTS.py` 是正式云兼容路径，`READ_COLLECTION.py` 只做保存元数据读取。所有根旗标默认 false，所有未来 actual=null。
