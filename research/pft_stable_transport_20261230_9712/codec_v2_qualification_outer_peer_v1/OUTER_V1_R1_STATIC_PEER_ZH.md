# Codec V2：独立资格外层 V1／R1 静态审阅

## 结论与阅读范围

R1 没有剩余的执行阻断项，可由 Root 按已冻结资格与正常监督入口决定唯一派发。本记录不代表资格已执行或通过。

审阅者完整阅读 V1 的 13,047 字节外层、R1 的 14,768 字节外层及完整三处文字 delta；另外以元数据方式读取 93,188 字节 bundle，逐项核对其中 12 个文本与已交付准备包完全相同。没有导入或执行 Python，没有运行 qualification、decoder、RNE、gate、模型或旧实验；没有创建进程、更新 commit/ref。

固定公开仓库：TrillionniumFoundation/hepta-private-ci。

| 原件 | Git blob | 字节 | SHA256 |
|---|---|---:|---|
| 原外层 V1 | a9fa7e9acdef80b9d8e10bed8ec16cb401fd41f5 | 13047 | f1a647fb5c9a1c32a29eb8fd37315775badd4dfddcb056d47ea47ecb401b3765 |
| 修订外层 R1 | f1dcc26a9b8df1e50bcdfaf5ef90d85794f317e8 | 14768 | 39d947fbecb062d52280b74c872ff3df490336df7a7f264d727be99774ca4ad4 |
| 精确文字 delta | 90b2823457ba5fab76f8b98597a9c70234715146 | 3962 | e62490204dfa8ebe4ff47a790631815600f1aa82c74e72bb952abdb65833c3d2 |
| 固定 bundle | f70011aaaf5779260880ce5933a6883f703b89ca | 93188 | 76568e472d65471bb847b118e607715e27f89c3cbff05afcefeff986577f7ccb |

审阅中只对源码做 UTF-8、SHA256、JSON 元数据和文字替换检查。三个替换的原串各出现一次，按原次序应用后逐字得到 R1；没有执行重建文本。bundle 的 12 个文本与准备树 71ee38ffb901cc6540fd22e46fc27dbcae4480d5 相同。

## 原 V1 的具体缺陷及保留

V1 的首次 communicate 超时后在 except 中 kill 并等待五秒；若这次等待再次超时，finally 又可能 kill 并等待五秒。故清理不能按所写合同限制为一个五秒阶段。

此外，TimeoutExpired 已经观察到的 stdout/stderr 累积前缀未被复制到后续保全变量。在清理也超时时，外层可能保存空字节而失去已被 Python 观察到的输出。此问题不涉及科学算法或 46 个固定样例。

原 V1 原件与未执行状态应保留。本审阅未要求重跑或扩展资格。

## R1 如何闭合该问题

第一次 TimeoutExpired 立即调用 retain_partial，分别记录异常携带的 stdout/stderr 身份，并按前缀关系选择已有或新观察中较长的累计字节。两条流分别处理；不能把累计结果拼接，否则会重复前缀。随后抛出 CHILD_WALL_CAP，进入统一收尾。

只有 finally 包含一次 kill/reap。cleanup0 确定唯一的绝对截止时间；kill 后只将剩余时间交给 communicate。若剩余时间已经用完，明确失败，不再获得新的五秒。communicate_calls 记录该次尝试；再次 TimeoutExpired 保存更长的累计前缀并记录 bounded_reap 错误。没有递归或第二个清理等待分支。

只有 communicate 完整返回后才将两条输出 complete 标为 true。即使完整终态被观察得较晚，代码也保存终态、输出与可知成本，并通过截止门拒绝成功。未确认终态、没有取得 child handle 等路径维持 terminal_unknown，完整子进程成本不凭空补零。第一次运行超时已设置 timed_out，因此清理成功不能将科学资格重新判为成功。

retain_partial 的类型与前缀一致性要求与此处二进制 PIPE、同一 Popen 的重复 communicate 合同一致。这里的静态结论不承诺在进程被外部杀死、无法分配内存或无法写入任何输出时仍能完成回执。

## 其余外层合同

固定根目录用 create-only 建立；12 件输入按 bundle SHA、逐件 bytes/SHA 校验后以 xb 写入。read_same 使用 O_NOFOLLOW、regular/size、同一 fd 前后 stat 与完整身份校验；源码结束后再次逐件核对。合法固定相对路径来自内置 PINS，而不是未校验的 bundle 自由提供路径。

仅一次 Popen：/usr/bin/python3 -I -B 加固定入口，单独 session，单 CPU affinity，CPU 20／25 秒、AS 512 MiB、core 0、nice 至少 10。子进程将实际资源限制通过专用管道回报；父进程核对这些值。科学墙钟准入为 40 秒，独立清理阶段最多获得一次五秒等待预算。

stdout 准入上限 1 MiB、stderr 64 KiB；外层可在其单件 2 MiB 保全上限内保存已观察的超限原文，然后把该次标为失败。两流分别保全，complete 字段取实际完成状态；不能把保存前缀称为完整输出。

资格结果要求 exit 0、status passed、46 次公开尝试、12 返回、34 预期拒绝、46 个验证样例。算法、固定样例与原输入没有随外层修改。总 3,000,000 主要操作是既定报告后的 admission 门，不应写成 Python 解释器的逐指令抢占限制；其每调用内部操作门、固定样例解析上界和进程资源门应分别引用。

确认并回收唯一子进程后，whole_child_cost 采用 RUSAGE_CHILDREN 的 user/system 差及该新单子进程场景的 peak RSS。它包含解释器启动与最后输出；不代表 H 控制器、外层自身或远端工具全成本。parent_snapshot 截止于最终回执序列化和 stdout 之前，该边界已在代码中说明。未知终态的完整子进程成本留 null。

最终回执保存失败时输出完整有限回执作为 fallback，completed 变 false。没有自动重试。源与输出保全、外层最终回执写入仍需按实际正常终态核验，不能从本次静态阅读提前写成已完成。

## 本次审阅状态

静态阅读与元数据身份检查已完成；无 Python import、AST、资格、数组、门查询或模型执行。Root 负责后续唯一派发和实际验收。原 V1、R1 与失败修补历史分别保留，不互相替代。
