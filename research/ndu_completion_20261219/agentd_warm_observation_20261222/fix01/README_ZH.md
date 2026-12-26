# Agentd 失败构建的只读观察执行源

本包提供一个真实可由 Root 审阅、补齐原件身份后运行的 Python 入口；当前没有执行。它不启动 Cargo、不清理 target/cache、不修改旧源码，也不授权随后暖构建。

## 固定依据与当前边界

原任务为 rog/1a2b0e9a25c-d253-2cbe5，运行目录为 `/home/qian-qi/.cache/ndu-agentd-neuron-install-qualification-282018167c22-v1/run_v1`。Root 已完整读取 RESULT（1,301,346 B，SHA256 fb4e0ee1657fe99d65e4d44c6ad7ad21179c667b3786e67538b8017ca5773962）：准备完成、编译被原绝对期限关闭、0 测试；compile returncode=-9，wait/ECHILD/双 EOF=true，而 process_group_absent=false。原 receipt 没有 PID/PGID 字段。本包不会补造这些字段或回写旧失败。

Root 当前对精确原 unit 的 system/user 观察均为 not-found/inactive/dead/MainPID=0，InvocationID 为空，未返回 ControlGroup。执行时消费 Root 保存的完整 raw packet 和显式标准化投影；该投影是 Root 的来源绑定，不冒充对未知 MCP schema 的自动解析。观察时间必须由 Root 填入。unit 不存在不证明改组或改变 cwd 的后代不存在。

## 执行顺序

1. 完整核对五件固定源码、approved AUTH 和四项计划身份，再在新观察根下 create-only 建立 run_v1。
2. 读取原失败 RESULT、完整 OUTPUT_MANIFEST，以及清单中的每一个直接输出；原编译 receipt/argv/stdin/stdout/stderr 实际直接位于旧 run_v1，而不是 commands 子目录。读取原九源、原 freeze/AUTH 和十一外源，核全量 pin 和原保存 metadata。
3. 两遍核 workspace 的全部 10,492 成员、110,705,193 B；两遍核 private cache 的 2,268 主文件、343,508,292 B，并沿原十对链接合同读取必要 alias。非 pair metadata 仍对旧 private_cache_after 核同。缓存额外生成项只登记元数据，不能被称为完整内容认证。
4. 两遍记录 target/tmp 的全部有限元数据。所有目录句柄不跟随链接；只保留原精确 source/cache LICENSE 链接规则。target 的内容未逐文件哈希，稳定元数据只是当前有限观察。
5. 用两次有限 /proc 快照包围这些读取。最初只读取 stat 身份与 cwd 链接；只对 cwd 在原任务根下的进程、其当前进程组和本次观察到的后代读取 fd/fdinfo/maps 的任务域投影。没有原 PID/PGID/cgroup 的假前提。不读 argv、environ、进程内存、凭据或通过 fd 引用的文件内容。
6. 完整核旧 run 顶层成员集合，复读所有固定输入并保存新观察结果。输入、源、cache、target、tmp 与进程范围的完整性分开记录。

## 结果如何解释

exit 0 只表示有界读取完整结束、固定输入首末身份同。完整观察到 target/current cache metadata 差异或相关活动进程时，比较结果会保留；若遍历中断则保留已读前缀，不能称完整。有限暖构建前提字段为 false。未匹配到的进程、不可读取 cwd 的 PID、采样之间新建或改组的任务都不属于“已证明无写者”。所有结果的 warm_permission 恒为 false。

活跃域 A 是四个分别计时的清单与旧清单覆盖证据之和，不是原子全域快照。记录原 L=12 GiB、G=L−A、F≥G+2 GiB 的数值关系；真正暖构建前仍必须新做完整同域 scan、当前 compiler/cache/source guard，并单独批准。两次 free 观察不是连续或每秒监测，更没有空间独占保证。

## 资源与失败

H 180 秒，工作 150 秒，收尾 170 秒；1 GiB/CPU100；应用受控读取 2 GiB/200,000 次，metadata 1,000,000 次，open 600,000 次。新证据总 96 MiB、单件 32 MiB。完整成功路径按所有已列字节上限得到 1,925,385,728 B，低于 2 GiB，余量 222,097,920 B。调用次数、PID/目录/文件上限是共享的硬界，不保证各独立最大值能同时完成；先触界就保留失败，绝不自动扩帽。

每个源或固定 cache 文件使用 O_NOFOLLOW 和逐级目录 fd，完整 SHA/EOF 与读前后 metadata 相等。读取不使用内容替身，源码与 archive 不复制。新输出逐件 create-only、fsync、完整读回。失败保留已有 snapshot 前缀、首错、计量；若收尾本身超帽/失败，stdout 保留原首错和 late_error 以及已保存输出 pins，不伪称完整 RESULT/MF。

atime 未作为只读稳定性身份；Linux 可能因读取更新 atime。本包没有写旧文件的系统调用。

## Root 唯一待填内容

固定源码为 4 payload＋freeze，共 64,302 B。另有两个实际输入：approved AUTH、UNIT_OBSERVATION。AUTH.template 的批准与实际 publication/MF/unit pin 均未填；UNIT 模板只有 Root 已报告的投影，时间及三份 raw 原记录为空。Root 补齐真实原件、正常发表身份并全字节物化回读之后，才能把完整批准 SHA 填入唯一请求。不能把模板中的空值当实际，也不能复用旧输出根。

旧 v1 合同的 commands 路径笔误和不存在的 PID/PGID 前提已在 OBSERVATION_PLAN.contract_revision 显式更正；旧不可变原件保留。本包的程序尚未执行，也没有制造新的资格案例或环境成功声明。

## 执行前 FIX01：晚期输出关闭错误

旧索引 4f877bf35b3966d31b3a0ecf8581314c0a5eee84 保留，尚未执行。独立静审发现输出前检查 CLEANUP 不能覆盖随后 put/readback 的关闭异常。本修订在每次 put 完整收尾后检查新增关闭错误，且成功 stdout 前再核全部 CLEANUP；任一异常都使退出失败。已有首错优先；若原始写入或读取先失败，随后关闭错误另存，不能覆盖原首错。已完成写入的原件和前缀 pin 保留，不覆写先前 RESULT。所有路径和数值帽不变，本修改没有运行故障注入或候选程序。
