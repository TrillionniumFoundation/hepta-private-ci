# LEARN 同批拟合去重：真实执行与独立复核

## 结论

本切片已通过真实 native 执行与一次独立只读复核。同一 source、logical epoch、完整 unused observations 和固定学习方法的重复触发，复用原拟合回执；新增已提交观察产生新 key 并只触发一次新拟合。独立 EVAL 的 HOLD 没有被缓存为采纳资格，未知结果没有被自动重算。

源码已发布于 `49e8053506cf4eeddb44e9afcd5102fc37d0feba`。112 个冻结源文件合计 1,228,410 字节；source manifest SHA 为 `416069644d655f9665013f36217593716333d2a9ca27dcd3048e624a5c11db6c`。全部既有 98 份 hepta_cells / hepta_pred1 源与先前 C V2 冻结副本逐字节一致，原 C 的数据与结果没有改写。新增代码与协议位于仓库 `scripts/hepta_cells/native_fit_{requests,attempts}.py` 和 `research/seven_cell_audit_20261220_continuation/native_fit_attempts/`。

## 实际通过的行为

| 固定案 | 真实拟合与 owner 行为 | 完整 warm 回放 | 完整 cold 回放 | 未消费观察 |
|---|---|---:|---:|---:|
| no-update | 64 行零信息 native 返回 NoUpdate；原回复保存后丢 ACK，原 owner 实际 reconcile；新增一行后新拟合给出 `[192,128]` | 4 次，两个 key 各 2 次 | 2 次，各 key 1 次 | 65 |
| hold | 64 行 native 给出 `[512,-768]`；独立评价后原 owner.adopt 实际拒绝；新增一行后新拟合仍给出 `[512,-768]`，不继承旧资格 | 4 次，两个 key 各 2 次 | 2 次，各 key 1 次 | 65 |
| unknown | 在 native fitting port 之前注入连接错误；两次 warm 重试、warm/cold readback 均保留原 pending；没有 native 拟合 | 0 份完成回执 | 0 份完成回执 | 64 |

总共保留 5 个不可变 job，4 个已完成、1 个 pending。已完成的每个 job 都分别从管理 PRED partition 和原观测 session partition 触发一次 warm 回放，完整回执、预算和逻辑表均不变。cold 逐 key 覆盖全部 4 份回执。unknown 只追加真实 readback attempt，绑定原唯一 pending partition/request；没有伪造 reply、完整耗时或退款。

三案的原 PRED source identity、管理 generation、population logical epoch 均保持不变，epoch/generation 仍为 0，消费观察数为 0。新观测之后的两次拟合没有新评价，故不部署。LEARN 的预算单位是输入行；已完成两次拟合的两个 owner 各实际扣除 64+65=129 单位，unknown 仍保留 512 单位预算预约。

HOLD 是事先固定的功能控制：评价 teacher 等于 source，source SSE 为 0；candidate SSE 为 6,367,031,873,684,480（Q48），32 个坐标的 MSE 为 0.7068825384686761。原严格 improvement gate 实际拒绝。这不构成自然分布漂移检测或学习泛化能力证据。

## 真实成本与 cold 身份

| 指标 | Warm | Cold |
|---|---:|---:|
| 实际 BE forward 调用 | 226 | 0 |
| 实际 LS 调用 | 4 | 0 |
| LS 已验证输入行 | 258 | 0 |
| LS wide fold 行 | 194 | 0 |
| 新教师目标计算 | 210 | 0 |
| BE 内核累计时间 | 7,089,903 ns | 0 ns |
| LS 内核累计时间 | 1,143,470 ns | 0 ns |
| 阶段主体 wall | 4.647564980 s | 0.250269462 s |
| 完整科学进程 wall | 5.086477175 s | 0.979319292 s |
| 外层启动记录 wall | 5.238510418 s | 1.234647617 s |

无信息的 64 行在固定 native 验证阶段完成后提前返回，没有进入 wide fold，所以输入行数 258 与 fold 行数 194 分开报告。Cold 仍执行来源、SQLite、对象恢复及原回执校验，因此零新模型调用不等于零 host CPU/time。

两阶段都是 PID 6，但 warm 的 PID namespace inode 为 4026532477、starttime 为 2412933；cold 分别为 4026532842 和 2414418。前后完整内核 lifetime identity 在各自进程内保持一致，两个进程确实不同；没有只依赖 PID 数字或人为 nonce。

## 独立复核与封存

独立 checker 不 import producer，不加载 native 库，不重新拟合、forward 或生成目标。它以只读 immutable 模式打开真实 SQLite 快照，核 source/epoch、完整原 observation payload/receipt SHA、语义 key、原 operation ID、真实 native 输入字节、LEARN 分区编码、原丢 ACK invocation elapsed、每 key 的回放覆盖、预算、未消费集合和最终 PROCESS postcheck。

复核一次 PASS：`review-v1/result/RESULT.json` SHA 为 `aa9826eb006013e3c412974eb73cbd721a5f6a79465a9180abf00499b58e23fa`。33 个科学工件与全部 112 个源文件保持不变。checker 自身内部 wall 为 0.175376225 s；外层实际启动 wall 为 0.292967342 s，子进程 user/system CPU 分别为 0.203105 / 0.074743 s；新增 native/目标为零。

原四个外部结果 pin、两个最终 PROCESS、root 启动记录、完整 raw native trace、live/immutable SQLite、实际两份 native 库、完整 112 源胶囊、HIA 源审阅及 checker 源/运行记录都保留在证据包。历史静态检查失败、offline 写入失败记录、被替代的审阅版本也保留；没有把它们改写为第一次成功。

## 结论边界

这是一个固定 Python owner 下 native LS 拟合的可恢复调度修复。PRED 实际执行 native BE，LEARN 实际执行固定 native LS，另五职责仍是 dot 占位。它不证明学习器自身得到改进、七职责全面可学习、Rust Agentd 产品接线或 RSI。

HOLD 使用独立 heldout 数据和评价函数，但与 admission 位于同一 warm 进程，不能冒充新的跨进程外部 EVAL-seal 研究。unknown 是进入 native port 之前的连接错误；对 native 已执行但原完整 invocation elapsed 未落盘的硬崩溃，系统仍可能保持 pending，不能拿 native_ns 代替完整耗时强行结算。账本最多 64 个 job、完整监督观察最多 512 行；延迟补标签、无限历史退役、跨 owner 全局缓存及学习方法的自我升级均未在本切片中完成。
