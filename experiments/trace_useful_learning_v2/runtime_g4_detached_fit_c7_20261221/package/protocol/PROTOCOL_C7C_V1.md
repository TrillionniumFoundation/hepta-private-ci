# C7.3 冻结组合与正常验收协议 V1

本片只实现 actual registered g3 → detached numerical g4 candidate；不发布、选择、采用或安装 g4，不开放 g5。数值核心来自已冻结 C7.2，来源输入来自 C7B candidate-v1。C7B 原作业因用户磁盘清理取消，只有 47 个完成 PASS；没有完整 Summary/RESULT，不能继承完整资格。

## 精确输入与本片

- C7B：whole `dd31f65e5225448e9ae16717793f01d17f5c2360`，codex `42b005128face48debb33dfed01975191b859116`。
- C7.2 final INSTALL.patch SHA256：`dd85517dfd52e8127feb9f88d70e703a6a7b156daf1840cdf118cd52c185167e`。
- 实际组合基线：whole `936a9aebf152a54a2fcc7d14a65d25daee70c4f4`，codex `77c5100199c6d380b0667195f31b9f6e1c2353ea`，13,641 路径。
- C7.3 candidate-v1：whole `78df3b5822e940f13915b94207893fc962990307`，codex `5e9c14e4d69af3fada3145310e8d8f8656501aec`，13,645 路径。
- candidate MANIFEST SHA256：`f94244b095881cedfeaec23ad058448e47ad6a39c0422f1915d09ea75e35ef67`；完整清单 SHA256：`19a3948b94b6d226ae0342f8414e2624b374e8a0e58282a0a2c7d5eb5e9bb861`。
- 7 路径增量：两个生产模块挂接、一个新生产模块、一个父测试挂接、三个新测试模块。完整输入映射覆盖 Cargo 图和五条已维护依赖路径。
- 隔离 Git 合成提交仅作测试基线，不冒充上游祖先。原 C6、C7B、C7.2 包和源码不改。

## 合同

prepare 对 actual installed g3、真实 native namespace、当前模型/epoch、g1 原锚点/λ 和完整三层来源进行前后核验。不可克隆工作对象持有原始 Instant 和 C6 既有 namespace permit，返回后不再借用 owner。计算闭包只收到冻结数值输入，持有 permit 直到真正 worker 退出；丢弃 Future/JoinHandle 不能停止已运行 CPU，也不能提前释放其配额。CPU 完成后 opaque computed result 不再占 CPU 配额，但仍受当前模型/epoch/来源/CAS 和原始时间预算约束。

complete 允许普通推理增长的真实 journal prefix；不允许 epoch、native owner 或实际模型变化。它重读当前 owner、全部继承和新来源以及完整 snapshot digest/bytes/λ，不以 target metadata、历史 ACK 或 selection 替代当前权限。outer RAII guard 也覆盖 inner source 检查成功归还 g3 后的后续错误和取消。进入 guard 前的过期结果拒绝不替换仍健康的模型。

原始单调时间预算覆盖本 API prepare、队列、计算、结果持有和 complete。C7B 提前准备的时间不计入本 API，但本 API 会完整重验其输入；调用者改变逻辑 now 不重置 Instant。2 MiB reservation 沿用既有合同，不是 RSS、全部源数据或操作系统硬限制。

## 七项新 active 测试（这是计划，不是通过声明）

1. 已进入的真实 g4 blocking worker 保持未完成时，同一 owner 实际 execute 成功；随后数值完成，精确 snapshot/原 g1/g3 绑定成立，owner 与 registry 仍为 g3。
2. 已进入的原 C6 g2 worker 跨真实 g3 adoption，新的 g4 prepare 仍 Busy；原 worker 退出后才可启动 g4。旧 g2 completion 不能越过 RetiredG2。
3. 丢弃已经进入 worker 的 g4 compute Future，并实际重开相同 namespace 后，配额仍 Busy；等真正 worker 退出才可开始新任务。
4. 计算期间撤回原始祖先来源、新原域来源、继承 g3 来源或新 g4 来源，或改变 epoch/重开/真正 artifact storage domain，或祖先到期，完成均拒绝。foreign owner 是实际不同 storage binding 且完整发布三模型的 owner，不用 TempDir 数量冒充身份。
5. inner C7B 成功后进入 outer current-owner 读取时取消 prepare/complete，consumer 关闭，历史采用记录保留。
6. 受控等待使 prepare 后检超时，验证 outer 错误关闭；另将 computed 持有到原 deadline 后，改变逻辑 now 仍不能完成。等待不作性能基准。
7. 真正 g3 的一个新增唯一 Decision 在固定目标下残差为零；NoActionChange 仍保留第四成员和非零 Gram/bias 贡献。回收原数值状态、实际重新授权第五行后可以再拟合，仍不安装 g4。

worker 观察器控制真实已进入线程的阶段，证明实际后台作业生命周期中的推理互操作和配额/取消语义；不声称测得 CPU 数值运算与推理的并行吞吐加速。所有真实 owner 在这些新增测试中为同进程实例/冷重开，不新增双进程或多机证明。

## 新资源事件与门槛

使用独立 `target-c7c-rust196-main`，不恢复任何 C6/C7B 退役 target。启动前重新检查完整源码、退役标记、工具版本、CPU 数、当前 Rust 进程、memory_pressure、磁盘余量；外部 Cargo 不等于全局互斥。低干扰 jobs=1、nice=19、test-threads=1。进入正常门槛前要求 memory_pressure free ≥30%、空盘 >25 GiB，且新树没有退役 marker。

命令：

```text
just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline --test-threads 1
```

Rust 精确 1.96.0。使用正常 local Nextest profile；保留每轮完整日志、权威 H job 状态、原生 JUnit XML 独立副本、前后源身份和每个 case 的真实状态。原失败、取消、retry attempts 和被过滤/ignored helper 分开报告；不将多轮合并成一次全通过。

完整正常门槛后仅做 scoped just fix 和相关 just fmt，分别记录机械差分，不为纯机械格式再重复功能测试。任何语义修复须独立新候选身份及有意义的受影响门槛。本文件不声明任何尚未发生的执行结果。
