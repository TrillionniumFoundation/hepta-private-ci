# C6 最终独立审阅与安装核对

日期：2026-12-21（用户时区）。运行记录保留主机原始时间。

## 结论

C6 把固定 g1、实际 registered g2、候选 g3 的数值求解从服务 owner 的长期可变借用中移出。prepare 与 complete 仍短暂独占并复验 owner；compute 只拥有不可变数值输入和单 namespace 的 worker 配额。测试观察到真实 worker 已进入时同一 owner 可以执行 readout，完成后走原 C4 发布/冷载与 C5 签名选择/实际采用。

本次 root 完整复核六份生产文件的最终补丁、此前的新增测试与 foreign-owner 修正，并执行独立字节、树、日志及安装核对。独立作业 `1a29ccda74a-d253-8d2f` 实际 exit 0，耗时 2.542364 秒；没有再次运行 Rust 功能测试、模型或训练。

## 独立核对的内容

| 对象 | 实际核对 |
| --- | --- |
| 整体源码 | 实际读取 13,632 路径、216,286,214 bytes；逐项大小、SHA256、Git blob、文件模式与最终清单一致 |
| 树关系 | 从原 C345、五依赖合成 baseline、V1 已测、V2 已测、最终共五份完整清单分别重建 whole/codex Git tree |
| 改动边界 | 相对 codex `8006f2b` 恰好八份源码；最终 codex 为 `41ad1330a70f779c4076d122af4e04ab439872fb` |
| 归档 | 184 个 tar entry：130 个普通文件、54 个目录；所有文件与封存目录逐字相同，无额外载荷 |
| 两轮功能日志 | 独立解析原两轮完整日志，并与运行目录的 RESULT、exit、原生第二轮 XML 和明确标为派生的逐用例清单核对 |
| 机械收尾 | 两处同类型 Into 删除、测试参数名注释、两份文件在独立临时路径的实际 rustfmt 字节重放；无关 Clippy 改动恢复 baseline |
| 安装 | 完整 patch 与生产/测试两个互不重叠 patch 均实际应用到独立 before 副本，得到完全相同的八份 after |
| 引用 | 封包 README 和报告的 30 个相对文件链接均存在 |

机器结果见 [ROOT_C6_FINAL_CHECK.json](ROOT_C6_FINAL_CHECK.json)，可检查程序为 [check_c6_final_v1.py](check_c6_final_v1.py)。完整作者报告、源码和日志位于上级目录的 [原始封包](../package/README.md)。

## 测试结果及证据缺口

原 V1 正常目标运行 85 个用例，84 PASS、1 FAIL，另有四个 ignored helpers；唯一失败由 Nextest 执行 TRY 1 和 TRY 2 两次，末尾重复的 TRY 2 摘要不计第三次。V2 只修正该负例中的实际 owner 构造，正常定向运行 1 PASS，88 个未执行项由 84 个 filter 排除项和四个 helpers 构成。六份生产文件在两轮间逐字相同。两轮合起来覆盖 85 个不同用例的最后一次 PASS，不能写成一次 85 PASS 的运行。

失败来自 fixture 把两个不同 TempDir 当成不同逻辑 artifact owner。它们实际使用相同 trusted storage binding、trust 和确定性 registry 内容；原契约不以目录字符串定义 owner。修正使用不同真实 storage binding，并先验证注册视图中的实际 binding 不同；生产权限检查没有为测试放宽。

首轮原生 JUnit 在独立捕获前被第二轮覆盖，现有包没有它，也没有重建冒充。原首轮完整日志、START/RESULT、两次失败 attempt 保留。第二轮原生 JUnit 和 run UUID 相符。逐用例清单明确为 `DERIVED_FROM_LOG`，root 从完整日志独立复核其全部 attempt 集合。

## 关键实现判断

单 namespace 的 `Weak<Semaphore>` 表只作资源限制，不能创建运行 owner。实际 blocking closure 持有 owned permit；丢弃 Future 或 JoinHandle 后，worker 未退出前仍占配额。旧 registered 同步拟合入口也获取同一配额。完成但未提交的结果已释放 CPU-job 配额，其数量和内存不受这项单 worker 限制。

完成阶段检查真实注册身份、当前模型/epoch、同一 capture、完整数值快照 digest **和 bytes**、原 g1、当前 g2、λ 与双来源闭包。普通 inference tail 前进通过历史前缀检查；换模型、换 epoch、冷重开、不同文件对或实际不同 artifact 域不能被当作普通 tail 增长。

单调时钟始于 prepare 的 owner 检查前，覆盖持有 work、blocking queue、计算、持有 result 和 complete。新传入的墙钟 now 不会重置预算。该机制会拒绝过期结果；它不抢占已经开始的 CPU 求解。

数值 work 无 owner 可变借用，取消计算本身不修改 durable history。prepare/complete 在取走 parent 后若错误或取消，consumer 关闭；成功才归还。NoParameterChange 仍可按值回收完整累计成员及矩。

## 发布分片与下一步

按 AGENTS 的变更规模指导，生产接口补丁为 388 行增删、六份源码；测试补丁为 750 行新增、两份源码。发布保留两个连续提交，最终组合源码就是上述独立核对身份。两个提交用一次普通 fast-forward push 发布；不改 main、不改写已有提交。资格属于最终组合及报告所列两轮源阶段，不能把中间生产提交说成另一次单独测试。

当前已实现有限 g2→g3。g3→g4 的真实目标与来源接入、跨进程持久调度、全 Cell/CNS 安装、独立保留集上的正效用和大规模并发收益继续分别推进。worker 中的有界暂停用于确认生命周期关系，不提供算术吞吐或训练时间加速结论。当前 C6 正常门槛在 macOS；Linux 的独立平台资格以其实际结果另行记录。
