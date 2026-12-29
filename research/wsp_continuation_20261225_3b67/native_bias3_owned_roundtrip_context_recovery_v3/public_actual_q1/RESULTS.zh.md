# 实际三偏置候选：正式 owned 原生前向与完整逆向恢复

## 本次结论

同一个已固定的实际候选，经正式 HIA 服务的新 context 准入后，完成了 **两次真实 owned 原生调用**：前向返回指定的 32 字节候选，逆向完整恢复原父参数的 32 字节。两次调用均正常返回状态 0，原始 intent、completion、五个缓冲区和服务数据库均保留；结束时没有活动租约或待定调用。随后独立只读目录门禁通过，核对了全部 179 个运行文件、3,486,905 字节及 44 个输入身份。这里建立的是实际参数字节的执行和恢复证据，质量评估与模型采纳仍为空。[结果摘要](PUBLIC_RESULT.json)和[回收证据](READBACK_EVIDENCE.json)列出原件哈希。

这次使用的内核、输入包、候选和半径都已在执行前固定。没有更改参数选择，也没有重新运行模型、分布传播或 TEST；旧首败保留。[公开协议投影](PUBLIC_PROTOCOL.json)保留原冻结协议的历史状态，并明确它本身不能授权执行。

## 1. 实际对象与字节链

调用函数是 `apply_bias3_with_exact_radius`。其 HIA 源 SHA256 为 `19f731cde74951f46e5f7548fd375edd21da77b2246ff6d69df34cb2718b5256`，Core 为 `391f836e8c10fa523639c26628b1ec970065d14ef0635d7ce85a77e41169f363`，实际 ELF 为 38,520 字节、SHA256 `ab13ab7e3939cde1ff60c80bdbc260dfe60eaf50ecd9f23c51e5798b82207448`。新 context 下重新生成和验证的 Core、目标文件和 ELF 与原已资格内核完全相同。[结果摘要](PUBLIC_RESULT.json)

前向使用 56 字节的三组 old/new 偏置及半径包，并绑定完整 32 字节父值。内核先核父字与前三个 old 值、执行精确距离门，再写入前三个偏置；第四个 8 字节 belief 值受保护。半径在本候选执行前已固定为 1.0。逆向使用前向真实返回的 32 字节，交换 old/new 对后调用同一内核；读回再与原父值逐字节比较。[协议投影](PUBLIC_PROTOCOL.json)

| 保存对象 | 字节数 | SHA256 |
| --- | ---: | --- |
| 原父值及逆向返回 | 32 | `6a8edcfb42dc20ee12c37ab7c4841a4f65eef3d7e36703eb854e7ccae3f5c999` |
| 固定候选及前向返回 | 32 | `1e87aa7691a1c74ad085fd0a02837dd0f3fc6f3dee10e9089d5b65947f80ea85` |
| 原前向输入包 | 56 | `4d348de5f0a9ef9d055b5cd61c915ebc1f479264a108d6a740f9c29c3b26ec3e` |

这是一条受来源约束的返回字节链：原候选、前向实际返回、逆向实际输入及逆向恢复值均有完整身份核验。两次调用通过各自的正式缓冲区参数执行，**没有声称它们操作同一块跨调用存活的内存**；也没有执行 checkpoint 写入或生产模型热更新。[结果摘要](PUBLIC_RESULT.json)

## 2. 首败与正式恢复

旧尝试在 `hia_adopt` 前被原 context 的时限门拒绝。保存结果明确：owned 调用 0 次、活动租约 0 个。这不是候选数值算法失败，也不是尚不确定的原生调用。本次恢复保留旧结果、终态和诊断，通过官方 API 创建新 context；没有改数据库、时钟或旧 context 的预算。[协议投影中的首败绑定](PUBLIC_PROTOCOL.json)

所有准入记录都属于对应 context，因此新版本取得了新的验证、构建与评估记录。准入使用早已固定的第 13 个短输入包拒绝案例 `apply_bias3_with_exact_radius:short_packet`，其期望和实际返回状态均为 3；没有重新生成 oracle。旧 context 的数据库行前后相同。同一个 ELF 的新 context 元数据在 artifact store 中形成合法新记录，原记录保持不变。[结果摘要](PUBLIC_RESULT.json)

本次实际计数如下，准入案例与实际候选的执行分开报告：

| 工作 | 实际次数 | 对象和作用 |
| --- | ---: | --- |
| 新 context | 1 | 官方 API 创建，预算保持原值 |
| 确定性构建 | 2 | emit 及 encoding 检查，产物身份相同 |
| Core 执行 | 2 | baseline/candidate 两侧的固定短包拒绝案例 |
| borrowed 原生执行 | 2 | 同一固定拒绝案例的正式评估 |
| owned 原生执行 | 2 | 实际候选前向与完整逆向恢复 |
| 新模型、oracle、PMF、TEST、checkpoint 写入 | 各 0 | 本次均未执行 |

因此本次新增原生执行共 **4 次**，其中 2 次为准入、2 次为实际 owned。原内核更早的资格调用不重复计入。新 context 的 `max_native_wall_ms=10000` 是官方 **context 共享预算**，不能把保留字段名中的 per-invoke 理解成每次重新获得 10 秒额度。[结果摘要](PUBLIC_RESULT.json)

## 3. 正式 owned 记录与清理

研究内核先通过正式 `hia_adopt` 进入隔离研究 slot，再由 `owned_slot_leases` 获取租约；此处的内核 slot 安装不等于模型质量采纳。前向和逆向各有一个持久 intent、一个完成记录、原请求哈希、原字符串 generation，以及完整五个返回缓冲区的 payload 和 metadata。它们的返回状态都是 `returned`，终止已确认，原生返回值均为 0。[结果摘要](PUBLIC_RESULT.json)

只有前向完成及候选全字节门通过后才允许逆向；只有逆向完成及原父值 32 字节恢复通过后才关闭 owner。最终保存记录显示 completed invocations 为 2、pending 列表为空、owner closed、租约 released，外层数据库关闭后活动租约数为 0。源码对 UNKNOWN 保留状态，禁止自动 inverse、close、release 或新调用；这次走的是完整成功路径。[原样公开的接线源码](owned_patch_route.py)

`decision` 和 `adoption_authority` 保持 `null`，`quality_evaluated`、`production_eligible` 和 `production_adoption` 为 false。完成字节操作没有把此前独立质量结论改成通过，也没有授予生产权限。[结果摘要](PUBLIC_RESULT.json)

## 4. 目录门禁和原件回收

科学原任务的权威终态为 succeeded、exit 0，日志完整且持久，终态发布已确认。随后单独执行已冻结的只读 `FINAL_GATE.py`：核原请求、批准、协议、所有源与输入，检查准入和 owned 结果，再对整个运行目录作两次稳定快照。全部 179 文件、3,486,905 字节一致，包含最终 RESULT；单文件不超过 8 MiB，完整运行目录不超过 32 MiB。[回收证据](READBACK_EVIDENCE.json)

封存没有重新执行科学源或打开服务进行操作。传输复用了原资格归档中 66 个哈希完全相同的成员，另取回 113 个原始成员；本地重新形成全部 179 个文件，并逐项与原目录门禁清单和 collector 清单核对。ZIP 的 CRC、每成员长度和 SHA256 全部通过。SQLite 原文件为 258,048 字节、SHA256 `1bac6b68613465d3fa207b117c76e288628c0faab060044c1df3e3e9d5c628cd`，完整保留。JSON 原件按 UTF-8 字节回收，没有经过 JavaScript 数值重序列化。[回收证据](READBACK_EVIDENCE.json)

关键原件身份：

| 原件 | 字节数 | SHA256 |
| --- | ---: | --- |
| 实际外层 RESULT | 1,753 | `ae3eacd4bc914c6f63033e20311ff62b14991bafd850dd0c6e60af3246b3c528` |
| owned component RESULT | 2,055 | `59c78e3718f8b5284db932dd1a53107b32d54d08a2cda299c32446007328312d` |
| 新 context 准入 RESULT | 816 | `a378e9c64c7feffa7145bddf83aeb477988291252e38be9488bd326b0b0bade0` |
| 完整目录门禁 RESULT | 56,436 | `d70971988f03ec4e62344d5944e82da9b9333d577f318b429de6eed00e5a6796` |
| 本地全量回收 receipt | 28,447 | `b5c091109b5d3d004d640b7c88ad57d7202839c325fbe114d53b7ff93001377e` |

## 5. 单次成本与边界

外层墙钟 4.434673053 秒，协调进程 CPU 2.130128614 秒，完成的子进程 CPU 合计 1.156141 秒；协调进程最大 RSS 为 58,480 KiB。接线 component 墙钟 3.447495580 秒，其中前向 owned 调用墙钟 0.259203794 秒、逆向 0.190716651 秒。只读最终目录门禁另计 0.056206327 秒。[结果摘要](PUBLIC_RESULT.json)

这些是一次运行的实际观测，包含接线和收据成本，不能据此宣称隔离性能或优化收益。原上下文 cost ledger 明确只是已观测前缀，含继承记录；它不被重新解释为完整新实验成本。父进程实际记录 CPU 限额 45/65 秒、地址空间 1 GiB、单文件 8 MiB；H 请求为 1 CPU、512 MiB 和 75 秒。这里保存提交参数及进程限额，不增加未测得的运行中 cgroup 强制性声明。[结果摘要](PUBLIC_RESULT.json)

公开包包含七份入口 Python 源原字、协议的明确路径投影及结果说明。原 private 协议、参数 payload、artifact store、数据库、所有 H 请求/日志/终态和首败在私有完整归档中；缺少这些私有输入，公开包不能独立复现此实机调用。[发布范围](PUBLICATION_SCOPE.md)
