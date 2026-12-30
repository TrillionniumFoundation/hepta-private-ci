# 有限工作量、原件和资源合同

## 1. 唯一运行域

profile 为 `ndu.joint-gradient.whole-validation.desktop.v1`；key 为 `ndu-joint-gradient-validation-29c21622-v1`。本包不申请云 runtime，不复用旧 implicit 的 job、endpoint、actual 或 attestation。新 desktop actual 均待 root 在审阅后单独启动。

远端根为 `/home/qian-qi/HeptaRuntimeTasks/ndu-joint-gradient-validation-29c21622-v1`，source 为其 `source_package`；producer 和 saved 分别只创建 `first_producer_v1`、`first_saved_v1`。同一阶段同 key 不重放。source installer 创建新目录并逐件完整读回，然后文件 0444、目录 0555；输入和输出在源码树外。原父包及 DS 源码均只读。

## 2. 严格有限科学计数

| 范围 | 固定次数或严格上限 |
|---|---:|
| 原 reference produce | 1 |
| 完整 graph forward | 17 |
| 完整 shared reverse | 1 |
| curvature 传播 | 4 × 10 节点 |
| 原图节点前向记录 | 170 |
| 原图风险前向记录 | 85 |
| 原 Q96 sqrt 区间 | 255 |
| 原 isqrt 调用 | 510 |
| 原 raw-moment JVP | 4 × 10 节点 |
| JVP scalar root_bound | 40 |
| JVP 整数二分迭代 | ≤ 40 × 101 = 4040 |
| law16 / law_vjp / exposure / softmax | 2 / 1 / 1 / 2 |
| 保存字段负控制 | 8，零新 graph/FD 求解 |
| 独立 reader 根搜索、原数学函数调用 | 0 / 0 |
| 独立 reader 完整 Q96 square witness | 295 个区间/标量返回，加一个预给 √2 手算区间 |
| 最大 saved relation log | 12000 条，每条≤512 B |

255+40 不是新增求根预算：前者来自十七个原前向，后者是四次原 JVP 内已有返回。producer 的观察函数只保存原参数和返回，不调用比较入口 `jg_directional.compare`，否则会多跑四次 JVP。本源显式不这样做。

固定关联矩 reader 共 16×(1+4+6)=176 个矩等式；每个等式最多十六项，全部是原保存有理数。它不从系数重新生成概率多项式。所有节点、方向、步长、负例、原件都无采样或提前删减。

## 3. 位数与可核对字节上限

原所有 interval 端点均受 12000-bit rational 限制。一个有符号分子至多 3614 个十进制字符，正分母至多 3613 个；连同二元字符串列表标点，一个 ratio 的 canonical JSON 不超过 7240 B。数据不能塞浮点数，reader 拒绝 JSON 浮点字。

一个二子节点的完整 forward risk row 含 37 个 ratio；85 行为 3145 个。85 个 leaf/reset 行各 3 个 ratio；reverse/gradient 不超过 68 个；八条 curvature 表共 160 个；FD 标量/方向字段不超过 88 个；顶层与键名预留充足空间。因此 `REFERENCE_RESULT.json` 的 32 MiB 单件上限大于这些固定字段的最坏 12000-bit JSON 长度。此计数针对已固定十节点输入，不是 64 节点 generic API 的执行许可。

每条 JVP 原返回最多 44 个 ratio，故每件 1 MiB 足够。40 条根观察含一个输入 ratio 与两个 Q96 小 ratio，单行≤32768 B、全流≤1 MiB；实际声明上限使用二者同时限制。所有根上下端在 [1,√65]，Q96 数字长度很小。local fixture 的概率、相关系数、矩阵和 cotangent 是已给小分母；经固定数量的加乘除可直接约束在 96-bit 内，128 KiB 上限覆盖全部 176 个 law 字及局部 VJP/softmax 小表。负例原字段/替换字段最多有限百个 ratio，用 1 MiB；包含拒绝诊断的 saved negative report 用 2 MiB。

math 十件总限 40 MiB。完整 source 总限 1 MiB、每源≤256 KiB、源码件数≤96。producer 成功归档含全部 source 和全部 run 原件，48 MiB；saved 成功归档含 producer ZIP 原字一次、全部 H 原封套、8 MiB checks 和≤2 MiB negative，64 MiB。每个归档≤128成员，精确 STORED 长度为 `22 + Σ(76 + 2×ASCII文件名长度 + 内容字节数)`，写前先验；另包含非自哈希的完整 FILE_INDEX。每个归档都全量 CRC、成员 SHA、局部头/中央目录、无缝偏移和 EOF 读回。

reader 日志的预留上限 8 MiB 大于 12000×512=6,144,000 B。实际 relation 次数不预填。输出 Store 最多64个名字，总预留192 MiB，失败写入也不退款；单件≤64 MiB，跟 RLIMIT_FSIZE 相同。任何位数、行、文件、总量或时间越界均拒绝，不能截短后填 passed。

## 4. 每阶段独立硬限

producer 与 saved 是两个独立 process normal，各自：

- work≤120 s、close≤60 s，绝对 wall≤180 s。
- CPU soft/hard=90/120 s，AS=512 MiB，FSIZE=64 MiB，NOFILE=64，CORE=0。
- 调窄自己的 affinity 到一个已有 CPU，nice 至少15。
- H normal timeout=210 s、CPU quota=100%、memory_max=1 GiB；自身程序不声称已验证 cgroup。
- bootstrap 立即装绝对 watchdog；工作期 alarm 抛出有界关闭异常，关闭期 alarm 直接 `os._exit(124)`，不被保全 except 吞掉。最终 receipt 写 stdout 至退出仍保留关闭 alarm。

硬 AS 是执行约束，不是对某一 Python 版本所有对象常数的无条件性能定理；源码和输出严格字节预算加上实际限制共同阻止资源扩张。若内存或期限不足，本轮失败、原件保留，不能改资源后冒称同 key 成功。该新资源预算明确大于父 source-only 的建议单件4 MiB，因为本包保存全部17前向原字；不借用旧预算。

## 5. 成功与失败关闭

每次原函数返回先形成可复核文件或 fsync 的根观察前缀。日志每128条 fsync，结束必须完整 EOF/SHA。发生异常时记录原异常、已写日志和可取得的部分文件，整个失败归档的候选状态为 false。close hard exit 只保证已完成 fsync 的前缀与平台日志，不保证最后的完整 ZIP/STATE 必然来得及。bootstrap 在创建 output 之前失败时由 H 原日志保留，不能伪称已有本地失败归档。

STATE 明确 `passed:null`、`archive_not_yet_written:true`；最终 receipt 在完整归档、report、source-after 和所有保全步骤成功后才可 passed。保存消费者再要求真实 H exit0、完整耐久 stdout/stderr、无 timeout/cancel/retry，并以 stdout receipt 原字精确相等为门。root collection approval 是第二阶段的输入，作者模板全 false/null。第二阶段不能只读一个内层 success flag。
