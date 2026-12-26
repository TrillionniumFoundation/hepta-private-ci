# live8 独立执行协议与验收范围

## 1. 本轮做什么

本轮从已经冻结的 PEN build v4 准备器、锁文件、24 个原 registry archive、原 byte_inputs、原 Owner 和原 compiler profile 出发，在新目录构建唯一 hepta-pen-pair-experiment binary，随后只调用一次 live8。原 183 文件树加 3 个新路径，成为 186 文件、2,036,676 B；三份 Rust 原文保持已独审版本。没有新依赖、默认 feature 改动或旧 Native35 工作区写入。

18 份源码/计划加 SOURCE_FREEZE，共 19 个 native 文件、2339932 B。Root 另行生成并完整保存批准 AUTH；模板 approved=false。材料化仅按 MATERIALIZATION_MAP 进行，output 根保持不存在，由入口 create-only 建立。

文件沿 Library 技能的既有 Git 项目规则保留在本仓库，不复制为另一份独立文件库交付。

## 2. 源、数据与失败证据的依赖顺序

Root 先完成本源审阅/发布与 native 全字节回读，再填 AUTH 的当前完整身份。原 data_run_v1 是已接受 H0，原 compile_run_v3 是已接受 build H0；本轮只读取其原 RESULT/MANIFEST 等来源记录，不执行旧 binary。

原 science_numpy_v1 的 H 1a2b1adfb7d-d253-2e25b 仍是 exit1，原 QUALITY=false 仍是负科学结果。它已经完成固定 teacher/test 数值工作；此次新 prerequisite 只允许作者的独立只读 reconciliation H0、完整原件归档和 Root 接受记录解释 receipt 的可变 samples 尾部，不能把旧 science 改记 H0 或质量通过。

入口固定读取 12 个原件，两遍完整 pin/9 字段 metadata 相同。reconciliation 必须具有 6 个限定 snapshot 用例、8 次 report、38 份原件首末同、13 份来源首末同、完整 runtime 首末同、两个完整 stdout 重建和 40 成员归档身份。Root 必须先完整接受归档；本 H 不再次解压归档或重读全部 38 件，只将实际使用的五份旧 science 原件与已接受 pack 的逐成员 pin 接合。

AUTH 内旧 H1 身份/QUALITY=false 不可修改。新的 reconciliation H、实际 RESULT/MANIFEST/archive pin、Root publication 与本轮 H 结果均不由源码预填通过。所有前提在创建新 output 根和启动 Cargo 前检查。

## 3. 输入可见范围

INFERENCE.json 以原整文件 SHA 固定，只解码 critic_fit 的前两对原始 16-byte 输入。teacher_00.jsonl 以原整文件 SHA 固定，只解码对应最前四行并逐字送给 native。余字节只做整文件身份核验。没有 label、calibration 或 test 输入选择，没有拟合、critic 读取或动作按标签选择。

这四条 teacher 是只读终点比较对象。代码不从 teacher 的 Emitted 状态恢复 session，不把已付费 Emit 改成 Ready。所有八个 portfolio 都从真实新 begin 开始，逐 step 到真实 Ready(4,4)。

## 4. 唯一动作序列与付费状态

每对输入固定 LL、LR、RL、RR 四条路线。每条先交替八次 Refine 建立 (4,4)，再执行 0000、0011、1100、1111 中的固定后缀，分别到 (8,4)、(6,6) 左右、(6,6) 右左、(4,8)，最后 Emit(0)、Emit(1)。共 8 portfolio、16 child begin、96 point、16 paid Emit。

每 route 保存 15 个完整观察，合计 120；全批含 64 次 teacher child 投影和两对 (6,6) 的 8 次交换比较。Ready 与 teacher Emitted 只按同一 child full_pass_limit 和固定 Emit 向量投影；不以共享余额替代私有余额。最后两个输出均真实付费，原 portfolio mode 为 Complete。

原 15 维模型账与新 view/copy/hash/JSON/逐字比较的观察工作分列。原模型账没有覆盖所有机器指令、调度、时钟或 decoder 的物理价格；这些保持 unknown。8808 word / 22844 integer / 4722 gate 是冻结源码的成功路径静态计数，实际仍需返回相同统计才验收。

## 5. 编译、二进制寿命与 Owner

compile 沿原 ci-test/default features/x86_64 target/offline/locked/-j1，唯一 binary build，210 秒上限。首次完整读取 Cargo 选定的实际 executable 时，沿原 target 内 exact1/exact2 名称+inode+完整 metadata 门，独立 create-only 保存 execution_artifacts/inference；该副本必须 nlink1、0755、SHA 相同，原路径和副本两者分别首末核验。后续只执行副本，不依赖 Cargo target 路径在审批间隔的寿命。

live 使用同一个已存在 Owner，60 秒、stdin≤256 KiB、stdout≤4 MiB、stderr≤64 KiB。compile 的 stdin 是空 bytes。worker_checks 只新增有界 bytes stdin 和较小 stderr cap 参数；原 Owner 整字、原 persisted receipt 回读与 closure 门未改。正常需要恰两份已闭合 Owner receipt。

该 helper 在 Owner 返回当次便 JSON 读取原持久 receipt，并比较 returned receipt 的当次字节；历史 OBSERVED 保存的是该独立解析值。不会把后续 Meter samples 的 live list 当旧 receipt 扩展。最终再按原 stdout/stderr/receipt/stdin 全 pin 与 manifest 接合。

## 6. 全输出与真正通过条件

native 正常 stdout 必须为 129 个有界 LF JSON 记录：120 snapshot、8 route、1 batch。入口验证固定顺序/原 inputs/model/teacher pins、真实 Complete/paid mask、原 operation totals 和新观察统计。完整原始 stdout 保留供 Root 独立逐字段复核；RESULT 中保存 snapshot pins、route 完整摘要与 batch，不通过重新计算模型生成替代 stdout。

原 compiler profile 是两次完整只读身份快照，snapshot_executes_compiler=false。build workspace 全 186 源、vendor、config、原 external 输入、实际 Cargo artifact、独立 retained artifact 与 12 原父输入在收尾再次核验。旧 NumPy/Torch 不导入，本轮没有新增浮点模型训练或 exp 验收。

正常原 manifest 恰 12 个成员；加 MANIFEST 自身共 13 文件。机制通过必须同时满足原两 Owner closure、native 完整计数/逐字门、所有首末源/输入/编译环境/产物身份和完整输出回读。Root 另核原 H terminal + 双 EOF。任何单独 RESULT.passed 或源码批准都不能替代该完整链。

## 7. 有限预算及失败

H600 / work540 / final580，MemoryMax8GiB、CPU200，保持原 build profile。全 Reader8GiB/200000 calls，Python writer1GiB，原新目录逻辑磁盘2GiB，retained executable≤16MiB，结果≤6MiB，汇总≤1MiB；正常 evidence 上界 63324160 B <96MiB。精确分项在 WORK_BUDGET.json。

预算区分原 byte_inputs、原 Owner 日志和 Cargo 输出。Compiler 两次快照各2GiB、解包128MiB、metadata/count 帽独立共享原总上限；不能把每个独立最大值同时可行当容量保证。MemoryMax 是请求值，并非已测 RSS；原磁盘回调也不是系统全局 writer 排除或硬反应时限证明。

首错和 cleanup 分别保留。未成功的 Owner 原 stdout/stderr/receipt 仍存在，parser 错误保留完整原字节和已解析前缀。每条 Rust route 返回后才输出并 flush；异步终止不保证尚在 route Vec 中的记录持久，只承诺已 flush 前缀。后期 source/readback/fsync/manifest 错误可使本 H 失败并只留下已有前缀，不覆盖、不自动回滚、不自动重放、不把旧 science 负结果改写。

## 8. 本实验能说明的结论

若 Root 实际验收通过，可说明固定两对 fit 输入、四条固定路线的 live continuation 在真实 paid step/Emit 下成立，所选终点字与旧 teacher 对应观察严格同值，并给出本轮真实费用账。它不证明新策略的质量改善、test 泛化、全部 event/time law 等价、连续随机 completion 模型、完整物理价格或一般递归 NDU 最优。原 λ=1、actor α=1/8、fit512/cal128/test256、三终点菜单和所有逐输出门原字保留。
