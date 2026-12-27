# 三处已保存冲突的全部合法动作回退：执行前合同

状态：SOURCE_ONLY。准备阶段仅复制并核对原字、解析来源元数据和做 AST 检查；没有导入或调用科学模块，没有 Fraction 值运算、Gamma、Actor、DP、训练、HIA 或新子进程。唯一实际请求仍须根节点审阅与准入。

## 固定问题与来源

新科学 key 为 `wsp601614-three-conflict-all-legal-envelope-20261220-v1`。保留原已完成 lazy 扫描，不覆盖其输入、输出、claim 或负结果。只处理原 case ordinal 84 / exposed128_iid_35 / state 124，以及 ordinal 102 / exposed128_iid_53 / states 42、61。两个世界分别 572、516 状态，共 1088 行。

原 `bind_saved177.py`、`lazy_runtime.py`、`lazy_pages.py` 逐字复用。原 binder 仍完整核 177 世界、76984 状态的 1239 件压缩输入，共 4400322 B，以及原 R3/e6 的完成终态、源分组、两条 common laws 和模型来源。它只返回保存字节，不运行原 Actor 或 DP。本任务仅解码指定两个 world、八份保存值 JSON，以及读取对应四条 action 字节轴；其余原输入只做完整来源和字节核验。

新 `bind_lazy_parent.py` 进一步绑定真实原 local PROCESS_RECEIPT、ENTRY_RESULT、RESULT、OUTPUT_INDEX、冻结 protocol/envelope，以及两个世界全部 summary、六个 row pages 和两个 plan。原 parent 必须一次 child、exit 0、完整收集、无 timeout/unknown/error。完整链为 actual parent → RESULT/INDEX → per-world SUMMARY → pages/plan，每件长度与 SHA 一致。不是构造云 attestation，也不把独立调用者布尔作为资格。

两世界全部 1088 个九字段 row 逐项检查：原序、R3/e6 动作、两 law 的 sign、原 branch 1..5、严格的 lazy preference、完整 plan 字节、所有且仅有三处 255。完整保存 Gamma 的十六进制符号与 pass 字段一致，自动分支与 parent/sign 一致。此处不把完整保存有理数重新求值，不重跑原 444 Gamma 或 177 扫描。

## 新的精确运算

根已静审的 `three_conflict_core.py` 完整原字不变。对每个 law，从本世界的两组保存精确值构造 M(s)=max(V_R3(s),V_e6(s))。对固定三状态的每个合法动作分别计算：

- terminal 0/4/5：原 law 的单个 F64 terminal reward 减 M(s)；
- continuation 1/2/3：完整原 raw mass 行精确归一化，计算 sum p_j*(M(child_j)-fee_j)-M(s)。

原 mass/fee/reward 经相同 JSON → F64 → exact Fraction 语义解释，不用近似归一化概率。实际 runtime/profile 门在任何 world JSON 或保存值解析前完成；FE_TONEAREST、x86_64 little endian binary64、DAZ/FTZ 关闭、SSE exceptions masked。状态 flags 可变化，前后只要求原控制位一致；不称完整 32 B fenv 逐字不变。

所有合法动作必须在两个 common laws 下均 Gamma≥0 才入 admitted set。固定优先序是原 e6 动作、原 R3 动作，然后 action 0..5 去重；不调参、不搜索权重、不改变目标。对原两 parent 动作的 12 个 Gamma decision 做独立对照：原 numeric 分支要求完整精确分子/分母同字，原 automatic 分支要求第一次完整数值残差与保存 sufficient pass 相符。

只把原三处 255 槽替换为所选合法动作，或无入选时保持 255。其余 1085 个 plan 字节完全不变。保存两个完整新 abstract plan。某处 admitted set 为空是正常完成的负结果，不是软件失败；也不能据此推出一般价值问题无解。即使全部解决，也只闭合这套固定 common-law / M 的抽象动作条件，不声称存在共享权重、不报告新策略 DP 或根收益、不提供生产部署资格。

## 明确计量与上界

| 项目 | 固定值或上限 |
|---|---:|
| 原输入完整字节绑定 | 1239 files / 4400322 B，每次实际读计数 |
| 保存 row schema/plan 检查 | 1088 |
| world JSON 解码 | 2 |
| 保存值 JSON 解码 | 8 |
| canonical Fraction 保存值解析 | 4352 |
| M 的 pair max 比较 | 2176 |
| 指定 conflict state | 3 |
| 保存 delta sign 对照 | 6 |
| 全合法 Gamma | ≤36 |
| 原 parent Gamma 对照 | 12 |
| continuation edge 消费 | ≤1152 |
| named Fraction 算术 | ≤20000 |
| 每个规范化 Fraction 的分子/分母 | ≤32768 bit |
| Actor / 新 DP / HIA / solver / training | 0 |

32768 bit 是每个可见规范化 Fraction 的拒绝界，不是 Python 内部未约分临时整数全域证明。continuation 每 edge 的固定实现为一次 total add、一 div、一 child-fee sub、一乘、一 accumulator add；再每 Gamma 一次减 M。20,000 是冻结实际计数上限，不以其替代资源上限。所有 before intent、返回、解析、源读、数值分类和 I/O 成本分别记录；父 wait4 包含 child 的完整总成本。

## 返回前缀和保存

worker 将 core.full_gamma 替换为显式计数转发器，每次仅调用原函数一次。先保存 durable intent，原返回后立刻保存一份完整 Gamma JSON，再写返回事件；不为保存再次算 Gamma。任何异常停止新的科学调用，保留所有返回文件、可能进行中的最后 intent 与完整计数，不把 intent 当已返回。

逐 Gamma JSON ≤65536 B，最多 36 件；两个世界 summary 各≤1 MiB，含其全部 Gamma 与原冲突 row；两个全 plan 共1088 B。另有绑定、profile、计数、phase、INDEX/RESULT/ENTRY。科学文件最多64件、每件≤1 MiB，阶段事件最多128条、每条≤1024 B。复用 Store 的 partial-write / fsync / poison 和全文件 readback；窄封套 ordinary files 合计≤5 MiB、含末后终态≤6 MiB，另两 child streams 各≤1 MiB，因此父 raw work 总≤8 MiB。构造或资源异常下也保留已经实际写出的前缀，不把未落盘返回当完整对象。

父以原 qualified `run_once.py` 最小改动为模板，独立 wait4、核原输入前后全字、所有科学 INDEX 文件、RESULT/ENTRY 关联、实际退出状态。parent 最终 manifest 收录全部 control、frozen source/data 和 work；输入总≤28 MiB，ZIP_STORED archive≤32 MiB，完整再读每成员与 CRC。正常情况下 source/input 和结果的实际体量低于此界；不依赖压缩率。archive 或末后 metadata 失败不能提升为完整成功。输出 root、claim 和科学 key 全新，任何失败或未知都不自动重发。

## 固定宿主限额

child：CPU soft/hard 6/7 秒、cooperative CPU 5 秒、alarm 10 秒；父观察 child wall 12 秒。AS 512 MiB、FSIZE 1 MiB、NOFILE 64、CORE 0、CPU affinity {0}、nice 15。

parent：spawn 前 CPU soft/hard 3/10 秒，使 child 能继承再收紧为 6/7；spawn 后 parent 自身 3/5 秒。parent wall alarm 30 秒、AS512 MiB、FSIZE32 MiB、NOFILE96、CORE0。最终实际 parent/child CPU 和 wall 如实报告。资源超限只按原正常监督语义停止任务自己的进程；没有故意故障注入或崩溃试验。执行 root 事前至少64 MiB 可用。无改资源门、无旧 UNKNOWN 对象访问。

平台 Python 的 uid/gid 65534 与任务 uid 区分；按冻结平台文件 metadata/hash 验收，不把平台解释器误套任务 owner 规则。23 个关键 runtime images 保留原 pin 与 metadata，但不声称完整 OS/机器正确性证明。

## 审查与执行边界

本包只准备新的三状态 all-legal 运算，不改变 original lazy core、三个原 helper、R3/e6、common laws 或原 negative facts。根节点全文阅读新 binder/worker、parent diff、完整 pins 和正常资源封套后，才允许唯一请求。原 real319 行构造器失败及后续修订是另一独立 key，不能记入本次 Gamma 或用本次结果覆盖。
