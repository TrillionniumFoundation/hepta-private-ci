# 折点实现、局部控制凸包与生产消费链：ROOT 合并审阅

本次以研究分支 5dd4622d122c812f509aac964f45d65f2c572898 为发布前基线。保存已经完成的推导、独审和固定执行包。当前报告写成时，cached breakpoint v2 尚未启动；prepared、实际执行和神经权重接受分别记账。

## 1. 固定 v2 科学程序与父子载体

ROOT 已全文审阅最终 668 行科学源 5669be05d043fa7e2dd25fa329e985b760b68ace、331 行 launcher 9e2db537e39d1b316dfd6641a58b9093ef7066de，以及 INPUT、RUN、PROCESS、合同和预算。独立审阅索引为 47f7f7d08c496cf9efc1fe58427a474173be68bf，90 项源核与 52 项载体核均通过。ROOT 的原 33 项源/输入预检与新增 30 项载体预检均完成，只解析 AST 和核原件，未导入或执行科学源。

初稿三处二元矩阵项误传三元点积、资源位限异常误归 rejection 两项已修复。旧 7990 源、7c3c INPUT、负审、三组五处精确正反差分及 INPUT 唯一 SHA 改动完整保留。初稿没有被执行。

科学任务保持原两个矩阵域与 32 个原质量底线，复用 11 件实际 v1 原件及 408 条严格指数区间；固定八个非平凡任务，至多 264 次新 DP、零新 exp、至多 5 次 log。每次查询先验完整原列与极端 occupancy，再保存无损原 E/F 对偶和 45 维 occupancy。精确交点同值、完整原约束、四个 floor 与 c^- primal=dual 同时成立，才关闭对应有理 LP。c^+ 可行目标与严格 log 另给真实 CE 包络；新局部凸包未混入旧矩阵。

PROCESS 固定绝对 Python 3.12.16 与 -I -S -B -u。一个父进程仅 Popen 一个科学子进程；父观察 child 从启动到 reap 的 180 秒窗口，TERM 两秒及 KILL 后三秒共享唯一清理期限，父 main 200 秒自退出。父子分别记录资源和成本。科学 20 文件总限 4 MiB，父 6 文件另为 2 MiB，不宣称 cgroup 或整体 256 MiB。正常终态与两个 manifest 必须事后核验；UNKNOWN exit0 不等于 LP 全闭合。

此包已达到一次正常固定执行的准备状态。运行结果将保存到新 actual 路径，失败前缀不删除、不改写，不以重新运行覆盖原历史。

## 2. 五动作局部凸包的实质推进

ROOT 原稿 36fa2be2b71dcc5d85cbaa61dbf46ff6872917d5 为 111 行；独立 peer ca18ac821bb7e4c8290e1523f45a85bc3deda293 为 95 行，ROOT 已全文读 peer、53 行实验接口建议及 317 行纯整数 reader。

在五个合法正权重、reserve-one D16 精确 Hamilton 且 max/min<21 的条件下，局部凸包为 sum n=16、1<=n_i<=10、2n_i+n_j<=22。其 50 顶点为 (10,2,2,1,1) 的 30 排列与 (9,4,1,1,1) 的 20 排列。独审补全不依赖旧 47/2 引理的 n<=10 证明，并核严格 21 反例。闭式最小成本和显式五列 dual 已证明，完整父流量和新增配对行必须随未来 DP 一并实现。

独立保存数据核包括全部 1365 个正 D16 五元表、1320 个 P 整数成员、45 个排除表、50 组 quota/活动约束/dual 见证、3125 个整数成本与 4 个有理成本，以及 25381 个 F32 位词向量。21 组检查均通过。ROOT 阅读这些结果并核交付身份，不重新运行该枚举。

这些结论区分理想单节点、正 F32 词接口和实际共享参数网络。有限位词检查不冒称穷举全部词组；1320 个整数成员不单独声明逐点 Hamilton 可达。旧 F32 模型未由新 guard 追溯扩大证明，新 HIA 准入核另行实现。

## 3. 固定 integration 4e3 的消费断点

固定 4e3e0a4c5e1f6cd481772679565df464804b27e5 相对 3377 的两提交增量，46 变更路径。此前 ROOT 六个新增核心全文 1163 行与本次 32 源身份/精确覆盖账分开。ROOT 已读完整 100 行消费审计报告；独立 180 项纯文字/JSON/hash 核保存。

真实 NativeMemory decoder/owner 链和普通 retrieval/ranker/context publication 链均存在。新 MemoryCellPopulationV2 和 evidence realizer 在所列生产 caller 中尚未串接。新增 284 测试行只验证 durable outbox、终态与异步 FinalUse，没有调用 population 或 realizer；没有新端到端执行结果。此处未把 20 文件定点扫描声称为全仓所有消费者不存在的证明。

predict 返回与 MemoryReadout 的类型、真实 query/current source/generation/snapshot、独立累计 cost 到单次费用的映射仍须由实际 owner 接线。elapsed_seconds 归零用于语义身份，不是零耗时；resident payload 不是 RSS；Q24 port 不自动等于 direct f64。正常读取的 10 个固定 4e3 CI runs 均排队，提交文字中的测试数字没有实测背书。

## 4. 发布范围

发布本次固定包、原稿、独审、原始检查、身份账与历史负审；不改 main、默认 owner 或旧实验矩阵。本报告不声称全仓语义审完、全部 blocker 闭合、共享 NN 全局最优、全模态基础模型已建成或不再需要 BP。ROOT 保持唯一 ref writer 和 v2 launcher，后续按实际回执推进。

