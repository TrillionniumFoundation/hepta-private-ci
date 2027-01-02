# 精确解释器部署与 held 34 项控制准备 V2

本包仍为 SOURCE_ONLY。它接在已保全的两次不同 Actions 观察之后：原 24 控制入口在解释器复合文件门处拒绝，未进入 owner 或控制子进程；随后独立只读诊断确认了新 runner 的具体属性。这里准备一次新 namespace 的部署与控制入口，不重试旧 run，也不改变原 V1 61 件源码。

## 1. 修复限定到哪个对象

唯一可修改对象是：

- 路径：/opt/hostedtoolcache/Python/3.13.18/x64/bin/python3.13。
- CPython 3.13.18、Linux x86_64，真实与有效 UID 均为 1001。
- 17,752 B，SHA256 5d782b88e6d48cc376d3e4b890539876ccaf7235acb1a265b7880ba471432cba。
- 普通文件、nlink=1，且当前运行的 /proc/self/exe 与打开的 FD、路径 inode 一致。

新诊断 run53218368810 的 mode0777 是它自身唯一不满足原 no-group/other-write 谓词的属性。原 run53217020192 没有保存逐项 stat，不能把新 runner 的观察回填成旧运行根因。

helper 先完整核验与保全原 17,752 B 和 stat，再仅通过该已打开 FD 清除 0o022：0777→0755。如果本次已经是同一身份的 0755，则零次 chmod。其他 mode、路径、内容、所有者或版本一律拒绝。最多一次 fchmod，无自动重试或回滚到 0777。

修改后再次保存全部二进制字节与 stat，并调用原 acceptance_common.read_exact(system=True)。这个严格函数逐字未改；scientific writable 文件、source、输入、generation 与 ownership 门也未放宽。父目录只观察，不 chmod。它们可能仍是 0777，因此可信范围是固定官方 setup 来源和临时 managed runner，不是全系统、标准库、动态库或多租户 OS 证明。

## 2. 单次调用与计数

新 Actions 名称空间为 pft971240-held34-actions-v2。只由 Root 新提交本目录的 CONTROLS_ACTIONS_ADMISSION_V2.json 触发，attempt=1。模板所有授权布尔仍为 false。

entry 在解释器读取之前创建新的输出目录。部署成功后，它只作一次 os.execv，把同一个 PID 交给冻结 owner；owner 仍只 Popen 一个控制子进程，并使用原 Linux subreaper、/proc children、pidfd、wait4 和清理合同。没有不支持这些 OS 接口时的宽松后备。

| 阶段 | 固定数量 | 接口范围 |
|---|---:|---|
| 原控制 | 24 | 原两源逐字不变；15 返回、9 预期拒绝 |
| 新 raw 保全控制 | 10 | 真管道、Sink、文件与 ArtifactStore；进程终态/cleanup 为明确 doubles |
| 合并入口 | 34 | 原 24 成功后再调用新 10，完整记录分别保留 |
| 模型、HIA helper、ELF、geometry | 0 | 此控制入口不具备相应授权 |

新 raw10 控制不能冒充真实 helper wait4。owner 自身对唯一控制子进程的 wait4 则是真实成本观察。V2 source 对“完整文件库存”和“完整管道捕获”的修正来自独立 held-generation V2 包；本包不再改那 50 件已冻结源码。

## 3. 资源与失败保留

部署准备主段 15 秒，最终保留最多额外 5 秒；CPU 软 5 秒、硬 15 秒，AS 512 MiB。owner 保持 20 秒 + 5 秒清理、CPU10/15、AS512 MiB；控制子进程 AS256 MiB，单 CPU、nice≥15。entry 与 owner 通过 exec 共享 PID，所以进程硬 CPU15 秒包含 entry，不能把两个数字相加当新的宽限。

owner 的 actual 目录仍 ≤8 MiB；新固定部署前缀 ≤2 MiB，两者记录门合计 ≤10 MiB。shell 另保存 entry/owner 的完整 stdout、stderr 和返回 exit code，artifact 预留 24 MiB；这不是文件系统硬配额。每次保全调用还有独立文件 cap。源码和这次部署前后完整解释器二进制均保留。完整原 24、新 10、combined JSON、各段 stdout/stderr、所有失败文件、owner receipt 不互相替代。

ENTRY_HANDOFF 是记录截止时的 exec 意图，不能单独证明 owner 或 child 已经启动。只有 owner 的终态、完整结果和实际收取才能接受控制。部署异常保留 chmod attempted/returned/postcondition；不得把尝试过的权限修改写成未发生，也不得在缺少后置校验时继续调用控制。

shell 在 Python 入口前新建独立 launcher 目录并打开 stdout/stderr，返回时先写 exit code；因此 RUNNER_TEMP 的原目录谓词拒绝不会因 Python 尚未创建 output 而自动丢掉这三个原件。它不 chmod 该父目录。若连 shell 目录也无法创建，仍只能保留工作流日志。新入口另会尽力独立写完整失败 JSON 与 stdout。导入前失败、磁盘错误、阻塞 fsync、硬时限或 runner 停止仍可能只留下前缀/工作流日志；always 上传包括隐藏原子写前缀，不能提前承诺这些环境故障下的全量原件必定可收。文件和 stdout 若因失败留存出现不同截止点，将显式失败，不接受。

## 4. Source-only 与下一步

本包生成仅进行了文本变换、字节哈希和 Git 未引用对象/回读。没有 Python import、AST、控制调用、chmod、进程、H、模型、native 或 ref 更新。Root 可先完整审阅 source、精确差分与两个授权 false 的模板，再渲染新 workflow 和 fresh parent。

34 项通过也仅覆盖这组协议/文件接口。真实 152 probes /2032 positions、88 在线 hidden 路由、完整全词表输出、最终 seal.done 与外部 Runtime generation 权威仍须各自的后续准入和实测。
