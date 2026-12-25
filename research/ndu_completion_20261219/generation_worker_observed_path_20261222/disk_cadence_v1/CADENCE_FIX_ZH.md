# Worker v6：完成时刻采样与真实管道有限资格

## 固定范围

仅修改原 owned_command 的磁盘回调调度、回调截止时间及回执计量。
原 argv/环境、Popen 单进程组、非阻塞双流、原字节 SHA、wait、
waitpid/ECHILD、组观察、必要 SIGKILL、五秒 cleanup、EOF 和落盘保留。
从 child.wait 至 report 构造之前的生命周期区间逐字相同。
这不是新的 Owner；当前没有运行新资格。

v5 H 1a2ac9afafe-d253-255a5 的六个 profile 测试完成，
第二次 worker-host 编译因 absolute_deadline 失败。
原 returncode=-9、group_absent=false 保持。
原完整 RESULT 的最终完整磁盘采样为 8,407,155,551 B；
失败发生在第 40 次采样，最终完成第 41 次。
旧回执没有完整扫描耗时字段，本稿不回填。

## 改变与不变量

旧循环在扫描之前保存 now；扫描用时超过一秒时，
下一轮可再次扫描，每轮仅一次 drain_once。
新代码从回调完成起计十秒；达到间隔才调用同一 meter.sample。
跳过回调不算采样。回调收到当前真实 command deadline，
不再隐式使用 meter 的全任务缺省截止。

同一 meter 的完整样本可跨命令提供间隔起点；
入口核完整标志、单调时钟、源根及完成时刻。
回执分列 carried_source、当前尝试/返回/接受次数、
当前扫描用时、最小开始间隔及最新完整来源。
当前命令没有返回新样本时，其峰值必须为 null，
不能将旧值登记成本次峰值。

生产 v6 仍须单独冻结完整七根、全局预算与现态观察。
采样不证明连续限额或原子快照；两次采样间仍有未观察增长。

## 六项事前案例

D01：原 owner，实际每流 2 MiB，child 读取真实管道容量并要求每流≤1 MiB；
回调读取真实普通文件，控制延迟 1.05 s。
原四秒命令应在 stdout 完整前拒绝；首错/前缀/收尾保存。
D02：新 owner，同一 child 和延迟；八秒内核两流全部字节。
D03：child 持续十三秒输出；至少两个完整样本，
相邻开始距上次完成至少十秒。
D04：同 meter 先完成一个样本，再运行四秒小命令；
当前新采样零、峰值 null，明确携带旧样本来源。
D05：实际命令仅 0.4 s，回调控制耗时两秒；
同一截止必须在回调内触发，实际部分费用保留。
D06：未来完成时钟的反例，Popen 前拒绝，
不虚构 wait/ECHILD 或进程组消失。

控制延迟用于检验调度，不是七根扫描性能估计。
既有 receipt8/finish5/proc6 不替代这六例的新执行。

## 有限合同

H 90 s、512 MiB、CPU100；源内工作70 s、收尾和 stdout 后80 s。
六次 owner 调用，正常预期五个真实 child、三个正常返回。
每流3 MiB；每个 meter 最多16次尝试，目录最多16普通文件/8 MiB。
源/运行时 bootstrap 读取保留64 MiB/256次门。
输出最多64 regular文件/16 MiB；metadata累计写入2 MiB。
正常库存36 regular文件，manifest不包含自身。
完整双流/独立receipt/失败前缀保留；任一谓词失败即非零。
固定 Python 与五源码首末全字节核；无 Cargo/模型/下载/新 Rust 测试。
Root 唯一派发，所有本次实际值仍为空。
