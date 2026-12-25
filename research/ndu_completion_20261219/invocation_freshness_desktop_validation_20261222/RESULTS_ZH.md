# Desktop 构建取消：实际结果和有界归因

固定研究基线为 2bc9037ac0111337f283b1df22600023d3ea4415，覆盖源为已发布 981c81526e4d90fcb875896c36c4fcd432042898 的 13 文件。本次是新的 desktop 验证配置，不等同于既有 ROG 结果，也不称最新 main 门禁。

## 实际结果

唯一 helper job 1a2a0e659a6-d253-edbe 收到权威 cancelled / -15；timed_out=false，输出完整、持久并且终态发布已确认。stdout 为 0 B；stderr 为 71,439 B，SHA256 ff805d08bf97ddfb13c3daa99914490a3c23927e979c1d3e2a75c200c08069d5。原 H read 的十六组字节范围连续，hex 与 UTF-8 文本相等，末次双 EOF 与终态字节数一致。

日志未出现 Cargo Finished 或编译错误前缀，末尾仍在编译依赖。该观察不能代替编译成功。没有启动包测试或 scoped fix，没有新 key 重放构建；中间 target 产物保留。

独立 after_helper 只读任务 1a2a0f76525-d253-f09d 实际 succeeded / 0。10,673 个路径、13 覆盖文件与开始前相同；source_digest 为 eb1838289e8e058cbdf597336adea20a07605ab454b1e7482a7851663e1bdea4。固定 nextest 0.9.111 文件不变。after_helper.json 为 3169 B、718144d2a80eaf86438977de97d54c69762b4a6a34ebd63360164fb82a0eacd2。

## 取消证据

只读观察任务 1a2a0f8ce30-d253-f0e2 实际 succeeded / 0，输出完整。原 job 的 cancel-request.json 存在，117 B、e04b0ab39d1d61333f0444a3cb563e53058f4a9405e0cb4cc89ba2dfcd2f5431；原始文件的 job 与私有 launch 绑定均匹配。其 at_unix_ms=1797996852903，比正式终态 1797996853064 早 161 ms。该文件只有时间、job 和私有绑定，不包含 caller、request actor 或理由。

实际原 runner.py 为 40463 B、65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1。353–358 行的 SIGTERM/SIGINT 回调仅设置 cancel_requested；712–721 行对自有 child process group 发终止并等待。该 runner 不创建或读取 cancel-request.json，故不能把 marker 当作 runner 自己记录信号发送者的证据。

同一 systemd Invocation 的 journal 保留开始、supervisor exited status=1、unit exit-code 与资源摘要。资源摘要为 CPU_USAGE_NSEC=1926485568000、MEMORY_PEAK=6260469760 B、MEMORY_SWAP_PEAK=0。supervisor 的 exit1 与被监督 Cargo 的 -15 是不同层的退出，不能互换。

本次精确 unit / PID 和时间窗查询未显示 OOM、parent-death 或 shutdown 的归因事件；不由此证明这些机制在整机范围不存在。已经回收的 unit 当前 not-found，其默认 Result=success/ExecMainStatus=0 也不是原任务成功证据。

## 仍未知与恢复边界

取消的调用者或触发机制仍未知。该 agent 没有调用 process_cancel 或发送终止信号，但这不等于证明不存在其他已授权调用者。需要原 H controller 的精确审计事件或其它直接来源，不能从 -15、cancelled 标签或 marker 猜测是用户、编排器、OOM 或父进程退出。

已保留源、配置、锁、编译中间产物及所有工具回包；尚无修改系统服务、容量或认证的动作。只有在具体原因得到修复，或得到可续一次的明确条件后，才继续同一固定源码验证目标。本记录不把取消当作候选代码失败或通过。
