# 319-state catalog V2：真实 preexec 失败与 target-entry 未执行的独立静审

## 结论

原 V2 唯一请求失败，不能记为数学资格通过。原 `PROCESS_RECEIPT.json` 中 `unknown_launch_outcome=true`、PID/returncode 为 null 均逐字保留。基于本次保存的精确错误字符串、已固定父源码、与官方 v3.12.16 完整原字相同的已安装 `subprocess.py`，以及同版本官方 C 控制流，可以另行得到更窄的派生结论：本次创建了 fork 子进程，但在 preexec 回调中失败，经 error pipe 报回父进程并被内部等待；目标解释器的 exec 分支没有到达，因此本任务 scientific_entry 和 catalog worker 没有执行。

这不是仅凭“没有 ENTRY/输出文件”得到的结论，也不是把原始 unknown 字段改写。它采用正常、未被篡改的固定 CPython 运行时语义；没有声称对安装的 C 扩展做了可重现构建或机器码形式证明。

## 原始事实

- 根节点只发出一次原请求，原工具 chunk `f314cf`，exit 1。
- Popen attempts=1；异常原文为 `SubprocessError: Exception occurred in preexec_fn.`。
- 父封套未拿到 Popen 返回对象，所以其外层记录没有 child PID 和 child returncode；这不表示没有 fork 子进程。
- 原 stdout、stderr 均为0字节；没有 ENTRY_RECEIPT 或 scientific 目录。
- 原 waited-child RUSAGE_CHILDREN 增量：user 0.001117秒，system 0；Popen阶段 wall 0.0023532090017397422秒。
- 原父进程终结前后源码/输入读回成立；原 archive 189,528 B，SHA `4e1492f89d039813d66f8ec78eca994e5ccd3d4f9256add71dae1ee5a4124497`，全部 actual/frozen 成员已独立逐字对齐。

本次异常发生在 Popen 构造器内。封套中通用的成本标签写着 Popen.wait；实际失败路径由 CPython `_execute_child` 自己执行 `os.waitpid`，封套外层 `process.wait` 分支没有被调用。仍然成立的是 RUSAGE_CHILDREN 的已终结并等待子进程前后差值；本报告不把该标签当作执行过外层 wait 的证据，不伪造已经丢失的内部 PID/退出码。

## 已核源码身份

| 原件 | 字节 | SHA256 / Git blob |
|---|---:|---|
| 已安装 subprocess.py | 88,747 | `85d29b2bf0249f5436838298c9a60ee93508b1102e9ac43b001f8a7e7ae8f375` |
| 官方 v3.12.16 同文件 | 88,747 | Git blob `881a9ce800ae998793ad752c1593e6e9fed9e57f`，与已安装原字完全相同 |
| 官方 v3.12.16 Modules/_posixsubprocess.c | 42,634 | `eb1074585ce62af638d15680bd13ba99aab25c9b6cbed7ac88ae21b60f060f3b`；Git blob `35ea2ac306a3e6614cad3dc59dda99d36dfa41c5` |
| 安装的 _posixsubprocess 扩展 | 29,576 | `cf8aeb5f3507b1dd0e4e5df6cf07486d7a66a722ec9fdf28c725720004c2731b`；错误字面串出现一次 |
| 本次解释器 ELF | 13,363,368 | `ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796` |

全部本地/官方源码均完整保留。Git blob 比对用于普通文件身份核验，不是对版本号相同作内容相同假设。扩展二进制只读取和哈希，没有重新加载、fork、反汇编执行或模拟旧请求。

## error-pipe 控制流

1. 本次提供了非 None 的 preexec_fn，且 close_fds/start_new_session 有明确值，因此已安装 Popen 走 POSIX `_fork_exec` 路径，不走无回调的 posix_spawn 快路径。
2. 官方 C `child_exec` 先调用 preexec_fn。如果返回 NULL，设置上述精确固定错误文本，清零 errno，并跳转到 error；此跳转位于 execve/execv 循环之前。
3. error 分支把异常类型和文本写入专用 error pipe，返回到外层 fork helper；后者退出。目标 exec 循环被跳过。这里不采用源中推导的退出常数去填原 receipt 的 null returncode。
4. 已安装 Python `_execute_child` 收到非空 errpipe_data 后，先对自己的内部 child PID 执行等待，再解析 exception name / errno / text，最终把同一文本以 SubprocessError 抛给调用者。
5. 父封套的 `process = subprocess.Popen(...)` 赋值只有构造器成功返回才发生。故内部已拥有并等待过 child，而外部 process 仍是 None，恰好解释原 PID/returncode null 与 rusage 非零的组合。

因此，普通受信运行时语义下可把本次 scientific dispatch 派生判定为0。旧封套的更粗泛 unknown 标志仍是不可变原始证据，后续用本报告的分层解释补充，不覆盖。

## 限额继承缺陷

父程序先把自身 CPU hard 限额设为10秒。fork 子进程继承该 hard 限额；preexec 回调第一个操作却试图设 CPU soft/hard 为20/21秒。普通权限进程不能把已降低的 hard 限额抬高，此请求与父限额不相容。官方 Python resource 文档明确说明该约束。

原 C error pipe 不传回 preexec Python 异常的详细 traceback，因此不能声称已经观察到了内部具体 ValueError/errno。能够确定的是回调在 exec 前失败，而源码中第一个 CPU 设置具有明确的继承冲突。这是本准备的设计遗漏，不是数学核或原数据的负结果。

## 合理的后继边界

保留旧 claim、旧 key、旧源码、全部原件和0.001117秒实际子开销；不重投 V2。只准备显式新 V3，固定同一十二输入、全部九模块、十个域节点、两law、638个 R3 等式、全部合法动作、六BFS及完整 gold。拟将 child CPU 降为7/8秒，worker 合作 CPU 降为6秒；父8/10、AS、文件、wall等原上限不提高。加纯元数据的继承层级检查，要求子hard不超过父hard，在新 Popen 前拒绝不相容封套。

新合同仍可能因更严预算失败，不承诺成功；不会据此删除检查、换数学目标或偷偷续跑。本次静审没有启动新 fork、测试、目标 entry、Fraction、DAG/BFS、head、Actor、模型或优化器。

## Primary sources

- [CPython v3.12.16 Modules/_posixsubprocess.c](https://github.com/python/cpython/blob/v3.12.16/Modules/_posixsubprocess.c)：本次完整 Git blob 保存于 runtime 目录。
- [CPython v3.12.16 Lib/subprocess.py](https://github.com/python/cpython/blob/v3.12.16/Lib/subprocess.py)：完整官方原字与安装文件相同。
- [Python 3.12.16 resource](https://docs.python.org/3.12/library/resource.html)：setrlimit 的 hard 限额约束和 RUSAGE_CHILDREN 定义。
- [Python 3.12.16 subprocess](https://docs.python.org/3.12/library/subprocess.html)：preexec_fn 与启动前子进程异常的语义。
