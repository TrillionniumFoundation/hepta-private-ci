# 三个真实冷进程的完整状态迁移、更新和恢复通过

预冻结源码提交 e0ed74aa07871a23e48c55e2ed6be01d681f43e8 上实际执行一次三进程链，15个工程门全部通过。PLAN 在首次启动前持久写入，SHA 为 bac227024263a08150367e43cef07fd843eacf0728e51edd676400aa8a469d21。三个 child PID 为8、9、10，全部正常返回；没有超时、失败、UNKNOWN或重试。这里的 PID 是本次执行命名空间的原记录，不用它识别模型或源码。

| 实际进程 | 完整输入产物 | sources / windows / 支持事实 | 完整输出 Artifact SHA | 完整进程 CPU / wall（秒） |
| --- | --- | --- | --- | --- |
| migrate，PID8 | 原 Artifact09，SHA 1a8f51349d7171ba23ef486eee302dadb4e74734c5505de6a83a549c21c05361 | 9 / 1 / 5 | d6c66ee70e582a0cdaaf50f22539571d5843c13dcfce9d918da63037a2e04b13 | 0.208794 / 0.210416189 |
| continue，PID9 | 实际从第一进程产物文件重新读入完整字节 | 14 / 2 / 6 | f16c44fec0c5e3e29f904ed36f866059b0824e384dcab36b48d087082bf35cae | 0.213126 / 0.213552675 |
| restore，PID10 | 实际从第二进程产物文件重新读入完整字节 | 14 / 2 / 6 | f16c44fec0c5e3e29f904ed36f866059b0824e384dcab36b48d087082bf35cae | 0.110335 / 0.110485295 |

支持事实是原4probe与1/2个已绑定历史 stage 窗口。三个状态始终只识别4个token，完整兼容映射数24→24→24，没有新增映射信息。stage事实并非goal成功标签；本轮没有运行原工具环境、验证新目标、调用神经模型或分配新heldout，独立科学N为0。第一进程的更新发生于今日，不能倒填到旧任务原时间线上。

完整 prior 重算与 current 求解分别为2/2/1次，实际函数求值104/152/80，总336；枚举节点总621。外部公开 source 拷贝37、prior中的完整source拷贝32，是实际读取/校验工作量，不是69个独立样本。每次完整派生保留全部原public bytes与窗口；恢复比较完整对象与输出字节SHA一致，不能用状态摘要冒充原件。

三个 child 全进程CPU合计0.532255 s；内部计时subtotal 0.387783508 s已含于其中，不另加。runner到报告记账点CPU0.229872417 s，加子进程为0.762127417 s，runner wall0.714945020 s，明确排除最后报告序列化/写入/退出。外层实际等待并回收整个runner子树，CPU0.770377 s、wall0.768850983 s，包含后续报告/退出成本；外层记录自身CPU0.000731642 s单列。不得把这些嵌套数字相加重复计费。

所有child只获得固定十文件公开闭包及公开stdin。新身份SHA为729219444baa97f841554e9c710ec571aca64c97016764bcc0c85ef8c6028f2b，原七文件身份保持原字节。运行前后完整源码与声明runtime一致；完整原14观察capsule与旧archive SHA也未改变。声明的代码/数据边界不是OS隔离或native托管证明。

执行全套40个文件、360933原字节已封为 execution-v1-full.tar.gz，64090 B，SHA d589c50c5f464fb38701d6262c4f10f95af72db466dc29c55c0666c953dcbb03。COMPLETE-ORIGINAL-INDEX逐文件列出SHA/大小，归档内全部成员逐字节回读核对；包含原始三组stdin/stdout/stderr/launch/process、所有完整Artifact/HANDOFF、PLAN/RESULT、公开代码副本、完整13文件源码/协议zip和外层原流。RESULT原字节SHA为42e5d5efb647f09d24bce184052d8f1ae2e8a3d5c7e0ef5c449534d57af5bde6。

执行前一次格式命令错误指定不存在的 codex-rs/justfile，返回 `failed to read justfile`，没有修改源码；随后在 codex-rs 目录运行仓库实际 just fmt 正常完成，报告没有待格式文件。此纠正发生于三child启动前，没有重跑实验或覆盖失败请求。

本阶段闭合公开状态的真实冷迁移/更新/恢复工程接缝。仍未闭合：ToolObservation 经真实 native owner 当前来源授权、native Dataset构造、ModelUpdate/Artifact采用与正常入口的下一任务消费。所有产物继续 native_authority=false、qualified_risk=null、NO_ADOPTION；没有让公开descriptor自授CURRENT。强 ordinary adaptive 可使用完全相同算法；本结果不能证明七类Cell净收益或RSI。
