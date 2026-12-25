# 残差递推八例：唯一执行封套候选

本封套只运行已停写的 `finite_residual.py` / `qualify.py`。固定 8 案例、108 命名检查、116 科学记录，不增加模型、随机数、优化器、旧资格重跑或运行时容差。当前只有源码、AST 与字节准备；尚无数值执行结论。

## 来源与启动

1. 科学五文件保持原候选字节；`SOURCE_FREEZE.json` 另外绑定三篇参考文稿、实际 Python 和完整标准库 `.py` / `.so` 清单及 libpython。消费根侧 `selected_qplus/assembly_v2` 的实际 metadata-only 结果，不另起探测、不把未执行的计划当元数据。
2. 规范化只将已保存元数据的 `resolved` 字段映射为 `resolved_path`。Python 使用已经解析确认的 `/usr/bin/python3.14`；NumPy RNG 的 11 个条目不属于本 stdlib-only 资格，保留原元数据身份但不导入或纳入数值依赖。执行时仍重新核每个被绑定文件的实际路径、长度和 SHA。
3. 三执行文件为 `collect_once.py`、原字节 `ownership.py`、本协议，另加 `EXECUTION_FREEZE.json`。Owner SHA 为 `a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372`，不重新实现所有权或修改 OS 管控。
4. 科学与执行两个实际 publication receipt 均须绑定对应 freeze，表明完整源码逐字回读、真实 `git ls-remote` 退出 0 且观察到该提交。执行 receipt 在冻结执行源码之后外部传入，避免自引用。不存在的 publication / runtime actual 字段不填成功。
5. 两个 Python 都用 `-I -S -B`，显式 `-X pycache_prefix=...`，且 `optimize==0`、`__debug__`。outer cache 是 staging 创建的空独立目录；child cache 必须事前不存在，由 collector 创建。封闭科学 / 执行目录不允许任何额外文件、目录、软链接或上传锁文件。

## 真实进程与预算

固定 H 请求为 rog、CPU 100%、512 MiB、nice 10、90 秒，唯一 idempotency key；科学函数只能由这一个受管 child 调用。Collector 初始校验、准备与打开日志不得超过首次入口后的 10 秒；child 的外部绝对 60 秒截止在 `Popen` 前锚定，等待只使用剩余时间，返回时再次保守检查。同一 child 的 `qualify.py` 还有自身 60 秒报警，不把启动后新计时替代父进程的绝对上限。

Owner 只在原 PID namespace / SIGCHLD / subreaper 条件核验后创建一个新 session leader。等待先 `waitid(WNOWAIT)`，随后始终依原 Owner 做一次已证实 group 清理尝试、真实 `Popen.wait(timeout=5)`、最多 5 秒收养子进程清理并要求最终 `ECHILD`、空 observed 列表。即使一次清理失败，后续真实 wait 与 drain 仍分别尝试。运行中阻塞 OS 操作不被描述为任意可抢占；90 秒 H 终态是额外的实际外部边界。

任何日志 write / flush / fsync / close 错误永久锁存，事件记录错误不阻断 cleanup。collector 在 85 秒前完成最终输出检查；外部 90 秒终态仍必须单独观察。内层 JSON 的 `passed` 或 `SystemExit` 不能代替 H 的真实退出及两个 EOF。

## 成功条件与失败证据

- child 真实返回 0，未超时，Owner 最终 `ECHILD` 且没有额外被收养子进程；日志均已关闭，任何 I/O / 收尾异常均不得成功。
- 科学与封套首末固定文件身份相等；科学完整 manifest 逐文件相等；RESULT 的 8 / 108 / 116、PLAN 实际工作计数、空失败项及 publication 身份同时满足；records 原件有 116 行。封套不重新计算有理例题。
- 保留 child 完整 stdout / stderr、事件、CHILD_REQUEST、科学原件、首末身份、封套 RESULT / manifest。H 原 request / initial / status / 完整 read / 两 EOF 在外部采集，不能由 collector 自证。
- 早期参数、来源、目录或 journal 打开失败可能尚无 RESULT / FIRST_FAILURE；末期保存或 stdout 失败可能已有科学 `passed` 文件，但只要真实外部退出不为 0 就不构成成功。保留所有已创建部分目录和原始双流，不改阈值、不自动重跑、不用占位文件伪称已执行。

## 准备边界

`prepare_freezes.py` 只处理固定源码和实际元数据字节，不 import 候选，也不枚举有理案例。它分科学 freeze、执行 freeze 两步；第二步必须消费根已真实发布的科学回执。最终 READY_REQUEST 还需根实际发布执行 freeze 后填入执行回执路径 / SHA。不得为了填空构造假退出或预先声称 runtime-extra 已存在。

创建 source / execution / references 用 create-only 普通文件复制；传输工具只能写 transport，不能在封闭目录留下 sidecar。当前 source-only 阶段不创建 provider 作业、不改变旧 UNKNOWN 作业、不安装依赖、不改系统设置。
