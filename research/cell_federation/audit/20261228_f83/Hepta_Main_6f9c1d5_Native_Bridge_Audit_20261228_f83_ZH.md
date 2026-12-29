# main 2182140 → 6f9c1d5：native event bridge 最后只读增量审阅

## 结论

这三次提交真实补上了“完整 HCSN hidden/ACT 参数 → 有来源的 Q24 稠密投影 → 实际 Rust shared-encoder/CellHead 消费”的有限数值桥接。原件支持一次新 tiny 七事件前向、一次 Rust 资格程序的 45/45 检查和 16 行实际投影。0.1B 是旧保存数据回放；没有新的 0.1B body 执行，也没有借此取得生产调用、状态来源或奖励权限。

本次静态审阅未发现会推翻这次保存结果的数学/运输矛盾；但发现两处需要在复用执行器前修复的具体缺口：Python outer 用可被优化移除的 assert 承担准入与终态判定，Rust fixture 读取只有读前大小检查而没有实际有界读。另有一个缓存语义必须限定在同一保留 cache 内，不能扩大为跨 owner 的冲突排除。以下说明与已保存的通过结果分开记录；没有重跑任何控制。

## 1. 固定范围与完整性

仓库 TrillionniumFoundation/hepta-private-ci。基线 2182140cc7345f7901e5e6541736449bcb6163ce，被审 head 6f9c1d5adba582098378573a56cee66a112c15ec。compare 返回 ahead_by=3、behind_by=0、total_commits=3，共 84 文件；too_large 字段为 null，不能把它表述为显式 false。

我另外读取根及逐层目录 tree；所有返回均明确 truncated=false。两个末级递归 tree 分别包含 10 个工具 blob、73 个研究 blob；与唯一修改的 .github/blob-size-allowlist.txt 合起来恰好等于 compare 的全部 84 个文件。各层原始响应、tree SHA、完整路径与 blob 清单保存在 TREES.json/COMPARE.json/READSET.json。

工具目录的 10 个文件（含 rust/justfile，不漏计）全部逐文读取。研究目录中读取完整结果、原执行脚本、before/after、stdout 全 45 检查与 16 行、producer、构建失败/成功、job 状态、来源清单、独立复核源码及保存报告。另完整解析六份 frame/projection JSON 和 adoption transition。实际读回对象及精确 Git blob、UTF-8 字节数和独立 SHA256 见 READSET.json，原字节见 originals/。

本轮只做 Git/工具读回、静态审阅和字节/JSON 一致性封存；新增模型、Cell、native、训练、测试、编译均为 0。没有执行原 verify_native_collection.py、review_saved_math.py 或资格程序。Git 中原 COLLECTION_VERIFICATION 的 25 项、SAVED_MATH_REVIEW 的 30 项是先前保存结果，不充作本轮新实验。

## 2. 实际闭合了什么

produce.py 使用既有 session_v2.LocalSession 和真实 Torch 模型，tiny 宽度64。固定七个输入按前3/后4分段：generation7、cursor3 时准备/采用已有 ACT 编辑，再真实执行4个后续事件，保存完整 hidden、Float32 原始 bit words、输入、前后状态摘要以及模型/数值 profile。额外一次旧 ACT 的 Torch linear 作用于这次新后缀 hidden；不是再次 body 前向。它没有新求解这个 ACT 候选。

0.1B 宽度1024路径从旧基线/后缀/patch/REPORT 读出保存内容。本轮 large_body_forward_events=0。原0.5B/1B超1024宽度不在这个原生投影上限内；代码不通过截取前1024维伪装完整接通。

Rust wire 独立接受 raw frame/projection pins，再检查 schema、generation/cursor/shape、checkpoint/source/profile/session、输入/hidden/权重有限范围。Float32 精确提升到 f64 后做 Q24 ties-even；实际 PinnedQ24ProjectionV1 用完整 dense matrix、checked i128 整体点积及一次 ties-even，然后加 bias。每行调用真正的 SharedEncoderOwnerV1::encode_for_cells，为两个 CellHead 共享同一 Arc，分别回声/取负；旧 head generation 在计算前拒绝。不是在 Python 重算两矩阵后称原生。

16 行来自两个 case × 两份 ACT 投影 × 四行。32 次成功的 CellHead 评估是这些行各两个 fixture 头。45 检查由 ties-even、行输出、负例和旧/新 identity 比较组成，不等于完整 workspace 测试。just test 的定义是 cargo run --offline --locked 启动资格二进制，而不是 cargo test 全套门禁。

## 3. 原始执行与成本

原 native job 1a2bed99b15-49c7-db3d，保存的实际 command script 与 NATIVE_EXECUTION_SCRIPT.py 逐字相同。原状态 succeeded/exit0；EXECUTION 的 native_qualification_attempts=1，returncode=0，native_report_passed=true，45检查全部true、16行齐全。173个 before/after source entries 完全一致。

来源口径是165个原 crate source + 一个明确生成的三crate workspace Cargo.toml + 七个新 Rust crate 文件。独立 capsule 不是生产 workspace；不能把这个构建说成最新整仓通过。当前读取的五个核心原生 API 与既有 capsule/执行 source 的 SHA 关系另在 RECEIPT.json 核验。原 SOURCE_AUDIT 自己的基线和搜索范围保持原样；本审阅不声称重新审完其6971个Rust文件。

保存数值最大误差：tiny 1.1920928955078125e-7，旧0.1B回放 4.172325134277344e-7，均小于登记的2e-4。这是有限样本 Float32/Q24 对照，不是所有输入的统一误差定理。

| 项目 | 保存原件口径 |
|---|---|
| 新 tiny body | 7 events；1 checkpoint；2 patch validations；1 snapshot write |
| 额外旧 ACT head | 1 次 Torch linear；不是 body |
| 0.1B body | 本次0；只读旧保存数据 |
| tiny producer | wall3.419746216s，CPU3.370007365s，peak313180KiB；不含导入启动 |
| 原离线构建失败 | 0.04574926197528839s，missing block-buffer；原stderr保留 |
| 同锁依赖下载/构建 | 56.401495674s；含缓存/依赖等待，不是推理耗时 |
| 一次 native just/cargo 资格 | 0.1358182628173381s；外层含身份检查0.23695403803139925s |
| native 子进程累计资源 | user0.045796s、system0.014302s、peak51456KiB；是 just/cargo 链口径 |

原始 fmt、lock、失败构建与后续构建均保留，不能只留下成功耗时。此处不是与 B01 相同的 exact-owned-PID 成本采集器，也不证明训练加速。

## 4. 两个具体加固缺口

### R1：outer 的 fail-closed 判定依赖 assert

NATIVE_EXECUTION_SCRIPT.py 的 source_snapshot 在第37、40、44–46行用 assert 验源码、输入和二进制，第87行用 assert 验 returncode及native_report_passed，随后第88行无条件设status=passed。脚本未拒绝 sys.flags.optimize!=0，也未记录实际 optimize 值；第67行复制宿主环境。Python -O 或 PYTHONOPTIMIZE 会移除这些 assert：源码/fixture不一致可能继续，native 返回失败 JSON 时也可能被 outer 标成passed。

这是从实际源码直接得出的后续复用缺口，没有为此执行新负例。保存的本次 stdout 自己 passed=true，exit0且源码前后相同，所以不能据此改称本次失败，也不能猜本次启用了优化。下一版应使用明确 raise/返回失败的不可移除检查，或先拒绝优化解释器并保存实际值；保留原版和原终态。

### R2：Rust 文件读取没有真正的字节上界

rust/qualify.rs bytes() 第38–51行先 symlink_metadata 检查普通文件/长度，再 std::fs::read(path)。同一路径在两次操作间增大或被替换时，后一次读取/分配可超预期上界；其后 raw pin 或 decoder 拒绝不能收回已发生的无界分配。父目录的路径变化也没有描述符身份护栏。

这是 mutable/untrusted fixture 目录的资源/读取保证缺口。当前保存的固定文件、digest和结果没有显示发生了该情况。未来复用应以同一已打开描述符执行最多limit+1字节读取，并在需要时校验身份/最终长度；本审阅不改源、不模拟攻击、不重跑资格。

## 5. 缓存、来源与权限边界

EventStemDriver::new 每次创建一个新的 SharedFeatureCacheV2；资格程序每行新建 driver/owner。因此因果 input digest 不含 hidden/after-state 的设计，确实避免把输出变化算成新输入，但其冲突拒绝只对同一个仍保留条目的 cache 生效。两个新 driver 的空 cache 不会相互发现同 input identity 的不同输出。原独立报告关于不能逃避 cache identity clash 的说法应补上这个条件，不能扩大为全局、防重放或跨 owner 防作假结论。

实际 Borrowed buffer 使用 DENY_ALL。演示 access 的 now_ms=10、authority_epoch=1、principal/scope 及 revoked/expiry 负例是 fixture 供应的上下文；driver 保存固定 now_ms。它没有安装认证来源登记、实时撤销、真实设备证明、use-through-completion lease、生产 owner 或最终使用时授权。已有核心 API 注释也明确要求上层承担这些职责。两个数值 CellHead 可产生非abstain fixture输出，不等于获得 serving grant、可信奖励或 utility。

allowlist 相对基线仅增加15行（14非空、其中6个精确文件路径及注释/空白），没有删除和通配符放宽。包括既有档案路径及本次 ROG_ORIGINALS.zip；不改变任何执行权限/阈值。

## 6. 与本轮 B01 严格分账

| 维度 | 此次 main native event bridge | 本轮隔离 B01 ridge feedback bridge |
|---|---|---|
| 输入/算子 | HCSN full hidden + ACT；宽64新执行、宽1024旧数据 | HMCELL3 hardtanh Memory 与既有4Cell反馈owner |
| 新训练求解 | 此桥接不新增solve，消费既有ACT patch | 真实1次ridge propose，返回实际候选[4092,2] |
| 新执行计数 | tiny7 body + 额外旧ACT linear1；Rust16投影行/32成功head | 26 API、6显式预测、1solve、5Rust PID、4host pairs |
| 状态采用 | Python LocalSession gen7→8；Rust逐行消费pin | 同一owner原Snapshot CAS，k0采用，k1真实使用候选 |
| 两者共同限制 | synthetic有限数值证据，不能推出生产授权/语义收益 | synthetic有限机械闭环，不能推出基金模型训练或奖励 |

B01 的权重/维度/时钟证据不能借给本次 main；本次45检查也不能加到B01 API预算。B01原件不重放。其证据ZIP SHA74f03abbbc814d534cb9525650374f4e3f40a69e63e61832691629328329acc7，metadata提交f3f871e523c4ec8d32110dd09a7cf3422c44fbe5，仅作相邻任务来源引用。

## 7. 本审阅的可复核边界

我独立读取当前 Git 的工具源码、关键原API及上述保存结果，核对读取对象的 Git blob和SHA256、非截断 tree/84路径、来源清单内部关系、fixture pins和保存输出一致性。原 ROG 二进制31,083,608B的SHA由原BUILD/EXECUTION/ARCHIVE相互绑定；它未复制进Git，本审阅没有从ROG重取该二进制。ROG_ORIGINALS.zip 的208成员逐项核验由原COLLECTION_VERIFICATION记录；本审阅读取其完整manifest与报告，但没有下载ZIP再逐成员复核，不把其25项充作我的新验证。

最终可采纳的结论是有限 source-bound native consumption 已有真实原件。R1、R2须作为后续执行器修订事项保留，R3须收窄文字。没有依据把这批增量标为全量生产接通，也没有依据抹去其已完成的有限数值结果。

## 8. 本次独立冻结的十份工具源

| 相对工具目录路径 | 字节 | SHA256 |
|---|---:|---|
| PROTOCOL.json | 4686 | 898e2b2536e719e4206ba68a8508e509175b7983da6fcf681ceae5733c5b6c85 |
| README.md | 4699 | 1a4b345bcb8d4c0fdb1928a004f33db9d476427a344bc12b0e3b34742a3f95b6 |
| produce.py | 9110 | fc22e69820857caf3d73ef07c13fe67e421711fb943d56256fe88f09f91183cb |
| rust/Cargo.lock | 5331 | 59d73497ba185fa4a38ce970fbbeb5812d5827ab8382008eab90122a80cd51ec |
| rust/Cargo.toml | 490 | d060ea76f4c01cbcdb95fd170746027bb2bf9ae41613bdc963bf019578a5d798 |
| rust/consumer.rs | 7466 | 74f953b470dbaa4d278cd063aef3f2edb22f257865ba5bd533af25b1e9d4d9e5 |
| rust/justfile | 196 | 9a12956e22ecc8bb024b7426fbe337253bd7595553a4cac7503d6a5a50d0dba8 |
| rust/lib.rs | 8240 | b0ade5263e79ec2ac0b171a16bd7d6c5bb311dd82211db6932a4d34e92ad233e |
| rust/qualify.rs | 13133 | 94f8bd10d58c443b1c4dd9b7bc3d0fe07856314956f09c7e899f8d1700f7976b |
| rust/wire.rs | 5506 | 3be00976432c0ee576d293a2252ba6a5f7e5035a0b00cc0ff6f9953fb698f728 |
