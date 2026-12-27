# all147 本地首次科学执行封套独立静审

本次只全文静读恢复后的 run_once.py（26,154 B，95311a55c6f2868eea9b3ef835167618722e045bfe45d72b07eaba4d207b3866）、scientific_entry.py（15,330 B，b165d9b42167899d1b67fee992e8eb97fe49ada10a34e85b874b1d4ecd44b898）、方法与原 venue diff，解析最终 recovery-v2 READY/协议/封套，并逐完整 SHA 核对外层声明原件。没有 import 科学模块、调用其函数、运行目标、求逆像、创建候选或启动子进程。首次读旧目录真实返回 FileNotFound；源恢复后才完成全文审阅，未据缺失推断任何任务重跑。

## 结论

未发现阻止此唯一冻结本地请求的新增封套问题。结论限本文的生命周期、资源继承、来源绑定和失败留存；不是目标实际通过，也不重做已审数学。

父层在 fork 前为 CPU soft 8 / hard 49，默认 SIGXCPU 行为保留；唯一 Popen 的 preexec 将子 hard 降为 46、soft 45。Popen 返回或抛错的 finally 都只将父层降为 8/10，避免子进程继承 hard10 后试图提升到46。AS 父子均1GiB，父 NOFILE128/子64，FSIZE4MiB，CPU0/nice15；每个值都是各自进程限额，不能冒称父子聚合 CPU 硬上限。父95秒报警、子60秒报警和父独立60秒监测分别保留，收集/manifest成本不伪装在 child wait4 CPU 中。

正常路径仅一处 Popen。独立 os.wait4 原 pid 保留 raw status 与完整 rusage；返回码0仍须 entry、worker、post-collection/no-denial/source/runtime门全部成立。launch intent / Popen returned / actual worker result 分开，Popen 异常或终态未观察仍是 unknown，不把管理层或控制器成功当科学成功。parent alarm/timeout 仅信号自己的进程组，无其他任务或旧云 mutation。

stdout/stderr 各保存最多262144字节的实际前缀。超限标记并停止；monitor 异常后的未读管道不冒称完整，完整性字段与错误共同判定。此前流保存在控制器内存直到 child结束，随后落盘，符合原 child collection 要求 control 尚为空的顺序。硬杀或执行器丢失仍可能阻断最终落盘，源没有声称消除这种风险。

## 原字与留存边界

child 原18模块/59输入、固定147族与319状态保持原字。真实 origins 的 ModuleType + compile/exec 顺序与固定依赖一致，audit 前已装必要stdlib，结束包括 collection 后再核所有原件、单线程/资源和零 denial。数值源与两份旧 archive 只是已审冻结输入，旧云 source-bound wrapper0 记录与旧业务/PUT UNKNOWN分别保留；没有通过本地执行释放、补写或重发旧云对象。

四个原输出 part 由 child 已有 evidence_parts 恰一次生成。parent 仅逐成员比对原件、CRC/大小/完整 hash，不重编译 trace 或重建四 part。每件4MiB、原 collection raw18MiB；新的 local physical manifest 同时计原文件和已存在 ZIP副本，<=80件/40MiB，不把压缩副本漏账。parent最终 receipt/manifest不声称是 cloud官方attestation；两个 CLOUD_* 兼容文件都显式 is_cloud_receipt=false。

原 F64/RN 全域结论、95/52族资格、全状态 inverse 和原 NDU 结论仍依赖既有数学和此次实际结果。parent 的 direct_target_or_native_calls=0 仅指父层；child实质精确算术必须按未变 worker 计账。after-only Q56 比较不在 supervisor 内，不能自动增加其预算。

审阅过程不执行故障注入、kill试验、科学预跑或许可外的重试。所有原件实际字节核查见 BYTE_IDENTITY_REVIEW.json；最终启动由 root 独占。

