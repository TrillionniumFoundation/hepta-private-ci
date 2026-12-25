# Desktop 第二次取消：续编译仍未完成

固定源是 `2bc9037ac0111337f283b1df22600023d3ea4415` 基线与 `981c81526e4d90fcb875896c36c4fcd432042898` 的 13 个生产覆盖文件，不是最新 main 门禁。

唯一续 helper `1a2a10c743a-d253-f3a3` 实际 cancelled / -15，timed_out=false。stdout 0 B、stderr 79,746 B 已连续收全，durable、terminal confirmed、双 EOF；两个 gzip 保持原日志字节，包含编译器打印的本任务目录。没有 Finished 或编译 error 行，包测试和 scoped fix 均未启动。0 tests 不是通过。

开始前与结束后均实际核对 10,673 个源码路径、13 个覆盖文件及工具链，身份相同。target 保留，同一目录 inode 未重置。两个时点均未观察到任务根内同 UID 活进程或既有 Cargo profile inode 的 kernel lock；这不是对所有进程或整个运行期间的排他性证明。

## 两次取消的共同证据

原 helper `1a2a0e659a6-d253-edbe` 和本次作业均出现精确匹配的 controller `process_cancel_intent` 及 `process_cancel`，后者 outcome_unknown=false。新 cancel-request 还匹配本 job 与私有 launch nonce。公开不包含 nonce 或原始控制器总日志。

这证明两个作业都经过相同类型的正常取消控制通路；不能证明发起者相同。记录没有调用者或理由，不能归因给用户、某个代理、SSH、并发编译、OOM 或配置。

本 job 的四条 unit journal 记录包括 supervisor exit 1（与 cargo -15 不同），CPU 2,369,417,002,000 ns、内存峰值 6,680,059,904 B、swap peak 0。未见该 unit 的 OOM/timeout 信息；没有执行全主机 OOM 调查。

## 保留的失败与继续条件

预检曾因过宽的“全部同 UID cwd 可读”条件拒绝无关服务；实际 exit 1 保留，未启动编译。修正到任务根和 Cargo 锁的时点范围后预检实际 0。日志封装还保留一次 nullable MCP 字段解析错误；修正后只重新组装已保存字节，没有重跑编译。

没有第三次重开同条件 helper，没有修改控制器、取消机制、信号处理或资源上限。现有证据不足以提出已验证的生产代码或配置修复。继续需要调用端提供不再对该作业发取消请求的执行窗口，并能关联、解释这两个已知取消事件；这属于执行协调，不是追加用户权限要求，也不声称该条件已经达成。

原缓存和所有失败证据保留。此前 d987 的 336/336 pass + 6 skipped 是不同固定候选的结果，不能替代本组合未完成的门禁。该时限/工作槽修复也不代表七 owner 真实客户端、动态候选绑定或完整费用事件账本已经闭合。
