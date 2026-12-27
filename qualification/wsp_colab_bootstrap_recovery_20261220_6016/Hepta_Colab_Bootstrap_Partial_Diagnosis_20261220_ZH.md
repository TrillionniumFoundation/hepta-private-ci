# Colab 启动诊断：找到调度与内存回收等待，原退出状态仍未知

2026-12-20。原诊断只启动一次，没有重启或重跑。恢复后找回六个原始执行文件和四条 /proc 采样；没有 DIAGNOSTIC_RECEIPT.json，也没有可恢复的原 session。不能声称该 controller 或 child 正常结束、触发外层 timeout，或完成输入检查。

## 原始证据

CHILD_PID.json 证实原 controller 确实取得 child PID 6，Popen 在 0.39843213700078195 秒后返回。所有采样都指向这个原 child，Threads=1、CPU affinity=0、nice=15。没有在恢复后的新 namespace 重新查询数字 PID 6，以免把复用的 PID 当作原进程。

| 采样开始 wall 秒 | 状态 | schedstat CPU 纳秒 | runqueue 等待纳秒 | wchan | stderr 字节 |
| --- | --- | ---: | ---: | --- | ---: |
| 0.4213442370019038 | R | 39,315,684 | 1,366,275,200 | 0 | 0 |
| 2.341995645001589 | R | 45,320,794 | 1,829,089,005 | 0 | 0 |
| 2.844207728001493 | R | 51,879,934 | 2,027,575,771 | 0 | 0 |
| 3.3480026590004854 | D | 65,433,260 | 2,932,873,256 | reclaim_throttle | 0 |

首尾 schedstat 差值为 CPU 26,117,576 纳秒、runqueue 等待 1,566,598,056 纳秒、15 个时间片。各 /proc 文件是顺序读取，表中的 wall 只在整次 sample 开始时取值；不是原子快照，也不是每个字段的精确读取时间。因此不拿这些值计算精确 CPU 占比或把全部剩余 wall 归因给 I/O。

四次 I/O 计数均为 rchar=7532、syscr=12、read_bytes=69632、wchar=0、syscw=0、write_bytes=0。最后一条观察中的 VmSize=17588 KiB、VmRSS=3332 KiB。第一条 Python marker 尚未出现在任何已保存的 sample 中；恢复的两流也都是零字节。缺失 marker 只能说明未观测到成功写出，不能把没有 fsync 的中断窗口解释成完整执行历史。

原始 PROC_SAMPLES.jsonl 为 5559 字节，SHA b237afa0f53011f65cb9076dcfb3106843099b53b15a895c06d764ce1e5431cc。CHILD_PID.json 为 70 字节，SHA 16baa624b42be15d1c756bdd7f73be3cdd71f8518ba1afa4c66215a4b0ea3425。完整派生记录在 bootstrap_reconciliation_v1/RECONCILIATION.json，SHA f4c6050f27bf55f2334b3c9083da65b27c77979014a21b86eb2879365aaa80f0。

## 可以明确定位到的阻塞

这次观察确实记录到了 runnable 调度等待，随后有一次 D 状态、wait channel 为 reclaim_throttle。Linux 官方 schedstat 文档把第二个字段定义为 runqueue 等待时间；上游 mm/vmscan.c 的 reclaim_throttle 是回收路径中的不可中断等待点，可因写回、拥塞、无进展或隔离页等不同条件触发。[调度统计文档](https://docs.kernel.org/scheduler/sched-stats.html)；[上游 vmscan.c](https://github.com/torvalds/linux/blob/master/mm/vmscan.c)。

因此，本次可确认的等待属于运行环境的调度和内存回收路径。没有原测试 body 的调用，没有 Fixture，也没有新训练、head 或科学计算。不能据此断言某一条 Python import、某个 pin 文件或 Fixture 逻辑存在缺陷；同样不能确定 reclaim 的具体 reason、物理主机是否整体缺内存、哪个 cgroup 受限、或哪个存储设备导致等待。上游源仅解释符号类别，不冒充已逐字校验实际运行内核的实现。

原 child 记录的地址空间远低于 256 MiB 的进程上限。这不等于宿主机或执行环境没有内存压力。先前两次 timeout 没有这些 /proc 证据，不能用此次 reconnect 或 reclaim 观察改写它们的原因。

## 断链与恢复状态

工具收到 BOOTSTRAP_CONTROLLER_ENTRY 后，三次原 session 轮询仍显示 running；随后 exec-server transport disconnected，45 秒恢复失败，环境先 reconnecting、再 offline。恢复后，原 session 18075 返回 Unknown process id。退出码、完整运行 CPU 和结束时间均为 unknown。configured 外层 timeout 30+2 秒不是观测到的实际终态。

恢复后只读快照报告 kernel release 6.18.64、MemAvailable 6198296 KiB、SwapTotal=0、累计 oom_kill=52。这是后来的新观测，没有对应旧 baseline，既不能证明原进程被 OOM 杀死，也不能解释之前所有 timeout。旧 PID 没有被重新查询。全部 48 个冻结输入重新核 SHA 均未改变。

断链期间，曾尝试用正常 h.binary_write(absent) 保存一份小事件 JSON，写入和首次只读确认均返回 MCP Internal error。恢复后的一次正常 file_info 报该路径 FileNotFound；没有重试写入。现在原工具观测已在本地恢复目录保全，并随完整证据包保存。

## 最小后续修正

现有证据不支持修改生产 stage-inspect 的功能逻辑或扩大科学预算。必要修正是把功能验证的启动可观测性移到最早入口，并在稳定的执行环境里继续尚未完成的原六项：保留第一条 stderr marker、controller 的实际 PID、每项 started/completed 记录和已有 CPU/AS 限制。下一份续验必须明确是新的功能调用，保留旧失败与未知状态；不重复已经明确 ok 的两项，也不重复旧 15/7 测试。

不再重跑这份 bootstrap 诊断。若要换控制执行 host、核、nice、存储位置或 wall 上限，需以这次实际等待证据为依据，单独冻结具体运行合同并审阅；不能把它伪装成同一 profile。只增加日志不会解决内核回收等待，环境恢复后的快照也不保证下一次调用必成功。

六项资格仍未完成，生产控制版本未安装，原云端科学任务状态未改。发布准备可使用已有 h.binary_write 的 expected_version 接口，在资格完成后携带现场版本登记 schema 2 control；没有自制 registry 覆写器或对未知 job 的 release/retire 操作。
