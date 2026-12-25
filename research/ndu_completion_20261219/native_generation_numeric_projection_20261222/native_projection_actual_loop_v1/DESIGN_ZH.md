# 新具体 NumericProvider 的完整 Native loop 对照

本包只新增一个测试文件，并给原数值测试父文件附着一个子模块。没有修改 production provider、NDU evaluator、Cell owner、Native owner、App Server loop、CLI、Cargo/BUILD 或任何已有测试正文。实际新代码为 302 行；已有文件一个 hunk +3/−0，总 +305/−0。

## 固定父与使用顺序

正常父为 7e2a6b898b55eaf77a1cf73427f97c5a07122700；必须先具备 runtime_hia 的完整 db41dfbc5db3375c15d9802cc23b32b036724ff8 候选（SOURCE_MANIFEST b56b4dd5c7d9c3aae403a6e712de59f07bdd2045）。新测试直接使用该候选实际类型 NativeProjectionStepProviderV1<NumericCellPort>；没有另造名为 NumericProvider 的替身。

父 native_generation_projection_tests.rs 为 blob 27af54c76c1f79cb5095ccc79b6a6adb7fdfe78b，8465 B；它在裸正常父原本尚不存在，是上述候选新增文件。因此本 attachment patch 必须对该准确候选父应用，不能声称只给裸父加一个模块就已经拥有完整 producer。新测试路径在 db41dfbc 的完整源码清单中 absent，也在正常父 contents 的实际读取返回 404。

与 runtime_hia 已协调：其 continuation 工作只改 hepta-ndu 新输入模块/tests/lib，不碰本包两个 worker-host 测试路径。此测试仍使用原固定 DP profile，不认证新的 continuation 更新。

## 实际调用与断言

测试使用原 CognitiveTestHost、core_test_support::responses 的本地确定 SSE 服务、原独立 Unix FinalUse authorizer，以及 DurableInferenceControl。两个真实请求各返回不同的完整 JSON：

- Refine(1) 返回 first answer / actual first detail；原 validator 把 state 0 推到 state 2，余预算 1。
- Emit 返回 final answer / actual final detail；原完成机制返回 Completed、余预算 0，最终摘要来自第二份真实返回。

新具体 provider 直接传给 run_generation_with_provider，没有包装旧 TestProvider，也不调用测试辅助 final_use() 人工构造 native dispatch。Cell 端口复用已有 NumericCellPort/NativeCellHost，沿同一个原 Cell journal 两次 prepare/dispatch/commit/readback；新测试不新建第二套 owner。

两个阶段分别需要完整候选 head：第一步 abstain/refine0/refine1，第二步 abstain/emit2。测试模型预先提供原固定 profile 的全部五个 head（包括本轨迹不执行的 emit1）。Q/K/V 为零，local head 为正、负或零；原 Encoder 为 128 输入字节/行、32 行、2 输出维度的固定真实 Q24投影。它们是定值测试权重，不是部署权重或训练质量证据。

对每条实际持久化 evidence，本测试独立读取其中完整 query UTF8 bytes，按已知整数权重重建 32×2 Q24 words、mask、坐标，比较整个 980 B HCSQ 输入；不再执行一次 encoder 或 head。对每个 active 行，正 local 的分数为 first_byte×2^15，再按原声明的 ties-even 均值推得 Q24 score；负/零 head 对称得到，乘 256 是 Q32 精确值。原 contribution 和 evaluator 返回的全部本步候选值、资源列均与该独立 oracle 相等。

第二步 query 同时核 state、remaining units、前一步 observation digest、previous output，以及从原 prompt 的 JSON envelope 解析出的 previous_candidate。不能直接在包含转义 JSON 的 prompt 中找未转义原串来冒充这个门。

同一次运行的 provider.work 必须与两个实际完整 query 导出的工作向量全结构相等：恰 2 次 Encoder、2 次 Reader。FinalUse 不得额外 forward。保存的 owner record 必须仍是 Dispatching 且无 turn/output，并与 owner_record_digest 相同；当前 owner record 则有真实完成 observation。冷重开原 journal 后两条 numeric evidence 和最终记录仍相等，本地 SSE 请求数仍为 2。冷读不重新派发模型。

## 有限工作与执行条件

新数值层上界：Encoder 16384 MAC，Reader dot 1280 MAC，attention products 5280；实际值由完整 query 的 active 行数计算。新增 Cell commit 2 次、Native send 2 次。原 Cell 推理/metrics、当前执行镜像 SHA 选择、Unix authority、CLI/App Server 子进程、本地服务、hash/序列化/磁盘开销不包含在这三个算术数中，不能计为免费。

原 runtime_profile 会通过 Linux sha256sum 选取当前 libtest 可执行镜像，原镜像门为不超过 2 GiB；原 Codex executable 解析优先 HEPTA_COGNITIVE_TEST_CODEX_EXE，否则原 runfiles/cargo_bin。其实际文件来源及可用性由 Root 后续验收，不在本包预填。

TEST_PLAN 仅列真实 crate/lib 目标参数，不是新调度器或可直接发出的 H 请求。Root 应沿既有有界串行 Cargo owner，保留 -j1、离线锁文件/default features 与原时间/内存/磁盘门。必须在真实 libtest artifact 的 --list 中看到完整 exact_name 恰一次，再精确执行；零匹配、skip、standalone 镜像或旧 TestProvider 用例均不算通过。

## 当前验证和限制

已对原父全文/pin、新旧完整父文本与一个 hunk 做零模糊正反重构。新测试只作源码和手算核查；没有 import/AST、编译、模型、H、host 或 ref 操作。SOURCE_MAP 给出完整候选父、直接模块链和原 helper pins。

该用例目标是补之前分段覆盖留下的具体接合缺口。即使未来通过，仍只证明确定测试模型/本地 SSE 下这一条 Refine→Emit 轨迹。它不认证默认 CLI 已部署、真实模型权重、音视频生成、NDU 全局 argmax、η=5 entropic 目标或物理总资源费用。现有新 12 / 原 8 测试正文保持原字；本包的新 1 例 actual 仍为 null。
