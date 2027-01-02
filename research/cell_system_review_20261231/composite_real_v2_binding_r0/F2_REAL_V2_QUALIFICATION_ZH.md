# F2：真实 V2 生产者、完整原件绑定与原研究消费者

## 本次已实际完成的范围

一次受限 Linux 任务已完成原科学三阶段，以及原 ResearchStore 的创建、采纳、冷读取、精确重试、撤回和迟到重试。原任务退出码为 0，11 条直接命令均有原子进程组关闭记录。两条负例预期返回 2，其余返回 0；两条拒绝均发生在前向调用和状态改写之前。

这是原来 **12,000 条已用种子历史**在新 V2 合同下的真实重执行。新增独立统计样本、训练调用、HIA 原生调用均为 0。与已保管 V1 原件相比，输入、标签、预测的压缩字节完全相同；12,000 行的 72,000 个概率标量最大差为 0。原 2e-11 容差没有放宽。24,000 项 Fraction 检查针对原实际 binary64 的两个标签标量，包括实际舍入的 `1-p`，不把它偷换为理想有理数补数。

## 关闭的具体缺口

原 FINAL 单独不足以绑定其旁边所有结果和日志。新的显式 V2 FINAL 固定 **18 件原始成员**：9 件根文件及三阶段各自的 JSON/stdout/stderr，共 9 件日志。完整集合有规范排序的内容摘要；FINAL 本身由调用者原 pin 单独绑定，不进入自己的自引用摘要。

真实 producer 在三阶段完成并检查原源码后，用同一批捕获字节形成完整集合和 FINAL；真实 consumer 先严格读取该集合，再以同一批字节做协议、receipt、科学记录与原 gate 检查。V1 FINAL 明确拒绝，修改原 `score.stderr` 而保留 FINAL 也明确拒绝。完整集合摘要记录进了原 owner 的采纳 receipt。

该验证绑定本地保管字节和记录中的资格，不构成远端 provider 身份认证或新的运行权限。

## 实际采用、撤回及冷读取

| 事实 | 实际结果 |
|---|---|
| 创建后的原研究 revision | 0，parent_only |
| 采纳 | revision 1，safe_composite |
| 当时精确重试 | 返回原采纳记录，无新 revision |
| 撤回 | revision 2，恢复原 parent_only |
| 撤回后迟到的原采纳重试 | 仍返回历史 revision 1 receipt；当前状态保持 revision 2，不重新激活 |
| 最终 history 记录数 | 2 |
| 三个新进程的冷读取 | 每个 12 条完整历史，共 36 次交付 |
| 实际模型调用 | initial 48、observe 1,136、forecast 48；safety 12 |
| 采纳前后不同的概率 | 12 / 12 |
| 撤回后父输出 | 与第一次父输出全部字段相同 |

`runtime_id` 是源码 pin 的内容身份；相同源码的三个冷进程可以具有相同 runtime_id。新进程事实由不同 PID 和原进程生命周期记录核实，不能要求该内容摘要随进程改变。

12 个概率变化说明新的组合在真实冷消费者中改变了输出。它不是未见任务上的新收益证据；三组冷历史和 12,000 条旧面板都不能重复计作独立新样本。源码中的 `changed_safe_probabilities` 本来没有要求大于 0，本次实际观察到的值为 12。

## 来源与资源

冻结输入为 18 个 producer 文件、29 个 consumer 文件及 2 个初始运行输入，共 49 个。原 12 个科学源逐字保持。原 F1 的 `research_store.py`、状态及 receipt V1 格式没有改写；V2 只新增完整绑定 helper，并在资格入口和新 profile 的冻结流程中注册。

原服务实际核验 CPU quota ≤1、aggregate MemoryMax 2 GiB、TasksMax 64。原外层 720 秒、vertical 705 秒、producer 540 秒、consumer 共用 60 秒均保持。实际 producer 墙钟 36.516 秒，RESULT 出版前 39.553 秒，归档后 39.673 秒；这些是本次观察，不是跨主机性能结论或峰值资源测量。

优先检查过现有 Colab/Kaggle 路由。已读的封闭 Colab 合同不能兑现本次不变的 720 秒与 aggregate cgroup 要求，Kaggle 的本次认证检查未就绪，因此采用能实际核验这些限制的已授权 Linux 环境。没有借用别的任务 allocation，也没有将 readiness 当成已分配云执行。

## 完整原件与后验核验

原 ZIP 为 4,734,962 字节，SHA256：

`89ca189a3e7bd3e605937851798e8fc9137b6bd2d2303d25428fda4723e14359`

192 个成员的 CRC、191 条 CLOSED 内容身份均已完整读回核验。原 source、numeric runtime 和 V1 参照的前后身份相同。原服务最终 not-found/inactive/dead，原 cgroup 不存在；内层和外层失败标记均不存在。原 ZIP 和另 78 成员的控制/保管包已分别进入私密 Library。

本次终态核验只读取已保存字节，不重新执行科学阶段、消费者或模型。旧失败、源冻结时的未执行事实以及传输期间的只读错误仍保留。

## 公开代码与私密材料的边界

`consumer_delta/` 三件是实际执行过的新增/修改通用代码，逐字身份列在 `SOURCE_INDEX_PUBLIC.json`；配套差分清楚给出 F1 到独立 V2 consumer 的最小变化。它们是审阅和重组输入，不是缺少 frozen profile 也能独立运行的公开包。

完整 QUALITY 协议、原种子、科学源、29 件完整 consumer 组装、受测 profile 和运行控制只在原私密保管中提供。**不要把这三个通用文件直接覆盖旧 F1 目录**；默认 `frozen_v1` 是目录内的固定身份。受测 V2 是独立目录，其 profile 摘要为：

`ac63255966930c2967208812147c5ca56b26c35e4c2dd23ccb3f4a3ebe5a21d8`

重新运行 freeze 会产生新的时间字段与 profile 身份，不能冒称本次受测原字节。旧 F1 profile `29979a1f…` 和旧 V1 均保留。

本结果关闭的是本地 `qualified_research` 的 producer→完整证据→原研究 owner→冷消费者工程链。它没有将该资格升级为生产模型采用、原生 CellJournal 运行权限、全局 NDU 或持续 RSI。
