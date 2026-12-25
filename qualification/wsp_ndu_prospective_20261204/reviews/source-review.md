# v2 前瞻挑战：独立源码与冻结前计划审查

审查者：`/root/chain_audit`。日期：2026-12-04。结论：**PASS_FOR_FREEZE**。

本结论批准的是所列源码与实验定义可以冻结并进入已获授权的有限挑战；它不是挑战结果 PASS，也不表示已经观察到实际一次抽样或 native 执行。审查没有调用模型、native、solver 或 entropy，没有修改作者源码。

## 固定审查身份

工作目录：`/tmp/hepta-v2-prospective-764c`。

Draft plan SHA-256：`74049509cb8bbd91195b3b6adb18a9923aa98b19426e75ea7e60cbc462017c2f`。

| 文件 | SHA-256 |
|---|---|
| `common.py` | `54e29fd72fc610243220b6eafd6d706f1643f41078f299bd9c3cf5db3d438417` |
| `generate.py` | `0f5bd09afd5d092f0b65edb913250c6f9b4d0e79444e403c79bc2a449ea4ff8b` |
| `evaluate.py` | `dedcbde9700ded1f578cc7dbf7ff61011e773e781d935828b085b91fef48bc6d` |
| `run_local.py` | `96dbd5214a1b68c33bb8990a29c383b436394485c81f2a4fe9c8258f35085ee2` |
| `native_run.py` | `520578125597617ae3a78a54368c456998a37b2a3b6081fc75b909215e39e5a3` |
| `remote_bootstrap.py` | `c3731b566e670035fb6ea9f11459d31930d4a2895b2d8ec6b6af00bd0339e2a4` |

全部 23 项最终 draft 输入 bytes/SHA 与当前文件一致（最初草案为 22 项，之后加入已固定的 native launch spec）。解析 bootstrap 的 base64 literal 后，得到的 bytes 与独立审查的 `native_run.py` 完全一致。readback 时 `PLAN.json` 和 `generated/` 尚不存在；审查回执保留了 wall/monotonic 时刻。

回执：`/tmp/hepta-v2-prospective-source-review.json`，SHA-256 `dced6c66ed2a1ff257b81f9d74bf46c156b2f50941196a3e0c281c2aac7dee3f`。

最终 PLAN 可以在不改变这些 source/model/law/input pins、预算、比较项、停止规则的情况下，将状态转换为 `FROZEN_FOR_ONCE_PROSPECTIVE_DRAW` 并绑定本独立 review 身份。最终 PLAN SHA 与真实后续时间链仍需读回。

## 1. 新 native response 的策略来源

`evaluate.py:43–62` 对每份新 response 同时解析 candidate 和 baseline 的六个 F64 score words，按 legal mask 与确定 tie break 重新 argmax。derived-original 策略取自新 response 的 baseline scores，不读取旧两个 world 的动作。三份 response 的 baseline 字段必须相同，original actions 也逐份核对相同。

所有 public/state/graph/law/baseline fields 与 joint rows 对应；state bytes/hash、native index、合法动作、public hash、source identity、candidate/original checkpoint hash、执行 request/response hashes 都被绑定。不接收外部 hidden scores/graphs 的 flag 也必须为 false。

候选模型原样固定为 v2 `ea8b040f…`，对照为 joint `1ef287f2…`、B49 `be7bdcc1…`，original 为 `d64fe724…`。没有训练、选超参或见到结果后修正候选的路径。

## 2. 完整 legal graph 与费用域

`evaluate.py:63–103` 对每个合法 continuation action 按明确的 due 语义枚举无事件或 failure/0/1 后继，再用完整 state key 在新 native rows 中定位；每条源 branch 必须且仅能对应一个预期后继，所有 source branch 都被消费。tick 严格增加，原 states 唯一且从 root 沿全部 legal branches 可达。

每条 native fee 校验为 source state 的 charges 差值；按 exact Fraction 的 nearest/ties-even 转 Q32。每个 native/reference action group 都显式检查概率 lower sum≤1≤upper sum，包括未被四个 policy 选择的动作。

每个 state 从零累计费用出发，对所有 legal continuation fees 作闭包；预声明上限为每 world 8,192 states、100,000 contexts，不使用旧的 442/350 或旧 state indexes。超限是过程失败/INCOMPLETE，不能截断后报告 PASS。

实际输入必须精确有 2 个 world，generation splits 必须为 IID/OOD，最终必须有 4 个 law/world 结果。该计数现在由代码强制，不依赖人读报告发现缺失。

## 3. 两种 law 与数学实现

第一种 law 使用新 native graph 的 normalized probability bands / endpoint bands。第二种使用固定的 row-normalized stored-F64 CTMC transition tables 与 TRAIN-fitted decoder C；每个新 public schedule 的参数输入同一 `Environment`。后者沿用已审查的有向 80 位 Decimal 计算及 F64 outward conversion，不重新拟合 decoder。

utility 在 F64 endpoints 的精确 Fraction 上，以 box∩simplex 顶点枚举作期望包络。费用累计到 terminal，按 `max(-1, payoff-total_fee)` 计算。没有将 additive native cohort quality 当作 NDU verdict，也没有把 clipped utility 改成另一个目标。

差值先直接相减，再利用同 terminal / 同 continuation action 的耦合递归收紧，两者求交。它比较同一环境过程的两个策略，逻辑正确。即使新的状态/历史/fee context 与旧 fixture 不同，也没有依赖旧介入点的分支。

新 `minimal_witness` 是按最小 upper endpoint 选出的保留负 context，名称不表示全局最短或最小状态反例。解释 trace 另记录 certified-negative child 及状态，不参与 PASS/FAIL 判据。

## 4. 判定不会隐藏失败

主要比较是 v2−original、v2−B49、v2−joint；joint−B49 作为诊断保存。每一项保留全成本 contexts、零成本状态、root value/delta，以及全部严格负 contexts。

任一主要 upper bound<0 得到 FAIL。没有严格负但有 lower<0≤upper 得到 INCOMPLETE。只有所有主要 lower bound≥0 才可 PASS。无穷值/非法数据、资源超限、未完成 domain、缺失阶段也不能转换成通过。结构合法但原 native cohort quality 为 false 不导致丢弃 rows 或某个困难 world。

## 5. 抽样冻结与身份链

`generate.py` 先校验 PLAN 的全部输入 pins、冻结状态和 FREEZE plan hash，然后创建 exclusive `generated/`，最后执行一次显式 `os.urandom(32)`。nonce、plan SHA 和预声明 domain-separation prefix 经 SHA-256 映射到 seed base；原 source cohort 的 fit/split offsets 与 sampling 顺序不变。

仅改变 protocol 的 `confirmation_seed_base`，新 world 的 id 增加事前指定 namespace。每 split count=1，使用完整原 cohort，不用旧 world 改名，不通过比较质量筛选 seed。schedule13 与 17,076 项已知历史或两新 world 彼此碰撞时结束，不重抽。

evaluator 复核 SEED bytes→generation hash、32-byte nonce、plan/candidate identity、seed mapping、FREEZE monotonic time<draw time，以及 challenge protocol 只替换 seed。所有输出路径 exclusive 可阻止本路径重复尝试；它不是对其他机器或隐藏副本没有抽样的密码学证明。

需要实际执行后的检查：最终 PLAN/源 pins 与本审查匹配；FREEZE 先于 SEED；完整 generated manifest 与两份新 public bytes 在三个 native 请求之前固定；无第二 nonce/候选修改/额外请求。源码顺序正确不能代替这些实际 receipts 的读回。

已知 512 份历史 schedules 缺失仍必须声明，不能把两个新随机 draw 称为恢复的历史 hidden holdout 或证明全部历史未见。两次 draw 无法建立总体泛化置信保证。

## 6. CPU、内存与优化模式

列举的进程 hard CPU caps 含 preseed 为 55 秒：preseed child 7、generation child 4、evaluation child 26、三个 local supervisors 各 2，以及 native parent 3 + 三个 native children 各 3 = 12。由于工作按阶段串行，cap 可相加，未把仅 parent 的 rusage 冒充整组 CPU。

`run_local.py` 在 child preexec 设置其 RLIMIT_CPU 之后才降低 parent hard limit，避开先前已记录的继承 hard limit 冲突。各阶段 communicate/wait 记录 parent 与 waited-child CPU；45 秒 wall timeout 杀该 child session 的进程组。native 三请求串行，每只 child wall timeout 8 秒，超时 killpg 并 wait，不启动替代模型请求。

generation/evaluation child 的 RLIMIT_AS 为 4 GiB；native parent 已补同样 RLIMIT_AS，native children 继承。这里是 OS 进程地址空间限额；除非 launch cgroup 另有证据，不应把 per-process RLIMIT_AS 描述成整棵进程树 aggregate RSS 的严格 4 GiB 上限。local supervisor 本身只收集少量摘要输出。线程 env 在 import 前设为 1，generation 还记录和核对 threadpool count/affinity。

55 秒是明列工作进程的 cap 总和；代码工程准备、文件运输/工具服务不应隐入该账，也不应把 cap 合计写成实际测得 CPU。最终需要相加各 receipt 的不重复 parent/child 数，并单列工程准备。

`common.py`、生成、评价、local runner 和 native runner 都在其他 imports/effects 之前显式拒绝 `not __debug__`。这通过 AST 只读检查；没有运行会抽 nonce 或调用模型的脚本来测试 guard。

## 7. 审查中已闭合的具体问题

最初版本的 native runner 缺少 RLIMIT_AS、evaluator 缺 seed receipt/mapping 检查、缺显式 two-world/four-domain 守卫、未对 policy 未选择的 legal probability groups 检验 simplex 可行性。上述四项已在所列 SHA 版本中补齐并重新读审。

旧暴露 fixture 的 preseed 运行 PASS 已读回，child CPU 4.314985 秒。该运行对应此前同一数学内核版本；此后的守卫、manifest/seed 核验和解释 witness 修改只作独立代码审查，**没有声称最终 SHA 又通过了一次完整 preseed 执行**。失败的 preexec 工程尝试保持单独记录，未覆盖。

本次没有剩余阻止所定义挑战冻结的源码问题。实际实验结果、冻结顺序和资源测量将在后续 receipts 出现后核对；不能现在预报挑战 PASS。

## 后续冻结与一次抽样的实际读回

作者随后冻结最终 PLAN。本审查再次比较最终 PLAN 与审过的 draft，只有 `status` 和 `independent_source_review` 两个 metadata keys 变化，完整 23 项 input map 与独立 review receipt 完全相同。

- Final PLAN SHA：`cb03233d54502c84203140ff25f172774b523895d0bb0ecacc587f0705517572`。
- FREEZE SHA：`90c2c63276248d106f02327b567bde8e156580a81ad830eb48f4301f200b752d`。
- SEED SHA：`e4317c01a0801f9508e966b8984a6acfa63cf72d55927835a1057cd158cecd49`。
- GENERATION SHA：`4b167e1be8187564a89162076ad0a3cdf1707424ca9f8d378d92e0ee8cd5213d`。

FREEZE 的 monotonic 时刻比唯一记录的 draw 早 15.21531358 秒；nonce 为 32 bytes，预声明 hash→seed 映射精确匹配。generation 为 DRAW_COMPLETE，IID/OOD 新 public hashes 分别是 `f1cda0ba70de17d98e06d165672816ab212e704c5d29de339d83ef27bee5e418`、`12fef777d2102b802405a39017b176c1e4565c9bd046db47773f44f27d84f4ee`，均无已知历史碰撞；numpy/scipy 的两份 OpenBLAS pool 都记录 1 线程。

native launch spec 已固定 `MemoryMax=4 GiB`、`CPUQuota=100%`、nice 10、30 秒工具 timeout；实际 h launch 是否使用该 spec，仍需执行 receipt 核对。完整后续读回在 `/tmp/hepta-v2-prospective-freeze-readback.json`。这一步没有调用模型；尚不审核 native/评价结果，也不认证未知历史或随机源硬件。
