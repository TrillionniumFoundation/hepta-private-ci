# v2 前瞻挑战：独立最终证据链审查

审查结论：**证据一致性检查通过；科学验收结果为 FAIL。** 两者不能混写成实验通过。

主结果 SHA-256：`d5b45df4388a19b663b3848953a258f62718a5d26b7749f52f44843e5acad910`。Final PLAN：`cb03233d54502c84203140ff25f172774b523895d0bb0ecacc587f0705517572`。完整独立检查记录为 `/tmp/hepta-v2-prospective-final-review.json`。

审查者 `/root/chain_audit` 只读检查文件并执行身份/计数/argmax 计算，未调用模型、native 或 solver，未重跑两 law 的 DP。审查 CPU 约 0.138 秒。

## 身份与执行链

23 个冻结 source/model/law/input pins 在结果出现后仍与最终计划一致。v2 bytes 固定为 `ea8b040ff293ed1894f569ceb7f272c3771c2506782d19ece91e35f7027516fd`。

独立检查了：

1. FREEZE→SEED→PRE_NATIVE_SEAL 的本机 monotonic 顺序；32-byte nonce、plan/candidate identity、预声明 seed mapping 一致。
2. 生成两个 public worlds 的 hashes、schedule13 fingerprints、无 known-history collision、原生成 public 到 namespace 派生 public 仅 id 变化，以及 16 个实际 cohort 文件 hashes 与 expected-missing 状态。
3. 本地保留的 packed payload 与 PRE_NATIVE_SEAL 的长度/hash；解包后完整 plan、四份模型 bytes 和两个 public bytes 均与冻结文件一致。
4. 使用保留 payload 独立重建三份 canonical native requests，得到与 native receipts 完全相同的 request SHA。三份 gzip/raw response 的 hash、bytes、candidate/original/source identity 均对应。
5. 三份 response 的新 baseline 与 candidate 共 3,624 个 F64 score argmax；除此之外的全部 graph/law/state/baseline fields 在策略间一致。
6. 四个 law/world detail 压缩文件 hashes、严格负 context 的 exact Fraction sign 与计数、动作变化、主 verdict 与 summary 一致。

h 原始 START/READ/STATUS receipts 对应 job `1a241ad51de-e37d-a386`。实际参数中的 bootstrap bytes 与冻结源码一致，`reused=false`；状态显示 succeeded、exit 0、automatic_retry=false、timeout=false、输出无截断且完整。native parent 的输出 JSON 与本地 EXECUTION 语义完全相同，保留 3 次 reader 请求，全部 exit 0。

PRE_NATIVE_SEAL 的本地 wall 时刻比远端 job creation 早约 103.416 秒。这是保留的跨主机时间记录与过程顺序的一致性检查；没有把它解释成密码学硬件执行认证。native 3 请求来自同一新 public pair，没有修复模型或重新抽 seed 后替换失败结果的证据。

## 保留的失败

每种 law 都覆盖 IID 的 382 states / 2,627 cost contexts 和 OOD 的 222 states / 1,387 cost contexts。

| world / law | v2−joint 的 c=0 负 states | v2−joint 负 cost contexts | 未决 | 最坏 upper endpoint |
|---|---:|---:|---:|---:|
| IID / stored native | 2 | 7 | 0 | −0.08797610836585357 |
| IID / normalized CTMC | 2 | 7 | 0 | −0.09241343022503264 |
| OOD / stored native | 2 | 7 | 0 | −0.12759737937803145 |
| OOD / normalized CTMC | 2 | 7 | 0 | −0.13097467059643872 |

对应实际动作漂移：IID state 23 的 CALL→READ；OOD state 18 的 PUT→READ，states 19、45 的 READ→PUT。四个 law/world 的 v2−joint root difference 都精确为零，但这不能替代全状态保留。

还必须保留 inherited baseline failure：joint 和 v2 的 root 对 B49 都严格为负。IID 的 stored/normalized root delta 约为 −0.0405978 / −0.0421023；OOD 约为 −0.0132020 / −0.0134697。因此不能把“v2 与 joint 的 root 相同”写成“新的 world 根收益合格”。v2 新增的相对 joint 局部负例与 joint 原有的相对 B49 失败是两个不同问题。

结果里的 839 是三个主比较、两个 law、两个 world 的负 cost contexts 计数之和，含比较项重复；它不是 839 个独立用户、任务、state 或新的独立样本。

## 资源账

按各 receipt 记录的 parent 与 waited-child CPU 相加：

| 阶段 | 已记录 CPU 秒 |
|---|---:|
| 两 world 生成（含 local supervisor） | 0.803707 |
| 三 native reader（含 native parent） | 0.186347 |
| 两 law 评价（含 local supervisor） | 3.657486 |
| 新挑战合计 | 4.647540 |
| 之前旧暴露 fixture preseed | 4.356970 |
| 含 preseed 合计 | 9.004510 |

三 native children 的 CPU 合计为 0.110673 秒。55 秒是所列进程 hard caps 的和，不是实际消耗。以上 parent 采样发生在写最后 receipt 之前，最后少量输出仍受其 cap；没有把工程准备/运输或工具服务 CPU 伪装成已测量的 end-to-end 9.004510 秒。

native runner 具有 4 GiB RLIMIT_AS，local generation/evaluation children 同样具有该限制。已冻结 launch spec 声明 h MemoryMax 4 GiB / CPUQuota 100% / nice 10；当前 h START/STATUS 原始返回未显示这些 cgroup 属性的独立 readback，因此这里不把 launch spec 的声明冒充运行中 cgroup 属性测量。

## 结果边界

该失败是冻结 v2 在两个一次性新 public draws 上的可复查反例，证明原先两个 exposed worlds 的有限域资格不能外推为此类新 schedule 的普遍保留。它不推翻原冻结域上的正确证明，也不许可回写本次挑战、丢弃负 world 或改变阈值后仍叫同一次前瞻验收。

512 份原始 schedules 缺失仍未恢复，全部历史未见不能证明。没有 production adoption、独立用户闭环或 foundation-model 泛化结果。本次 evidence review 没有发现需要为保存这个真实 FAIL 而更改判据或重新执行模型的理由。
