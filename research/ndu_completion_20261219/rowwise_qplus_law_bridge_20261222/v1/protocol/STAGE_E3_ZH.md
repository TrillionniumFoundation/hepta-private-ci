# E3：实际 owner、完整保存输出与收尾（SOURCE ONLY）

ownership.py 逐字复用 SHA `a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372`，不新写通用 owner。默认 SIGCHLD、单 waiter/线程、同 PID namespace、subreaper 与最初 ECHILD 均由原 prepare 检查。PID 只来自本次 Popen；waitid WNOWAIT 观察后才实际 Popen.wait，最后核 ECHILD 和空 adopted 列表。

科学根及 outer/child cache/output 在 H 正式启动前必须实际观察 absent；程序内再 create-only。固定 child 合作 900 秒、owner 960 秒、leader wait 5 秒、adopted wait 5 秒、final return 1010 秒、H supervisor 1020 秒；CPU 200%、内存 2 GiB、启动空闲至少 2 GiB、运行保留 64 MiB、最终输出最多 1 GiB。不是根据计划秒数填 actual。原 owner 对已创建组的 SIGKILL 收口保持原字节，5 秒项是 wait/drain 期限，不冒称新增 TERM 宽限实现。

collector 的事件先保存在内存，write/flush/fsync/close 异常永久锁存，不能向 Owner 回调传播而跳过清理。SIGTERM 标记失败并进入同一 finally；不对未知 PID 发信号，不自动另开 child。无新 child 时 output_complete 为假。实际 child 已回收、ECHILD/空 adopted 且 stream/journal 无错，才能标完整；科学失败可以是完整失败。

complete_outputs 只在实际 child 收尾后读取保存文件/JSON/gzip，禁止 NumPy、模型、q+、Fraction 或 law 重算。核成功 science 精确 113 文件和整树 SHA 清单；30 个 witness + 48×32 audit 的完整顺序、dense 实际返回、逐条成本、400998 次 q+ 返回、801894 次 reference 记录、59 次 NPZ 打开/58 个输入/1344 个旧成员、30 个 witness 全字节比较。48 NPZ 在此只 hash，不解数组；数学正确性不由这个结构读取升级为第二次独立数学审计。

每个 gzip 单行不超过 16 MiB、每卷解压字节不超过 128 MiB，完整 49 个流和结尾均核对原保存记录数/原始字节数。科学写入依旧按 D1 直接流式，所有 48 卷与失败前缀保留；不能为通过而删减记录或输入。

成功 outer 精确 119 文件：science 113 + CHILD_REQUEST/events/stdout/stderr/RESULT/MANIFEST 六件。final stdout 独立给已关闭文件总 bytes、hash inventory 后 wall/CPU；它在最终 RESULT/MANIFEST 之后计量，H stdout/终态仍在其后。RESULT 内 `before_final_artifacts_*` 是较早快照，不可冒充最终总时长。最终写入/hash/deadline 失败会使真实退出失败；根保存原 H request/start/terminal/read 的实际全包。

总体通过是 source/runtime/input 首末相等、worker/driver 成功、真实 child 0、owner ECHILD、完整日志/清单、真实 outer/H 0 的合取。每 seed 的增益判定独立，允许科学成功且 bridge 下界不正；全部负项保持。首错、timeout、unknown 或不完整不得换 key 重跑。当前本组三源仅静态准备，没有调用 Owner 或启动科学。
